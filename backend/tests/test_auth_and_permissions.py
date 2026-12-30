from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, desc, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, get_settings
from app.core.security import otp_rate_limiter
from app.db.base import Base
from app.db.seed import seed_demo_data
from app.db.session import get_db
from app.integrations.otp import get_otp_provider
from app.main import create_app
from app.models import MemberProfile, OtpChallenge


@pytest.fixture()
def test_ctx():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    with TestingSession() as db:
        seed_demo_data(db)

    def override_get_db():
        with TestingSession() as db:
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
        yield client, TestingSession

    Base.metadata.drop_all(engine)


def _login_phone(client: TestClient, phone: str, select_role: str | None = None) -> dict:
    r1 = client.post("/api/v1/auth/otp/request", json={"phone": phone})
    assert r1.status_code == 200, r1.text
    otp_code = get_otp_provider().last_sent[f"+91{phone[-10:]}"]
    r2 = client.post("/api/v1/auth/otp/verify", json={"phone": phone, "otp": otp_code})
    assert r2.status_code == 200, r2.text
    data = r2.json()
    if data["status"] == "select_role":
        assert select_role is not None
        r3 = client.post(
            "/api/v1/auth/select-role",
            json={"role_selection_token": data["role_selection_token"], "role": select_role},
        )
        assert r3.status_code == 200, r3.text
        return r3.json()
    return data


def test_self_signup_creates_member_only(test_ctx):
    client, _ = test_ctx
    res = _login_phone(client, "9876543210")
    assert res["status"] == "authenticated"
    assert res["user"]["active_role"] == "member"
    assert [r["code"] for r in res["user"]["assigned_roles"]] == ["member"]


def test_multi_role_picker_rejects_unassigned_role(test_ctx):
    client, _ = test_ctx
    # +919800000005 has reception + trainer ONLY (not owner)
    r1 = client.post("/api/v1/auth/otp/request", json={"phone": "9800000005"})
    assert r1.status_code == 200
    otp = get_otp_provider().last_sent["+919800000005"]
    r2 = client.post("/api/v1/auth/otp/verify", json={"phone": "9800000005", "otp": otp})
    assert r2.status_code == 200
    body = r2.json()
    assert body["status"] == "select_role"
    assert {r["code"] for r in body["available_roles"]} == {"reception", "trainer"}

    # Attempt to spoof owner role -> 403
    bad = client.post(
        "/api/v1/auth/select-role",
        json={"role_selection_token": body["role_selection_token"], "role": "owner"},
    )
    assert bad.status_code == 403

    # Valid role selection succeeds
    good = client.post(
        "/api/v1/auth/select-role",
        json={"role_selection_token": body["role_selection_token"], "role": "trainer"},
    )
    assert good.status_code == 200
    assert good.json()["user"]["active_role"] == "trainer"


def test_otp_expiry_and_attempt_limit(test_ctx):
    client, SessionCls = test_ctx
    client.post("/api/v1/auth/otp/request", json={"phone": "9800000004"})
    for _ in range(5):
        r = client.post("/api/v1/auth/otp/verify", json={"phone": "9800000004", "otp": "0000"})
        assert r.status_code == 400
    # 6th attempt blocked by max attempts
    r_locked = client.post("/api/v1/auth/otp/verify", json={"phone": "9800000004", "otp": "0000"})
    assert r_locked.status_code == 429

    # Fresh OTP expired manually in DB
    client.post("/api/v1/auth/otp/request", json={"phone": "9800000004"})
    otp = get_otp_provider().last_sent["+919800000004"]
    with SessionCls() as db:
        ch = db.scalar(
            select(OtpChallenge)
            .where(OtpChallenge.phone_e164 == "+919800000004", OtpChallenge.consumed_at.is_(None))
            .order_by(desc(OtpChallenge.created_at))
        )
        ch.expires_at = datetime.now(timezone.utc) - timedelta(seconds=10)
        db.commit()
    r_exp = client.post("/api/v1/auth/otp/verify", json={"phone": "9800000004", "otp": otp})
    assert r_exp.status_code == 400


def test_role_isolation_across_endpoints(test_ctx):
    client, SessionCls = test_ctx

    # Member cannot access reception, trainer, or owner endpoints
    _login_phone(client, "9800000004")
    assert client.get("/api/v1/member/overview").status_code == 200
    assert client.get("/api/v1/reception/overview").status_code == 403
    assert client.get("/api/v1/trainer/members").status_code == 403
    assert client.get("/api/v1/owner/settings").status_code == 403

    # Trainer sees ONLY assigned members (12), zero money fields, cannot view unassigned member (#150)
    _login_phone(client, "9800000003")
    tm = client.get("/api/v1/trainer/members")
    assert tm.status_code == 200
    assert tm.json()["assigned_count"] == 12
    for row in tm.json()["members"]:
        assert "price_paise" not in row
        assert "pending_paise" not in row
    assert client.get("/api/v1/owner/settings").status_code == 403
    assert client.get("/api/v1/reception/overview").status_code == 403

    with SessionCls() as db:
        unassigned = db.scalar(select(MemberProfile).where(MemberProfile.member_number == 150))
        assert unassigned is not None
        unassigned_id = str(unassigned.id)
    assert client.get(f"/api/v1/trainer/members/{unassigned_id}").status_code == 403

    # Reception cannot access owner settings or trainer endpoints
    _login_phone(client, "9800000002")
    assert client.get("/api/v1/reception/overview").status_code == 200
    assert client.get("/api/v1/owner/settings").status_code == 403
    assert client.get("/api/v1/trainer/members").status_code == 403

    # Owner can access settings and modify gym + plans + staff
    _login_phone(client, "9800000001")
    settings_res = client.get("/api/v1/owner/settings")
    assert settings_res.status_code == 200
    assert settings_res.json()["gym"]["name"] == "Aapka Gym"
    assert len(settings_res.json()["plans"]) == 3
