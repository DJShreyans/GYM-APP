import random
import secrets
import uuid
from datetime import datetime, time, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.dates import IST, compute_validity_end_date, ist_today
from app.core.money import paise_from_rupees
from app.models import (
    Attendance,
    DietPlan,
    Exercise,
    Gym,
    Meal,
    MemberProfile,
    Membership,
    Payment,
    Plan,
    Role,
    TrainerAssignment,
    User,
    UserRole,
    WeightLog,
    WorkoutItem,
    WorkoutPlan,
)

ROLE_DEFINITIONS = [
    ("member", "Member"),
    ("reception", "Reception"),
    ("trainer", "Trainer"),
    ("owner", "Malik"),
]

DEFAULT_PLANS = [
    {
        "name": "1 Mahina",
        "duration_months": 1,
        "price_paise": paise_from_rupees(1500),
        "includes_text": "Gym + cardio",
        "badge_text": None,
        "includes_diet_plan": False,
        "includes_trainer_support": False,
        "includes_qr_entry": True,
        "is_default_selected": False,
        "sort_order": 1,
    },
    {
        "name": "3 Mahine",
        "duration_months": 3,
        "price_paise": paise_from_rupees(3999),
        "includes_text": "Gym + cardio + diet plan",
        "badge_text": "POPULAR",
        "includes_diet_plan": True,
        "includes_trainer_support": True,
        "includes_qr_entry": True,
        "is_default_selected": True,
        "sort_order": 2,
    },
    {
        "name": "12 Mahine",
        "duration_months": 12,
        "price_paise": paise_from_rupees(12999),
        "includes_text": "Gym + cardio + diet plan",
        "badge_text": "2 mahine free",
        "includes_diet_plan": True,
        "includes_trainer_support": True,
        "includes_qr_entry": True,
        "is_default_selected": False,
        "sort_order": 3,
    },
]

DEFAULT_EXERCISES = [
    ("Bench press", "Chest & Triceps", "reps"),
    ("Incline dumbbell press", "Chest & Triceps", "reps"),
    ("Cable fly", "Chest & Triceps", "reps"),
    ("Tricep pushdown", "Chest & Triceps", "reps"),
    ("Plank", "Core", "seconds"),
    ("Barbell squat", "Legs", "reps"),
    ("Lat pulldown", "Back & Biceps", "reps"),
    ("Dumbbell shoulder press", "Shoulders", "reps"),
]

INDIAN_FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Rohan", "Kabir", "Arjun", "Siddharth", "Karan",
    "Rahul", "Vikram", "Neha", "Priya", "Ananya", "Pooja", "Sneha", "Kavya",
    "Deepak", "Manish", "Suresh", "Rakesh", "Gaurav", "Nikhil", "Varun", "Tushar",
    "Meera", "Riya", "Shreya", "Komal", "Harsh", "Yash", "Mohit", "Prateek",
]
INDIAN_LAST_NAMES = [
    "Sharma", "Verma", "Gupta", "Patel", "Singh", "Yadav", "Jain", "Agarwal",
    "Mehta", "Nair", "Kumar", "Mishra", "Chauhan", "Joshi", "Malhotra", "Kapoor",
]


def ensure_base_gym_and_roles(db: Session) -> tuple[Gym, dict[str, Role], list[Plan]]:
    roles_by_code: dict[str, Role] = {}
    for code, label in ROLE_DEFINITIONS:
        role = db.scalar(select(Role).where(Role.code == code))
        if role is None:
            role = Role(code=code, label=label)
            db.add(role)
            db.flush()
        roles_by_code[code] = role

    gym = db.scalar(select(Gym).limit(1))
    if gym is None:
        gym = Gym(
            name="Aapka Gym",
            accent_color="#C6F432",
            opening_time=time(5, 30),
            weekly_off_weekday=6,  # Sunday
            morning_cutoff_time=time(12, 0),
            latitude=28.6139,
            longitude=77.2090,
            checkin_radius_m=150,
            gate_qr_token=f"AGY-GATE-{secrets.token_urlsafe(12)}",
        )
        db.add(gym)
        db.flush()

    existing_plans = list(db.scalars(select(Plan).where(Plan.gym_id == gym.id).order_by(Plan.sort_order)))
    if not existing_plans:
        for plan_def in DEFAULT_PLANS:
            plan = Plan(gym_id=gym.id, **plan_def)
            db.add(plan)
            existing_plans.append(plan)
        db.flush()

    if db.scalar(select(func.count(Exercise.id))) == 0:
        for name, muscle_group, default_unit in DEFAULT_EXERCISES:
            db.add(Exercise(gym_id=gym.id, name=name, muscle_group=muscle_group, default_unit=default_unit))
        db.flush()

    return gym, roles_by_code, existing_plans


def _upsert_user_with_roles(
    db: Session,
    gym: Gym,
    roles_by_code: dict[str, Role],
    phone_e164: str,
    full_name: str,
    role_codes: list[str],
) -> User:
    user = db.scalar(select(User).where(User.gym_id == gym.id, User.phone_e164 == phone_e164))
    if user is None:
        user = User(gym_id=gym.id, phone_e164=phone_e164, full_name=full_name, is_active=True)
        db.add(user)
        db.flush()
    existing_role_ids = {ur.role_id for ur in db.scalars(select(UserRole).where(UserRole.user_id == user.id))}
    for code in role_codes:
        role = roles_by_code[code]
        if role.id not in existing_role_ids:
            db.add(UserRole(gym_id=gym.id, user_id=user.id, role_id=role.id))
            existing_role_ids.add(role.id)
    db.flush()
    return user


def seed_demo_data(db: Session) -> dict[str, int]:
    """Seed deterministic demo dataset matching the prompt's exact target metrics.

    Targets relative to today (IST):
    - 200 members
    - 86 attendances today (54 morning, 32 evening)
    - ₹18,500 collected today (₹6,500 cash, ₹12,000 UPI, using part payments)
    - ₹42,000 total pending dues
    - 18 renewals due (ending today..today+6, not renewed)
    - 14 gayab members (active plan, 7+ days without attendance)
    - 1 primary trainer with 12 assigned members, of whom 8 attended today
    """
    gym, roles_by_code, plans = ensure_base_gym_and_roles(db)

    existing_member_count = db.scalar(
        select(func.count(MemberProfile.id)).where(MemberProfile.gym_id == gym.id)
    ) or 0
    if existing_member_count >= 200:
        return {"members": existing_member_count, "seeded": 0}

    # Fixed demo staff accounts for quick login & testing
    owner_user = _upsert_user_with_roles(db, gym, roles_by_code, "+919800000001", "Rajesh Malik", ["owner"])
    _upsert_user_with_roles(db, gym, roles_by_code, "+919800000002", "Sunita Reception", ["reception"])
    trainer_user = _upsert_user_with_roles(db, gym, roles_by_code, "+919800000003", "Vikram Trainer", ["trainer"])
    # Multi-role account (Reception + Trainer) for testing server-constrained role picker
    _upsert_user_with_roles(db, gym, roles_by_code, "+919800000005", "Amit Staff", ["reception", "trainer"])

    today = ist_today()
    rng = random.Random(20261230)
    plan_1m, plan_3m, plan_12m = plans[0], plans[1], plans[2]

    def ist_dt(d, hour: int, minute: int) -> datetime:
        return datetime(d.year, d.month, d.day, hour, minute, tzinfo=IST).astimezone(timezone.utc)

    # Create 200 members (#101 to #300; #101 is the fixed demo member login +919800000004)
    members: list[MemberProfile] = []
    goals = ["fat_loss", "muscle_gain", "fitness"]
    for idx in range(200):
        member_num = 101 + idx
        if idx == 0:
            phone = "+919800000004"
            name = "Arjun Member"
        else:
            phone = f"+9199000{idx:05d}"
            name = f"{INDIAN_FIRST_NAMES[idx % len(INDIAN_FIRST_NAMES)]} {INDIAN_LAST_NAMES[(idx * 3) % len(INDIAN_LAST_NAMES)]}"
        u = _upsert_user_with_roles(db, gym, roles_by_code, phone, name, ["member"])
        profile = MemberProfile(
            gym_id=gym.id,
            user_id=u.id,
            member_number=member_num,
            goal=goals[idx % len(goals)],
            has_personal_trainer=(idx < 12),
            whatsapp_opt_in=True,
            consent_recorded_at=ist_dt(today - timedelta(days=30), 9, 0),
            joined_at=ist_dt(today - timedelta(days=45), 9, 0),
        )
        db.add(profile)
        members.append(profile)
    db.flush()

    # Assign first 12 members (#101..#112) to Vikram Trainer; first 8 will attend today
    for m in members[:12]:
        db.add(
            TrainerAssignment(
                gym_id=gym.id,
                trainer_user_id=trainer_user.id,
                member_id=m.id,
                active=True,
                assigned_at=ist_dt(today - timedelta(days=20), 10, 0),
            )
        )
        # Seed initial + latest weight logs for trainer members
        base_w = 78.0 if m.goal == "fat_loss" else 64.0
        delta_w = -4.2 if m.goal == "fat_loss" else 2.5
        db.add(WeightLog(gym_id=gym.id, member_id=m.id, weight_kg=base_w, recorded_by_user_id=trainer_user.id, recorded_at=ist_dt(today - timedelta(days=21), 8, 0)))
        db.add(WeightLog(gym_id=gym.id, member_id=m.id, weight_kg=round(base_w + delta_w, 2), recorded_by_user_id=trainer_user.id, recorded_at=ist_dt(today - timedelta(days=1), 8, 0)))

    # Give demo member #101 the exact sample Workout & Diet plans
    wp = WorkoutPlan(
        gym_id=gym.id,
        member_id=members[0].id,
        trainer_user_id=trainer_user.id,
        muscle_group="Chest & Triceps",
        is_active=True,
    )
    db.add(wp)
    db.flush()
    sample_workout = [
        ("Bench press", 4, 10, None),
        ("Incline dumbbell press", 3, 12, None),
        ("Cable fly", 3, 15, None),
        ("Tricep pushdown", 3, 12, None),
        ("Plank", 3, None, 45),
    ]
    for order, (ename, sets, reps, dur) in enumerate(sample_workout):
        db.add(
            WorkoutItem(
                gym_id=gym.id,
                workout_plan_id=wp.id,
                exercise_name=ename,
                sets=sets,
                reps=reps,
                duration_seconds=dur,
                sort_order=order,
            )
        )

    dp = DietPlan(
        gym_id=gym.id,
        member_id=members[0].id,
        trainer_user_id=trainer_user.id,
        target_kcal=1800,
        protein_g=140,
        carbs_g=180,
        fat_g=50,
        sent_to_member_at=ist_dt(today - timedelta(days=5), 11, 0),
    )
    db.add(dp)
    db.flush()
    sample_meals = [
        ("breakfast", "Oats + 3 egg white", 420),
        ("lunch", "Dal, 2 roti, sabzi, salad", 560),
        ("snack", "Fruit + bhuna chana", 230),
        ("dinner", "Paneer / chicken + salad", 520),
    ]
    for order, (slot, items_text, kcal) in enumerate(sample_meals):
        db.add(Meal(gym_id=gym.id, diet_plan_id=dp.id, slot=slot, items_text=items_text, kcal=kcal, sort_order=order))

    # Partition the 200 members cleanly so every single metric hits exact targets:
    # - 0..17 (18 members): Renewal due (end_date in today..today+6), fully paid
    # - 18..31 (14 members): Gayab (active plan started >= 15 days ago, end_date >= today+10, no attendance in last 9 days)
    # - 32..45 (14 members): Lapsed (expired 3..25 days ago), fully paid
    # - 46..199 (154 members): Active healthy members (end_date >= today+15)
    #
    # Today's fees = ₹18,500 (1,850,000 paise):
    #   Cash: ₹6,500 (650,000 paise)
    #   UPI: ₹12,000 (1,200,000 paise)
    # Total pending dues across memberships = ₹42,000 (4,200,000 paise):
    #   We'll use part payments on 6 specific active memberships (each ₹7,000 pending? Wait:
    #   Plan 3 Mahine = ₹3,999 -> let's use exact integers on 12 Mahine ₹12,999 or 1 Mahina ₹1,500 or custom):
    #   Example:
    #     - 3 members on 12 Mahine (₹12,999 each): paid ₹2,999 each -> ₹10,000 pending each = ₹30,000 pending
    #     - 12 members on 1 Mahina (₹1,500 each): paid ₹500 each -> ₹1,000 pending each = ₹12,000 pending
    #     Total pending = ₹30,000 + ₹12,000 = ₹42,000!
    #   And for TODAY's ₹18,500 collections (paid_date_ist == today):
    #     - Member 180 (new today, 12 Mahine ₹12,999): paid ₹5,000 UPI (part payment, ₹7,999 pending? wait—let's keep total pending EXACT ₹42,000!)
    #     Let's make today's payments come from exact full & part payments whose pending sums cleanly to ₹42,000:
    #     Today's payments (sum = ₹18,500 = ₹6,500 cash + ₹12,000 UPI):
    #       1. Member 180 (new today, 1 Mahina ₹1,500): ₹1,500 Cash (full) -> ₹0 pending
    #       2. Member 181 (new today, 1 Mahina ₹1,500): ₹1,500 Cash (full) -> ₹0 pending
    #       3. Member 182 (new today, 1 Mahina ₹1,500): ₹1,500 Cash (full) -> ₹0 pending
    #       4. Member 183 (renewal today, 1 Mahina ₹1,500): ₹1,500 Cash (full) -> ₹0 pending
    #       5. Member 184 (part payment today on ₹1,500 plan): ₹500 Cash (paid ₹500, pending ₹1,000) -> Cash total = ₹6,500!
    #       6. Member 185 (renewal today, 3 Mahine ₹3,999): ₹3,999 UPI (full) -> ₹0 pending
    #       7. Member 186 (renewal today, 3 Mahine ₹3,999): ₹3,999 UPI (full) -> ₹0 pending
    #       8. Member 187 (part payment today on 12 Mahine ₹12,999): ₹4,002 UPI -> pending ₹8,997? Better: use clean part payment:
    #          Actually: ₹12,000 - ₹3,999 - ₹3,999 = ₹4,002. On ₹12,999 that leaves ₹8,997 pending.
    #          Instead, if 8 renewals/new today use 1 Mahina (₹1,500 × 8 = ₹12,000 UPI, ₹0 pending) OR:
    #          Let's do:
    #          - Members 185..189 (5 renewals today, 1 Mahina ₹1,500 each): 5 × ₹1,500 = ₹7,500 UPI (full, ₹0 pending)
    #          - Member 190 (new today, 12 Mahine ₹12,999): part payment ₹4,500 UPI today -> ₹8,499 pending. Wait: ₹42,000 - ₹8,499 - ₹1,000 = ₹32,501 (awkward).
    #          What if Member 190 already paid ₹4,499 earlier and pays ₹4,500 UPI today (total paid ₹8,999, pending ₹4,000)?
    #          YES! Look how clean that is:
    #          - Cash today: 4 × ₹1,500 (full) + 1 × ₹500 (part payment on ₹1,500, ₹1,000 pending) = ₹6,500 Cash!
    #          - UPI today: 5 × ₹1,500 (full) + 1 × ₹4,500 (second part payment on ₹12,999 where ₹4,499 was paid 10 days ago -> ₹4,000 pending) = ₹12,000 UPI!
    #          Now remaining pending dues needed = ₹42,000 - ₹1,000 - ₹4,000 = ₹37,000!
    #          Let's create ₹37,000 pending across earlier active memberships:
    #          - 3 members (170..172) on 12 Mahine (₹12,999): paid ₹2,999 each earlier -> ₹10,000 pending each = ₹30,000
    #          - 7 members (173..179) on 1 Mahina (₹1,500): paid ₹500 each earlier -> ₹1,000 pending each = ₹7,000
    #          Total pending = ₹1,000 + ₹4,000 + ₹30,000 + ₹7,000 = ₹42,000 EXACT!

    # Today's payment allocations (indices 180..190)
    today_cash_full = {180, 181, 182, 183}
    today_cash_part = 184
    today_upi_full = {185, 186, 187, 188, 189}
    today_upi_part_second = 190
    earlier_12m_part = {170, 171, 172}
    earlier_1m_part = {173, 174, 175, 176, 177, 178, 179}

    for idx, m in enumerate(members):
        if idx < 18:
            # Renewal due in 0..6 days (exclude already renewed)
            days_left = idx % 7
            end_d = today + timedelta(days=days_left)
            start_d = end_d - timedelta(days=89)
            ms = Membership(
                gym_id=gym.id, member_id=m.id, plan_id=plan_3m.id, plan_name_snapshot=plan_3m.name,
                price_paise=plan_3m.price_paise, start_date=start_d, end_date=end_d,
                kind="new", status="active", created_by_user_id=owner_user.id,
            )
            db.add(ms)
            db.flush()
            db.add(Payment(
                gym_id=gym.id, membership_id=ms.id, member_id=m.id, amount_paise=plan_3m.price_paise,
                mode="upi_online", recorded_by_user_id=None, paid_at=ist_dt(start_d, 9, 0), paid_date_ist=start_d,
            ))
        elif 18 <= idx < 32:
            # 14 Gayab members: active plan started 20 days ago, ends in 40 days
            start_d = today - timedelta(days=20)
            end_d = compute_validity_end_date(start_d, plan_3m.duration_months)
            ms = Membership(
                gym_id=gym.id, member_id=m.id, plan_id=plan_3m.id, plan_name_snapshot=plan_3m.name,
                price_paise=plan_3m.price_paise, start_date=start_d, end_date=end_d,
                kind="new", status="active", created_by_user_id=owner_user.id,
            )
            db.add(ms)
            db.flush()
            db.add(Payment(
                gym_id=gym.id, membership_id=ms.id, member_id=m.id, amount_paise=plan_3m.price_paise,
                mode="cash", recorded_by_user_id=owner_user.id, paid_at=ist_dt(start_d, 10, 0), paid_date_ist=start_d,
            ))
        elif 32 <= idx < 46:
            # 14 Lapsed members
            end_d = today - timedelta(days=(idx - 31))
            start_d = end_d - timedelta(days=29)
            ms = Membership(
                gym_id=gym.id, member_id=m.id, plan_id=plan_1m.id, plan_name_snapshot=plan_1m.name,
                price_paise=plan_1m.price_paise, start_date=start_d, end_date=end_d,
                kind="new", status="expired", created_by_user_id=owner_user.id,
            )
            db.add(ms)
            db.flush()
            db.add(Payment(
                gym_id=gym.id, membership_id=ms.id, member_id=m.id, amount_paise=plan_1m.price_paise,
                mode="cash", recorded_by_user_id=owner_user.id, paid_at=ist_dt(start_d, 11, 0), paid_date_ist=start_d,
            ))
        elif idx in today_cash_full:
            start_d = today
            end_d = compute_validity_end_date(start_d, plan_1m.duration_months)
            kind = "renewal" if idx == 183 else "new"
            ms = Membership(
                gym_id=gym.id, member_id=m.id, plan_id=plan_1m.id, plan_name_snapshot=plan_1m.name,
                price_paise=plan_1m.price_paise, start_date=start_d, end_date=end_d,
                kind=kind, status="active", created_by_user_id=owner_user.id,
            )
            db.add(ms)
            db.flush()
            db.add(Payment(
                gym_id=gym.id, membership_id=ms.id, member_id=m.id, amount_paise=plan_1m.price_paise,
                mode="cash", recorded_by_user_id=owner_user.id, paid_at=ist_dt(today, 8, 30), paid_date_ist=today,
            ))
        elif idx == today_cash_part:
            start_d = today
            end_d = compute_validity_end_date(start_d, plan_1m.duration_months)
            ms = Membership(
                gym_id=gym.id, member_id=m.id, plan_id=plan_1m.id, plan_name_snapshot=plan_1m.name,
                price_paise=plan_1m.price_paise, start_date=start_d, end_date=end_d,
                kind="new", status="active", created_by_user_id=owner_user.id,
            )
            db.add(ms)
            db.flush()
            db.add(Payment(
                gym_id=gym.id, membership_id=ms.id, member_id=m.id, amount_paise=paise_from_rupees(500),
                mode="cash", recorded_by_user_id=owner_user.id, paid_at=ist_dt(today, 9, 15), paid_date_ist=today,
            ))
        elif idx in today_upi_full:
            start_d = today
            end_d = compute_validity_end_date(start_d, plan_1m.duration_months)
            ms = Membership(
                gym_id=gym.id, member_id=m.id, plan_id=plan_1m.id, plan_name_snapshot=plan_1m.name,
                price_paise=plan_1m.price_paise, start_date=start_d, end_date=end_d,
                kind="renewal", status="active", created_by_user_id=owner_user.id,
            )
            db.add(ms)
            db.flush()
            db.add(Payment(
                gym_id=gym.id, membership_id=ms.id, member_id=m.id, amount_paise=plan_1m.price_paise,
                mode="upi_counter", upi_ref=f"UTR4001{idx}", recorded_by_user_id=owner_user.id,
                paid_at=ist_dt(today, 10, idx - 180), paid_date_ist=today,
            ))
        elif idx == today_upi_part_second:
            start_d = today - timedelta(days=10)
            end_d = compute_validity_end_date(start_d, plan_12m.duration_months)
            ms = Membership(
                gym_id=gym.id, member_id=m.id, plan_id=plan_12m.id, plan_name_snapshot=plan_12m.name,
                price_paise=plan_12m.price_paise, start_date=start_d, end_date=end_d,
                kind="renewal", status="active", created_by_user_id=owner_user.id,
            )
            db.add(ms)
            db.flush()
            db.add(Payment(
                gym_id=gym.id, membership_id=ms.id, member_id=m.id, amount_paise=paise_from_rupees(4499),
                mode="upi_counter", upi_ref="UTR399900", recorded_by_user_id=owner_user.id,
                paid_at=ist_dt(start_d, 10, 0), paid_date_ist=start_d,
            ))
            db.add(Payment(
                gym_id=gym.id, membership_id=ms.id, member_id=m.id, amount_paise=paise_from_rupees(4500),
                mode="upi_counter", upi_ref="UTR400190", recorded_by_user_id=owner_user.id,
                paid_at=ist_dt(today, 11, 20), paid_date_ist=today,
            ))
        elif idx in earlier_12m_part:
            start_d = today - timedelta(days=12)
            end_d = compute_validity_end_date(start_d, plan_12m.duration_months)
            ms = Membership(
                gym_id=gym.id, member_id=m.id, plan_id=plan_12m.id, plan_name_snapshot=plan_12m.name,
                price_paise=plan_12m.price_paise, start_date=start_d, end_date=end_d,
                kind="new", status="active", created_by_user_id=owner_user.id,
            )
            db.add(ms)
            db.flush()
            db.add(Payment(
                gym_id=gym.id, membership_id=ms.id, member_id=m.id, amount_paise=paise_from_rupees(2999),
                mode="upi_counter", upi_ref=f"UTR300{idx}", recorded_by_user_id=owner_user.id,
                paid_at=ist_dt(start_d, 17, 0), paid_date_ist=start_d,
            ))
        elif idx in earlier_1m_part:
            start_d = today - timedelta(days=8)
            end_d = compute_validity_end_date(start_d, plan_1m.duration_months)
            ms = Membership(
                gym_id=gym.id, member_id=m.id, plan_id=plan_1m.id, plan_name_snapshot=plan_1m.name,
                price_paise=plan_1m.price_paise, start_date=start_d, end_date=end_d,
                kind="new", status="active", created_by_user_id=owner_user.id,
            )
            db.add(ms)
            db.flush()
            db.add(Payment(
                gym_id=gym.id, membership_id=ms.id, member_id=m.id, amount_paise=paise_from_rupees(500),
                mode="cash", recorded_by_user_id=owner_user.id,
                paid_at=ist_dt(start_d, 18, 0), paid_date_ist=start_d,
            ))
        else:
            start_d = today - timedelta(days=15 + (idx % 10))
            chosen_plan = plan_3m if idx % 2 == 0 else plan_12m
            end_d = compute_validity_end_date(start_d, chosen_plan.duration_months)
            ms = Membership(
                gym_id=gym.id, member_id=m.id, plan_id=chosen_plan.id, plan_name_snapshot=chosen_plan.name,
                price_paise=chosen_plan.price_paise, start_date=start_d, end_date=end_d,
                kind="new", status="active", created_by_user_id=owner_user.id,
            )
            db.add(ms)
            db.flush()
            db.add(Payment(
                gym_id=gym.id, membership_id=ms.id, member_id=m.id, amount_paise=chosen_plan.price_paise,
                mode="upi_online", recorded_by_user_id=None, paid_at=ist_dt(start_d, 7, 30), paid_date_ist=start_d,
            ))

    # Seed attendances:
    # - Gayab members (18..31) last attended 8..16 days ago (no recent attendance!)
    for idx in range(18, 32):
        gap = 8 + (idx - 18)
        d = today - timedelta(days=gap)
        db.add(Attendance(
            gym_id=gym.id, member_id=members[idx].id, attendance_date=d,
            checked_in_at=ist_dt(d, 7, 15), batch="morning", source="qr", within_geofence=True,
        ))

    # - Today's 86 attendances (54 morning, 32 evening), excluding Gayab (18..31) and Lapsed (32..45)
    #   and ensuring 8 of the first 12 trainer-assigned members attend today (indices 0..7)
    today_attendee_indices = list(range(0, 8)) + list(range(46, 124))  # 8 + 78 = 86!
    for pos, idx in enumerate(today_attendee_indices):
        is_morning = pos < 54
        hour = 6 + (pos % 5) if is_morning else 16 + (pos % 4)
        minute = (pos * 7) % 55
        db.add(Attendance(
            gym_id=gym.id,
            member_id=members[idx].id,
            attendance_date=today,
            checked_in_at=ist_dt(today, hour, minute),
            batch="morning" if is_morning else "evening",
            source="qr",
            within_geofence=True,
        ))

    # - Recent attendance within last 1..5 days for all non-gayab active members
    #   who didn't attend today, so only indices 18..31 (14 members) are gayab.
    today_set = set(today_attendee_indices)
    active_pool = list(range(0, 18)) + list(range(46, 200))
    for pos, idx in enumerate(active_pool):
        if idx in today_set:
            continue
        day_offset = 1 + (pos % 4)
        past_d = today - timedelta(days=day_offset)
        if past_d.weekday() == gym.weekly_off_weekday:
            past_d -= timedelta(days=1)
        is_morning = pos % 2 == 0
        hour = 6 + (pos % 4) if is_morning else 17 + (pos % 3)
        db.add(Attendance(
            gym_id=gym.id,
            member_id=members[idx].id,
            attendance_date=past_d,
            checked_in_at=ist_dt(past_d, hour, (pos * 5) % 55),
            batch="morning" if is_morning else "evening",
            source="qr",
            within_geofence=True,
        ))

    # - Additional multi-day attendance history for trainer members 0..7 to build streaks
    for day_offset in range(1, 7):
        past_d = today - timedelta(days=day_offset)
        if past_d.weekday() == gym.weekly_off_weekday:
            continue
        for idx in range(0, 8):
            db.add(Attendance(
                gym_id=gym.id,
                member_id=members[idx].id,
                attendance_date=past_d,
                checked_in_at=ist_dt(past_d, 7, 10 + idx),
                batch="morning",
                source="qr",
                within_geofence=True,
            ))

    db.commit()
    return {"members": len(members), "seeded": 1}
