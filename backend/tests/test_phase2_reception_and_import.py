import uuid
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, get_settings
from app.core.dates import ist_today
from app.core.money import paise_from_rupees
from app.core.security import otp_rate_limiter
from app.db.base import Base
from app.db.seed import seed_demo_data
from app.db.session import get_db
from app.integrations.otp import get_otp_provider
from app.main import create_app
from app.models import AuditLog, MemberProfile, Membership, MessageLog, Payment, Plan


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


def test_reception_attendance_totals_filter_and_manual_dedup(ctx):
    client, SessionCls = ctx
    _login(client, "9800000002")

    res = client.get("/api/v1/reception/attendance/today")
    assert res.status_code == 200
    body = res.json()
    assert body["total_count"] == 86
    assert body["morning_count"] == 54
    assert body["evening_count"] == 32
    assert body["morning_count"] + body["evening_count"] == body["total_count"]

    trainer_res = client.get("/api/v1/reception/attendance/today?trainer_only=true")
    assert trainer_res.status_code == 200
    assert len(trainer_res.json()["rows"]) == 8
    assert all(r["has_personal_trainer"] for r in trainer_res.json()["rows"])

    # Manual check-in for gayab member #125 (not attended today)
    with SessionCls() as db:
        m125 = db.scalar(select(MemberProfile).where(MemberProfile.member_number == 125))
        assert m125 is not None
        m125_id = str(m125.id)

    m_res = client.post("/api/v1/reception/attendance/manual", json={"member_id": m125_id})
    assert m_res.status_code == 200
    assert m_res.json()["already_marked"] is False
    assert m_res.json()["record"]["source"] == "manual"
    assert m_res.json()["record"]["marked_by_name"] == "Sunita Reception"

    # Second mark same day returns already_marked=True without duplicate
    m_res2 = client.post("/api/v1/reception/attendance/manual", json={"member_id": m125_id})
    assert m_res2.status_code == 200
    assert m_res2.json()["already_marked"] is True

    after = client.get("/api/v1/reception/attendance/today").json()
    assert after["total_count"] == 87

    with SessionCls() as db:
        audit = db.scalar(select(AuditLog).where(AuditLog.action == "manual_attendance"))
        assert audit is not None


def test_fees_double_tap_part_payment_early_vs_lapsed_and_reversal(ctx):
    client, SessionCls = ctx
    _login(client, "9800000002")

    # Search by member number (#135 is lapsed in demo seed)
    search_res = client.get("/api/v1/reception/members/search?q=135")
    assert search_res.status_code == 200
    m135 = search_res.json()[0]
    assert m135["member_number"] == 135
    assert m135["status_code"] == "expired"
    today = ist_today()
    assert m135["next_start_date"] == today.isoformat()  # lapsed starts today

    # Search by name also works
    name_res = client.get(f"/api/v1/reception/members/search?q={m135['full_name'].split()[0]}")
    assert name_res.status_code == 200
    assert any(x["member_number"] == 135 for x in name_res.json())

    with SessionCls() as db:
        plan_1m = db.scalar(select(Plan).where(Plan.name == "1 Mahina"))
        assert plan_1m is not None
        plan_1m_id = str(plan_1m.id)

    # Counter UPI without confirmation fails
    bad_upi = client.post(
        "/api/v1/reception/payments",
        json={
            "member_id": m135["member_id"],
            "plan_id": plan_1m_id,
            "amount_paise": paise_from_rupees(500),
            "mode": "upi_counter",
            "upi_confirmed": False,
            "idempotency_key": "idem-bad-upi-001",
        },
    )
    assert bad_upi.status_code == 400

    # Part payment ₹500 cash with idempotency key (simulate double tap)
    payload = {
        "member_id": m135["member_id"],
        "plan_id": plan_1m_id,
        "amount_paise": paise_from_rupees(500),
        "mode": "cash",
        "upi_confirmed": False,
        "idempotency_key": "idem-double-tap-001",
    }
    p1 = client.post("/api/v1/reception/payments", json=payload)
    assert p1.status_code == 201
    assert p1.json()["deduplicated"] is False
    assert p1.json()["pending_paise"] == paise_from_rupees(1000)
    assert p1.json()["whatsapp_receipt_url"].startswith("https://wa.me/")

    p2 = client.post("/api/v1/reception/payments", json=payload)
    assert p2.status_code == 201
    assert p2.json()["deduplicated"] is True
    assert p2.json()["id"] == p1.json()["id"]

    # Verify DB has exactly ONE payment row for that idempotency_key
    with SessionCls() as db:
        count = db.scalar(
            select(func.count(Payment.id)).where(Payment.idempotency_key == "idem-double-tap-001")
        )
        assert count == 1

    # Recent payments endpoint lists the payment
    recent = client.get("/api/v1/reception/payments/recent")
    assert recent.status_code == 200
    assert any(r["id"] == p1.json()["id"] for r in recent.json())

    # Reverse the payment with a reason
    rev = client.post(
        f"/api/v1/reception/payments/{p1.json()['id']}/reverse",
        json={"reason": "Wrong member selected"},
    )
    assert rev.status_code == 200
    assert rev.json()["is_reversal"] is True
    assert rev.json()["amount_paise"] == -paise_from_rupees(500)
    assert rev.json()["reversal_reason"] == "Wrong member selected"

    # Reversing twice is blocked
    rev2 = client.post(
        f"/api/v1/reception/payments/{p1.json()['id']}/reverse",
        json={"reason": "Again"},
    )
    assert rev2.status_code == 409

    # Early renewal check: member #101 expires today -> next_start_date is tomorrow,
    # and renewing creates a membership starting tomorrow (not today)
    m101 = client.get("/api/v1/reception/members/search?q=101").json()[0]
    assert m101["next_start_date"] == (today + timedelta(days=1)).isoformat()
    early_pay = client.post(
        "/api/v1/reception/payments",
        json={
            "member_id": m101["member_id"],
            "plan_id": plan_1m_id,
            "amount_paise": paise_from_rupees(1500),
            "mode": "cash",
            "upi_confirmed": False,
            "idempotency_key": "idem-early-renew-101",
        },
    )
    assert early_pay.status_code == 201
    with SessionCls() as db:
        early_ms = db.scalar(select(Membership).where(Membership.id == uuid.UUID(early_pay.json()["membership_id"])))
        assert early_ms is not None
        assert early_ms.start_date == today + timedelta(days=1)
        assert early_ms.kind == "renewal"


def test_renewals_list_exclusion_and_daily_reminder_limit(ctx):
    client, SessionCls = ctx
    _login(client, "9800000002")

    up = client.get("/api/v1/reception/renewals?tab=upcoming")
    assert up.status_code == 200
    assert up.json()["upcoming_count"] == 18
    assert up.json()["lapsed_count"] == 14
    items = up.json()["items"]
    assert items[0]["days_left"] == 0
    assert items[0]["pill_label"] == "Aaj khatam"

    target = items[0]
    r1 = client.post(f"/api/v1/reception/renewals/{target['member_id']}/remind")
    assert r1.status_code == 200
    assert r1.json()["sent"] is True
    assert r1.json()["already_reminded_today"] is False

    # Same member cannot be reminded twice in one day
    r2 = client.post(f"/api/v1/reception/renewals/{target['member_id']}/remind")
    assert r2.status_code == 200
    assert r2.json()["sent"] is False
    assert r2.json()["already_reminded_today"] is True

    # Renewing that member excludes them from upcoming renewals immediately
    with SessionCls() as db:
        plan_1m = db.scalar(select(Plan).where(Plan.name == "1 Mahina"))
        plan_id = str(plan_1m.id)
    pay = client.post(
        "/api/v1/reception/payments",
        json={
            "member_id": target["member_id"],
            "plan_id": plan_id,
            "amount_paise": paise_from_rupees(1500),
            "mode": "cash",
            "upi_confirmed": False,
            "idempotency_key": "idem-renew-excl-001",
        },
    )
    assert pay.status_code == 201
    up_after = client.get("/api/v1/reception/renewals?tab=upcoming").json()
    assert up_after["upcoming_count"] == 17
    assert all(i["member_id"] != target["member_id"] for i in up_after["items"])


def test_walkin_csv_import_and_role_isolation(ctx):
    client, SessionCls = ctx

    # Trainer & Member cannot access reception or owner endpoints
    _login(client, "9800000003")
    assert client.get("/api/v1/reception/attendance/today").status_code == 403
    assert client.get("/api/v1/reception/renewals").status_code == 403
    assert client.get("/api/v1/owner/members").status_code == 403
    assert client.get("/api/v1/owner/fees").status_code == 403

    # Reception can create walk-in member, cannot access owner CSV import or owner fees ledger
    _login(client, "9800000002")
    walkin = client.post(
        "/api/v1/reception/members",
        json={"full_name": "Karan Walkin", "phone": "9812345678", "goal": "fat_loss"},
    )
    assert walkin.status_code == 201
    assert walkin.json()["member_number"] == 301
    assert client.get("/api/v1/owner/fees").status_code == 403

    # Owner previews & commits CSV import
    _login(client, "9800000001")
    csv_text = (
        "name,phone,plan,start_date,end_date,paid_rupees,pending_rupees,member_number\n"
        "Ritu Kapoor,9822223301,3 Mahine,2026-12-01,,3999,0,501\n"
        "Bad Row,123,1 Mahina,2026-12-01,,-10,0,502\n"
    )
    prev = client.post("/api/v1/owner/import/csv/preview", json={"csv_text": csv_text})
    assert prev.status_code == 200
    assert prev.json()["total_rows"] == 2
    assert prev.json()["valid_rows"] == 1
    assert prev.json()["invalid_rows"] == 1

    comm = client.post("/api/v1/owner/import/csv/commit", json={"csv_text": csv_text})
    assert comm.status_code == 200
    assert comm.json()["imported_members"] == 1
    assert comm.json()["imported_memberships"] == 1
    assert comm.json()["skipped_rows"] == 1

    # Owner fees ledger reconciles ₹18,500 collected today + ₹42,000 pending
    ledger = client.get("/api/v1/owner/fees").json()
    assert ledger["total_collected_paise"] == paise_from_rupees(18500)
    assert ledger["total_pending_paise"] == paise_from_rupees(42000)
