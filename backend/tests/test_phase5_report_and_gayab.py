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
from app.models import Attendance, MemberProfile, Membership, MessageLog, Payment, Plan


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


def test_roz_ki_report_reconciles_with_db_including_after_mutations(ctx):
    client, SessionCls = ctx
    _login(client, "9800000001")

    today = ist_today()
    rep = client.get("/api/v1/owner/report/today").json()

    # Exact demo seed reconciliation
    assert rep["cash_paise"] == paise_from_rupees(6500)
    assert rep["upi_paise"] == paise_from_rupees(12000)
    assert rep["total_fees_paise"] == paise_from_rupees(18500)
    assert rep["cash_paise"] + rep["upi_paise"] == rep["total_fees_paise"]
    assert rep["pending_paise"] == paise_from_rupees(42000)
    assert rep["aaj_aaye"] == 86
    assert rep["naye_member"] == 4
    assert rep["renewals"] == 6
    assert len(rep["week_bars"]) == 7
    today_bar = next(b for b in rep["week_bars"] if b["is_today"])
    assert today_bar["count"] == 86
    assert len(rep["trend_caption"]) > 0

    # Cross-check against Owner Fees Ledger
    ledger = client.get("/api/v1/owner/fees").json()
    assert rep["total_fees_paise"] == ledger["total_collected_paise"]
    assert rep["pending_paise"] == ledger["total_pending_paise"]

    # Mutate: record a ₹500 cash part payment on a lapsed member & verify report reconciles
    with SessionCls() as db:
        m135 = db.scalar(select(MemberProfile).where(MemberProfile.member_number == 135))
        plan_1m = db.scalar(select(Plan).where(Plan.name == "1 Mahina"))
        assert m135 is not None and plan_1m is not None
        m135_id, plan_1m_id = str(m135.id), str(plan_1m.id)

    pay = client.post(
        "/api/v1/reception/payments",
        json={
            "member_id": m135_id,
            "plan_id": plan_1m_id,
            "amount_paise": paise_from_rupees(500),
            "mode": "cash",
            "upi_confirmed": False,
            "idempotency_key": "idem-rep-recon-001",
        },
    )
    assert pay.status_code == 201

    rep_after = client.get("/api/v1/owner/report/today").json()
    with SessionCls() as db:
        db_cash = db.scalar(
            select(func.coalesce(func.sum(Payment.amount_paise), 0)).where(
                Payment.paid_date_ist == today, Payment.mode == "cash"
            )
        )
        db_upi = db.scalar(
            select(func.coalesce(func.sum(Payment.amount_paise), 0)).where(
                Payment.paid_date_ist == today, Payment.mode.in_(["upi_counter", "upi_online"])
            )
        )
        db_att = db.scalar(select(func.count(Attendance.id)).where(Attendance.attendance_date == today))

    assert rep_after["cash_paise"] == db_cash == paise_from_rupees(7000)
    assert rep_after["upi_paise"] == db_upi == paise_from_rupees(12000)
    assert rep_after["cash_paise"] + rep_after["upi_paise"] == rep_after["total_fees_paise"]
    assert rep_after["pending_paise"] == paise_from_rupees(43000)
    assert rep_after["renewals"] == 7
    assert rep_after["aaj_aaye"] == db_att

    # Reverse that ₹500 payment -> totals return to exact baseline
    client.post(f"/api/v1/reception/payments/{pay.json()['id']}/reverse", json={"reason": "Test reversal"})
    rep_rev = client.get("/api/v1/owner/report/today").json()
    assert rep_rev["cash_paise"] == paise_from_rupees(6500)
    assert rep_rev["total_fees_paise"] == paise_from_rupees(18500)
    assert rep_rev["cash_paise"] + rep_rev["upi_paise"] == rep_rev["total_fees_paise"]
    assert rep_rev["pending_paise"] == paise_from_rupees(42000)


def test_gayab_list_sorting_instant_removal_and_outreach_log(ctx):
    client, SessionCls = ctx
    _login(client, "9800000001")

    g1 = client.get("/api/v1/owner/members/gayab").json()
    assert g1["count"] == 14
    days_list = [i["days_absent"] for i in g1["items"]]
    assert days_list == sorted(days_list, reverse=True)  # longest absence first
    assert all(d >= 7 for d in days_list)

    longest = g1["items"][0]

    # Send outreach with edited message
    custom_msg = "Bhai wapas aao, kal morning batch mein milte hain!"
    s_res = client.post(
        "/api/v1/owner/gayab/send",
        json={"message": custom_msg, "member_ids": [longest["member_id"]]},
    )
    assert s_res.status_code == 200
    assert s_res.json()["logged_count"] == 1
    assert s_res.json()["items"][0]["whatsapp_url"].startswith("https://wa.me/")

    with SessionCls() as db:
        log = db.scalar(select(MessageLog).where(MessageLog.category == "gayab_checkin"))
        assert log is not None
        assert log.message_preview == custom_msg

    # When that member attends today, they leave the Gayab list AT ONCE
    att_res = client.post("/api/v1/reception/attendance/manual", json={"member_id": longest["member_id"]})
    assert att_res.status_code == 200

    g2 = client.get("/api/v1/owner/members/gayab").json()
    assert g2["count"] == 13
    assert all(i["member_id"] != longest["member_id"] for i in g2["items"])


def test_owner_only_permissions_on_report_and_gayab(ctx):
    client, _ = ctx
    for phone in ("9800000002", "9800000003", "9800000004"):
        _login(client, phone)
        assert client.get("/api/v1/owner/report/today").status_code == 403
        assert client.get("/api/v1/owner/members/gayab").status_code == 403
        assert client.post("/api/v1/owner/gayab/send", json={"message": "Hello there!"}).status_code == 403
