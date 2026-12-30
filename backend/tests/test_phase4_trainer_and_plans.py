import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, get_settings
from app.core.security import otp_rate_limiter
from app.db.base import Base
from app.db.seed import seed_demo_data
from app.db.session import get_db
from app.integrations.otp import get_otp_provider
from app.main import create_app
from app.models import MemberProfile, Role, User, UserRole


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


def _assert_no_money_keys(obj: object) -> None:
    text = json.dumps(obj).lower()
    for forbidden in ("price_paise", "pending_paise", "amount_paise", "paid_paise", "upi_ref"):
        assert forbidden not in text, f"Forbidden money field '{forbidden}' leaked to trainer!"


def test_trainer_sees_only_assigned_members_and_zero_money_data(ctx):
    client, SessionCls = ctx

    # Create a second trainer with 0 assigned members to test isolation between trainers too
    with SessionCls() as db:
        trainer_role = db.scalar(select(Role).where(Role.code == "trainer"))
        m101 = db.scalar(select(MemberProfile).where(MemberProfile.member_number == 101))
        m150 = db.scalar(select(MemberProfile).where(MemberProfile.member_number == 150))
        assert trainer_role is not None and m101 is not None and m150 is not None
        t2 = User(gym_id=m101.gym_id, phone_e164="+919800000099", full_name="Other Trainer", is_active=True)
        db.add(t2)
        db.flush()
        db.add(UserRole(gym_id=m101.gym_id, user_id=t2.id, role_id=trainer_role.id))
        db.commit()
        m101_id = str(m101.id)
        m150_id = str(m150.id)

    # Vikram Trainer (+919800000003) sees 12 assigned members, 8 attended today, zero money fields
    _login(client, "9800000003")
    res = client.get("/api/v1/trainer/members")
    assert res.status_code == 200
    data = res.json()
    assert data["assigned_count"] == 12
    assert data["attended_today_count"] == 8
    _assert_no_money_keys(data)

    # Detail of assigned member #101 contains zero money keys
    d_res = client.get(f"/api/v1/trainer/members/{m101_id}")
    assert d_res.status_code == 200
    _assert_no_money_keys(d_res.json())

    # Unassigned member #150 blocked across ALL trainer endpoints
    assert client.get(f"/api/v1/trainer/members/{m150_id}").status_code == 403
    assert client.post(f"/api/v1/trainer/members/{m150_id}/weights", json={"weight_kg": 70.0}).status_code == 403
    assert (
        client.put(
            f"/api/v1/trainer/members/{m150_id}/workout",
            json={"muscle_group": "Legs", "items": [{"exercise_name": "Squat", "sets": 3, "reps": 10}]},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/trainer/members/{m150_id}/diet/send",
            json={
                "protein_g": 120,
                "carbs_g": 150,
                "fat_g": 45,
                "meals": [{"slot": "breakfast", "items_text": "Oats", "kcal": 350}],
            },
        ).status_code
        == 403
    )

    # Trainer cannot access owner or reception fee/member endpoints
    assert client.get("/api/v1/owner/fees").status_code == 403
    assert client.get("/api/v1/reception/members/search?q=101").status_code == 403

    # Other Trainer sees 0 members and is blocked from Vikram's member #101
    _login(client, "9800000099")
    assert client.get("/api/v1/trainer/members").json()["assigned_count"] == 0
    assert client.get(f"/api/v1/trainer/members/{m101_id}").status_code == 403


def test_weight_progress_workout_builder_and_diet_received_by_member(ctx):
    client, SessionCls = ctx

    # Assigned member #102 (+919900000001)
    with SessionCls() as db:
        m102 = db.scalar(select(MemberProfile).where(MemberProfile.member_number == 102))
        assert m102 is not None
        m102_id = str(m102.id)
        m102_phone = db.get(User, m102.user_id).phone_e164

    _login(client, "9800000003")

    # Add new weigh-in for #102 (goal is muscle_gain: seeded 64.0 -> 66.5; add 68.0 => +4.0 kg, success tone)
    w_res = client.post(f"/api/v1/trainer/members/{m102_id}/weights", json={"weight_kg": 68.0})
    assert w_res.status_code == 200
    detail = client.get(f"/api/v1/trainer/members/{m102_id}").json()
    assert detail["latest_weight_kg"] == 68.0
    assert detail["weight_delta_display"] == "+4.0 kg"
    assert detail["weight_delta_tone"] == "success"

    # Trainer builds and assigns Workout Plan to #102
    wp_res = client.put(
        f"/api/v1/trainer/members/{m102_id}/workout",
        json={
            "muscle_group": "Back & Biceps",
            "items": [
                {"exercise_name": "Lat pulldown", "sets": 4, "reps": 12},
                {"exercise_name": "Plank", "sets": 3, "duration_seconds": 60},
            ],
        },
    )
    assert wp_res.status_code == 200
    assert wp_res.json()["muscle_group"] == "Back & Biceps"
    assert len(wp_res.json()["items"]) == 2

    # Trainer saves and sends Diet Plan to #102 (computed 1730 kcal vs trainer target 1900 kcal)
    dp_res = client.post(
        f"/api/v1/trainer/members/{m102_id}/diet/send",
        json={
            "target_kcal": 1900,
            "protein_g": 150,
            "carbs_g": 200,
            "fat_g": 55,
            "meals": [
                {"slot": "breakfast", "items_text": "Oats + 3 egg white", "kcal": 420},
                {"slot": "lunch", "items_text": "Dal, 2 roti, sabzi, salad", "kcal": 560},
                {"slot": "snack", "items_text": "Fruit + bhuna chana", "kcal": 230},
                {"slot": "dinner", "items_text": "Paneer / chicken + salad", "kcal": 520},
            ],
        },
    )
    assert dp_res.status_code == 200
    assert dp_res.json()["computed_kcal"] == 1730
    assert dp_res.json()["target_kcal"] == 1900
    assert dp_res.json()["sent_to_member_at"] is not None

    # Member #102 logs in and receives BOTH the Workout Plan and the Diet Plan inside the app
    _login(client, m102_phone)
    m_workout = client.get("/api/v1/member/workout/today").json()
    assert m_workout["has_plan"] is True
    assert m_workout["muscle_group"] == "Back & Biceps"
    assert m_workout["trainer_name"] == "Vikram Trainer"
    assert [i["exercise_name"] for i in m_workout["items"]] == ["Lat pulldown", "Plank"]

    m_profile = client.get("/api/v1/member/profile").json()
    assert m_profile["diet"]["has_diet"] is True
    assert m_profile["diet"]["computed_kcal"] == 1730
    assert m_profile["diet"]["target_kcal"] == 1900
    assert m_profile["diet"]["protein_g"] == 150
    assert len(m_profile["diet"]["meals"]) == 4
