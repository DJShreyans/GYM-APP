from datetime import timedelta

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.dates import ist_today
from app.core.money import paise_from_rupees
from app.db.base import Base
from app.db.seed import seed_demo_data
from app.models import Attendance, MemberProfile, Membership, Payment, TrainerAssignment, User


def test_demo_seed_exact_business_targets():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    SessionCls = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    today = ist_today()
    with SessionCls() as db:
        seed_demo_data(db)

        # 200 members
        member_count = db.scalar(select(func.count(MemberProfile.id)))
        assert member_count == 200

        # 86 attendances today: 54 morning, 32 evening
        total_today = db.scalar(select(func.count(Attendance.id)).where(Attendance.attendance_date == today))
        morning_today = db.scalar(
            select(func.count(Attendance.id)).where(Attendance.attendance_date == today, Attendance.batch == "morning")
        )
        evening_today = db.scalar(
            select(func.count(Attendance.id)).where(Attendance.attendance_date == today, Attendance.batch == "evening")
        )
        assert total_today == 86
        assert morning_today == 54
        assert evening_today == 32

        # ₹18,500 collected today (₹6,500 cash, ₹12,000 UPI)
        cash_today = db.scalar(
            select(func.coalesce(func.sum(Payment.amount_paise), 0)).where(
                Payment.paid_date_ist == today, Payment.mode == "cash"
            )
        )
        upi_today = db.scalar(
            select(func.coalesce(func.sum(Payment.amount_paise), 0)).where(
                Payment.paid_date_ist == today, Payment.mode.in_(["upi_counter", "upi_online"])
            )
        )
        assert cash_today == paise_from_rupees(6500)
        assert upi_today == paise_from_rupees(12000)
        assert cash_today + upi_today == paise_from_rupees(18500)

        # ₹42,000 total pending dues
        memberships = list(db.scalars(select(Membership)))
        total_pending = 0
        for ms in memberships:
            paid = db.scalar(
                select(func.coalesce(func.sum(Payment.amount_paise), 0)).where(Payment.membership_id == ms.id)
            )
            total_pending += max(0, ms.price_paise - paid)
        assert total_pending == paise_from_rupees(42000)

        # 18 renewals due in [today, today + 6 days]
        renewals_due = db.scalar(
            select(func.count(Membership.id)).where(
                Membership.status == "active",
                Membership.end_date >= today,
                Membership.end_date <= today + timedelta(days=6),
            )
        )
        assert renewals_due == 18

        # 14 gayab members (active plan covering today, last attendance >= 7 days ago)
        gayab_count = 0
        for ms in memberships:
            if ms.status == "active" and ms.start_date <= today <= ms.end_date:
                last_att = db.scalar(
                    select(func.max(Attendance.attendance_date)).where(Attendance.member_id == ms.member_id)
                )
                anchor = last_att if last_att is not None else ms.start_date
                if (today - anchor).days >= 7:
                    gayab_count += 1
        assert gayab_count == 14

        # 1 trainer with 12 assigned members, of whom 8 attended today
        trainer = db.scalar(select(User).where(User.phone_e164 == "+919800000003"))
        assert trainer is not None
        assigned_ids = list(
            db.scalars(
                select(TrainerAssignment.member_id).where(
                    TrainerAssignment.trainer_user_id == trainer.id,
                    TrainerAssignment.active.is_(True),
                )
            )
        )
        assert len(assigned_ids) == 12
        attended_assigned_today = db.scalar(
            select(func.count(Attendance.id)).where(
                Attendance.attendance_date == today,
                Attendance.member_id.in_(assigned_ids),
            )
        )
        assert attended_assigned_today == 8


def test_owner_settings_mutations_and_audit_log():
    from fastapi.testclient import TestClient
    from app.core.config import Settings, get_settings
    from app.core.security import otp_rate_limiter
    from app.db.session import get_db
    from app.integrations.otp import get_otp_provider
    from app.main import create_app
    from app.models import AuditLog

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
            otp_rate_limit_max_requests=50,
        )

    otp_rate_limiter.reset()
    app = create_app(enable_lifespan_seed=False)
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = override_settings

    with TestClient(app) as client:
        client.post("/api/v1/auth/otp/request", json={"phone": "9800000001"})
        otp = get_otp_provider().last_sent["+919800000001"]
        client.post("/api/v1/auth/otp/verify", json={"phone": "9800000001", "otp": otp})

        # Update gym name & accent color
        res = client.patch("/api/v1/owner/settings/gym", json={"name": "Shakti Gym", "accent_color": "#00E5FF"})
        assert res.status_code == 200
        assert res.json()["name"] == "Shakti Gym"
        assert res.json()["accent_color"] == "#00E5FF"

        # Rotate gate QR
        old_token = res.json()["gate_qr_token"]
        qr_res = client.post("/api/v1/owner/settings/gate-qr/rotate")
        assert qr_res.status_code == 200
        assert qr_res.json()["gate_qr_token"] != old_token
        assert qr_res.json()["gate_qr_svg_data_url"].startswith("data:image/svg+xml;base64,")

        # Update plan price -> creates plan_price_changed audit log
        plans = client.get("/api/v1/owner/settings").json()["plans"]
        p_res = client.patch(f"/api/v1/owner/settings/plans/{plans[0]['id']}", json={"price_paise": 160000})
        assert p_res.status_code == 200
        assert p_res.json()["price_display"] == "₹1,600"

        # Create staff account
        s_res = client.post(
            "/api/v1/owner/settings/staff",
            json={"phone": "9811112222", "full_name": "Kiran Frontdesk", "roles": ["reception"]},
        )
        assert s_res.status_code == 201
        assert s_res.json()["roles"][0]["code"] == "reception"

    with SessionCls() as db:
        actions = list(db.scalars(select(AuditLog.action)))
        assert "gym_settings_updated" in actions
        assert "gate_qr_rotated" in actions
        assert "plan_price_changed" in actions
        assert "staff_updated" in actions

