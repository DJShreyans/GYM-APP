import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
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
from app.models import Attendance, AuditLog, MemberProfile, Payment, Plan

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))
from backup_db import create_backup  # noqa: E402
from restore_db import restore_backup  # noqa: E402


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
            payment_webhook_secret="test-webhook-secret-32-bytes-minimum!",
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


def test_unauthenticated_requests_rejected_and_security_headers_present(ctx):
    client, _ = ctx
    for path in (
        "/api/v1/auth/me",
        "/api/v1/member/home",
        "/api/v1/member/workout/today",
        "/api/v1/member/profile",
        "/api/v1/reception/attendance/today",
        "/api/v1/reception/renewals",
        "/api/v1/trainer/members",
        "/api/v1/owner/report/today",
        "/api/v1/owner/members/gayab",
        "/api/v1/owner/fees",
        "/api/v1/owner/settings",
        "/api/v1/owner/export",
    ):
        res = client.get(path)
        assert res.status_code == 401, f"Expected 401 for {path}, got {res.status_code}"
        assert res.headers.get("X-Content-Type-Options") == "nosniff"
        assert res.headers.get("X-Frame-Options") == "DENY"


def test_cross_member_idor_blocked(ctx):
    client, SessionCls = ctx

    # Member #101 creates an order and has workout items
    _login(client, "9800000004")
    w101 = client.get("/api/v1/member/workout/today").json()
    item_101_id = w101["items"][0]["id"]
    with SessionCls() as db:
        plan_1m = db.scalar(select(Plan).where(Plan.name == "1 Mahina"))
        assert plan_1m is not None
        plan_id = str(plan_1m.id)
    ord_101 = client.post("/api/v1/member/joining/orders", json={"plan_id": plan_id}).json()

    # Member #102 attempts to toggle #101's workout item or inspect #101's order -> 404
    _login(client, "9900000001")
    assert client.post(f"/api/v1/member/workout/items/{item_101_id}/toggle").status_code == 404
    assert client.get(f"/api/v1/member/joining/orders/{ord_101['order_id']}").status_code == 404


def test_production_mode_disables_mock_simulator_and_demo_otp_hint():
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

    def prod_settings():
        return Settings(
            app_env="production",
            demo_mode=False,
            secret_key="prod-secret-key-at-least-32-bytes-long!",
            payment_provider="mock",
            payment_webhook_secret="prod-webhook-secret-32-bytes-long!",
            cookie_secure=True,
            otp_resend_cooldown_seconds=0,
            otp_rate_limit_max_requests=50,
        )

    otp_rate_limiter.reset()
    app = create_app(enable_lifespan_seed=False)
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = prod_settings

    with TestClient(app) as client:
        otp_res = client.post("/api/v1/auth/otp/request", json={"phone": "9800000004"})
        assert otp_res.status_code == 200
        assert otp_res.json()["demo_otp_hint"] is None

        sim_res = client.post(
            "/api/v1/mock-gateway/simulate",
            json={"order_id": "mock_order_abc", "outcome": "paid"},
        )
        assert sim_res.status_code == 404


def test_otp_rate_limit_enforced():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    SessionCls = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    def override_get_db():
        with SessionCls() as db:
            yield db

    def tight_settings():
        return Settings(
            app_env="testing",
            demo_mode=True,
            secret_key="test-secret-key-for-pytest-only-32bytes!",
            otp_resend_cooldown_seconds=0,
            otp_rate_limit_max_requests=3,
            otp_rate_limit_window_seconds=300,
        )

    otp_rate_limiter.reset()
    app = create_app(enable_lifespan_seed=False)
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = tight_settings

    with TestClient(app) as client:
        for _ in range(3):
            assert client.post("/api/v1/auth/otp/request", json={"phone": "9899990001"}).status_code == 200
        assert client.post("/api/v1/auth/otp/request", json={"phone": "9899990001"}).status_code == 429


def test_owner_export_permissions_and_excludes_secrets(ctx):
    client, SessionCls = ctx

    # Non-owners blocked
    for phone in ("9800000002", "9800000003", "9800000004"):
        _login(client, phone)
        assert client.get("/api/v1/owner/export").status_code == 403

    _login(client, "9800000001")
    res = client.get("/api/v1/owner/export")
    assert res.status_code == 200
    data = res.json()
    assert len(data["member_profiles"]) == 200
    assert "otp_challenges" not in data
    assert "gate_qr_token" not in data["gym"]

    with SessionCls() as db:
        audit = db.scalar(select(AuditLog).where(AuditLog.action == "data_export"))
        assert audit is not None


def test_backup_and_restore_round_trip(tmp_path: Path):
    src_db = tmp_path / "source.db"
    dst_db = tmp_path / "restored.db"
    src_url = f"sqlite+pysqlite:///{src_db.as_posix()}"
    dst_url = f"sqlite+pysqlite:///{dst_db.as_posix()}"

    src_engine = create_engine(src_url, connect_args={"check_same_thread": False})
    Base.metadata.create_all(src_engine)
    with Session(src_engine) as db:
        seed_demo_data(db)
    src_engine.dispose()

    backup_path, sha_path, counts = create_backup(src_url, tmp_path / "backups")
    assert counts["member_profiles"] == 200
    assert backup_path.exists() and sha_path.exists()

    # Tampered checksum must fail restore
    bad_sha = tmp_path / "bad.sha256"
    bad_sha.write_text("0" * 64 + "  fake.json.gz\n", encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256"):
        restore_backup(backup_path, dst_url, checksum_path=bad_sha)

    # Valid restore reproduces exact counts & money totals
    restored_counts = restore_backup(backup_path, dst_url, checksum_path=sha_path)
    assert restored_counts["member_profiles"] == 200

    today = ist_today()
    dst_engine = create_engine(dst_url, connect_args={"check_same_thread": False})
    with Session(dst_engine) as db:
        assert db.scalar(select(func.count(MemberProfile.id))) == 200
        assert db.scalar(select(func.count(Attendance.id)).where(Attendance.attendance_date == today)) == 86
        assert (
            db.scalar(
                select(func.coalesce(func.sum(Payment.amount_paise), 0)).where(
                    Payment.paid_date_ist == today
                )
            )
            == paise_from_rupees(18500)
        )
    dst_engine.dispose()
