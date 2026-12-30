import json
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, get_settings
from app.core.dates import ist_today
from app.core.security import otp_rate_limiter
from app.db.base import Base
from app.db.seed import seed_demo_data
from app.db.session import get_db
from app.integrations.otp import get_otp_provider
from app.integrations.payments import MockPaymentGateway
from app.main import create_app
from app.models import Attendance, Gym, MemberProfile, Membership, Payment, Plan, WorkoutLog

WEBHOOK_SECRET = "test-webhook-secret-32-bytes-minimum!"


@pytest.fixture()
def ctx():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    SessionCls = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    with SessionCls() as db:
        seed_demo_data(db)

    def override_get_db():
        with SessionCls() as db:
            yield db

    def override_settings():
        return Settings(
            app_env="testing",
            demo_mode=True,
            secret_key="test-secret-key-for-pytest-only-32bytes!",
            payment_provider="mock",
            payment_webhook_secret=WEBHOOK_SECRET,
            otp_resend_cooldown_seconds=0,
            otp_max_attempts=5,
            otp_rate_limit_max_requests=50,
        )

    otp_rate_limiter.reset()
    app = create_app(enable_lifespan_seed=False)
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = override_settings

    with TestClient(app) as client:
        yield client, SessionCls

    Base.metadata.drop_all(engine)


def _login(client: TestClient, phone: str) -> None:
    r1 = client.post("/api/v1/auth/otp/request", json={"phone": phone})
    assert r1.status_code == 200
    otp = get_otp_provider().last_sent[f"+91{phone[-10:]}"]
    r2 = client.post("/api/v1/auth/otp/verify", json={"phone": phone, "otp": otp})
    assert r2.status_code == 200
    assert r2.json()["status"] == "authenticated"


def _signed_webhook(client: TestClient, body: dict, sig_override: str | None = None):
    payload = json.dumps(body).encode("utf-8")
    sig = sig_override if sig_override is not None else MockPaymentGateway(WEBHOOK_SECRET).sign_payload(payload)
    return client.post(
        "/api/v1/webhooks/payments/mock",
        content=payload,
        headers={"X-Webhook-Signature": sig, "Content-Type": "application/json"},
    )


def test_online_joining_failed_abandoned_and_duplicate_callbacks(ctx):
    client, SessionCls = ctx

    # Brand new visitor signs up as Member and initiates order
    _login(client, "9877776666")
    home_before = client.get("/api/v1/member/home").json()
    assert home_before["has_active_plan"] is False

    with SessionCls() as db:
        plan_3m = db.scalar(select(Plan).where(Plan.name == "3 Mahine"))
        assert plan_3m is not None
        plan_id = str(plan_3m.id)
        price_paise = plan_3m.price_paise

    # Order 1: invalid signature & failed callback must NEVER activate membership
    ord1 = client.post("/api/v1/member/joining/orders", json={"plan_id": plan_id, "full_name": "Priya Online"}).json()
    assert ord1["status"] == "pending_payment"

    bad_sig = _signed_webhook(
        client,
        {"order_id": ord1["order_id"], "payment_id": "pay_bad", "amount_paise": price_paise, "status": "paid"},
        sig_override="forged-signature",
    )
    assert bad_sig.status_code == 401
    assert client.get(f"/api/v1/member/joining/orders/{ord1['order_id']}").json()["membership_status"] == "pending_payment"

    fail_cb = _signed_webhook(
        client,
        {"order_id": ord1["order_id"], "payment_id": "pay_fail_1", "amount_paise": price_paise, "status": "failed"},
    )
    assert fail_cb.status_code == 200
    st1 = client.get(f"/api/v1/member/joining/orders/{ord1['order_id']}").json()
    assert st1["membership_status"] == "payment_failed"
    assert st1["payment_recorded"] is False
    assert client.get("/api/v1/member/home").json()["has_active_plan"] is False

    # Order 2: valid paid webhook activates, and duplicate callbacks (same or new payment_id) do NOT double-create
    ord2 = client.post("/api/v1/member/joining/orders", json={"plan_id": plan_id, "full_name": "Priya Online"}).json()
    ok1 = _signed_webhook(
        client,
        {"order_id": ord2["order_id"], "payment_id": "pay_ok_1", "amount_paise": price_paise, "status": "paid"},
    )
    assert ok1.status_code == 200
    assert ok1.json()["status"] == "activated"

    # Duplicate callback with same payment_id
    dup1 = _signed_webhook(
        client,
        {"order_id": ord2["order_id"], "payment_id": "pay_ok_1", "amount_paise": price_paise, "status": "paid"},
    )
    assert dup1.status_code == 200
    assert dup1.json()["status"] == "already_processed"

    # Duplicate callback with a second payment_id for same order
    dup2 = _signed_webhook(
        client,
        {"order_id": ord2["order_id"], "payment_id": "pay_ok_2", "amount_paise": price_paise, "status": "paid"},
    )
    assert dup2.status_code == 200
    assert dup2.json()["status"] == "already_processed"

    with SessionCls() as db:
        mp = db.scalar(select(MemberProfile).where(MemberProfile.member_number == home_before["member_number"]))
        assert mp is not None
        active_ms_count = db.scalar(
            select(func.count(Membership.id)).where(Membership.member_id == mp.id, Membership.status == "active")
        )
        pay_count = db.scalar(select(func.count(Payment.id)).where(Payment.member_id == mp.id))
        assert active_ms_count == 1
        assert pay_count == 1

    home_after = client.get("/api/v1/member/home").json()
    assert home_after["has_active_plan"] is True


def test_qr_scan_location_second_scan_and_expired_member_alert(ctx):
    client, SessionCls = ctx

    with SessionCls() as db:
        gym = db.scalar(select(Gym).limit(1))
        assert gym is not None
        qr_token = gym.gate_qr_token
        gym_lat = gym.latitude
        gym_lng = gym.longitude

    # Active member #125 (gayab/active, hasn't scanned today)
    with SessionCls() as db:
        m125 = db.scalar(select(MemberProfile).where(MemberProfile.member_number == 125))
        assert m125 is not None
        m125_phone = db.get(type(m125.user), m125.user_id).phone_e164

    _login(client, m125_phone)

    # Wrong QR
    bad_qr = client.post("/api/v1/member/attendance/scan", json={"qr_token": "WRONG-QR", "latitude": gym_lat, "longitude": gym_lng})
    assert bad_qr.json()["outcome"] == "invalid_qr"

    # Location denied
    denied = client.post("/api/v1/member/attendance/scan", json={"qr_token": qr_token, "location_denied": True})
    assert denied.json()["outcome"] == "location_required"

    # Out of range (~11 km away)
    far = client.post(
        "/api/v1/member/attendance/scan",
        json={"qr_token": qr_token, "latitude": gym_lat + 0.1, "longitude": gym_lng},
    )
    assert far.json()["outcome"] == "out_of_range"

    # Valid first scan inside geofence
    ok_scan = client.post(
        "/api/v1/member/attendance/scan",
        json={"qr_token": qr_token, "latitude": gym_lat, "longitude": gym_lng},
    )
    assert ok_scan.status_code == 200
    assert ok_scan.json()["outcome"] == "checked_in"
    assert ok_scan.json()["message"] == "Attendance lag gayi"

    # Second scan same day returns existing record without creating a duplicate row
    second_scan = client.post(
        "/api/v1/member/attendance/scan",
        json={"qr_token": qr_token, "latitude": gym_lat, "longitude": gym_lng},
    )
    assert second_scan.status_code == 200
    assert second_scan.json()["outcome"] == "already_checked_in"
    assert second_scan.json()["time_display"] == ok_scan.json()["time_display"]

    # Expired member #135 scans at gate -> gets clear alert AND Reception sees it
    with SessionCls() as db:
        m135 = db.scalar(select(MemberProfile).where(MemberProfile.member_number == 135))
        assert m135 is not None
        m135_phone = db.get(type(m135.user), m135.user_id).phone_e164

    _login(client, m135_phone)
    exp_scan = client.post(
        "/api/v1/member/attendance/scan",
        json={"qr_token": qr_token, "latitude": gym_lat, "longitude": gym_lng},
    )
    assert exp_scan.status_code == 200
    assert exp_scan.json()["outcome"] == "expired"

    # Reception sees the expired scan alert in Aaj ki Attendance
    _login(client, "9800000002")
    aaj = client.get("/api/v1/reception/attendance/today").json()
    assert any(a["member_number"] == 135 for a in aaj["expired_alerts"])


def test_workout_ticks_persist_and_reset_next_day_and_profile(ctx):
    client, SessionCls = ctx

    # Demo member #101 (+919800000004) has sample 5-exercise workout + sent diet plan
    _login(client, "9800000004")

    w1 = client.get("/api/v1/member/workout/today").json()
    assert w1["has_plan"] is True
    assert w1["total_count"] == 5
    assert w1["completed_count"] == 0
    assert w1["items"][0]["is_current"] is True

    # Seed an old workout_log from yesterday -> should NOT count toward today's progress
    with SessionCls() as db:
        m101 = db.scalar(select(MemberProfile).where(MemberProfile.member_number == 101))
        assert m101 is not None
        db.add(
            WorkoutLog(
                gym_id=m101.gym_id,
                member_id=m101.id,
                workout_item_id=uuid.UUID(w1["items"][4]["id"]),
                log_date=ist_today() - timedelta(days=1),
                completed_at=datetime.now(timezone.utc) - timedelta(days=1),
            )
        )
        db.commit()

    # Tick first item ("Bench press") -> advances ABHI to item 2 and persists across reload
    toggled = client.post(f"/api/v1/member/workout/items/{w1['items'][0]['id']}/toggle").json()
    assert toggled["completed_count"] == 1
    assert toggled["items"][0]["completed_today"] is True
    assert toggled["items"][1]["is_current"] is True

    reloaded = client.get("/api/v1/member/workout/today").json()
    assert reloaded["completed_count"] == 1
    assert reloaded["items"][0]["completed_today"] is True

    # Profile shows diet plan + payment history
    prof = client.get("/api/v1/member/profile").json()
    assert prof["diet"]["has_diet"] is True
    assert prof["diet"]["computed_kcal"] == 420 + 560 + 230 + 520
    assert len(prof["payments"]) >= 1

    # Trainer cannot access member endpoints
    _login(client, "9800000003")
    assert client.get("/api/v1/member/home").status_code == 403
    assert client.get("/api/v1/member/workout/today").status_code == 403
