import math
import uuid
from datetime import date, datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, selectinload

from app.core.dates import (
    IST,
    compute_batch,
    compute_renewal_start_date,
    compute_streak,
    compute_validity_end_date,
    ist_today,
    to_ist_date,
)
from app.core.money import compute_pending_paise, format_inr
from app.integrations.payments import PaymentGateway, VerifiedPaymentWebhook
from app.models import (
    Attendance,
    AuditLog,
    DietPlan,
    Gym,
    MemberProfile,
    Membership,
    Payment,
    Plan,
    Role,
    User,
    UserRole,
    WorkoutItem,
    WorkoutLog,
    WorkoutPlan,
)
from app.schemas.phase3 import (
    ExpiredScanAlertOut,
    JoiningOrderOut,
    JoiningOrderStatusOut,
    MemberDietMealOut,
    MemberDietSummaryOut,
    MemberHomeOut,
    MemberMembershipSummaryOut,
    MemberPaymentItemOut,
    MemberProfileOut,
    QrScanIn,
    QrScanOut,
    StreakOut,
    WeekDayBoxOut,
    WorkoutItemOut,
    WorkoutTodayOut,
)
from app.services.phase2 import format_time_12h


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute distance in meters between two WGS84 coordinates."""
    r = 6_371_000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _ensure_member_profile(db: Session, gym: Gym, user: User) -> MemberProfile:
    mp = db.scalar(
        select(MemberProfile)
        .options(selectinload(MemberProfile.user))
        .where(MemberProfile.gym_id == gym.id, MemberProfile.user_id == user.id)
    )
    if mp is not None:
        return mp
    member_role = db.scalar(select(Role).where(Role.code == "member"))
    if member_role is not None:
        has_role = db.scalar(
            select(UserRole).where(
                UserRole.gym_id == gym.id, UserRole.user_id == user.id, UserRole.role_id == member_role.id
            )
        )
        if has_role is None:
            db.add(UserRole(gym_id=gym.id, user_id=user.id, role_id=member_role.id))
    max_num = db.scalar(select(func.max(MemberProfile.member_number)).where(MemberProfile.gym_id == gym.id)) or 100
    now_utc = datetime.now(timezone.utc)
    mp = MemberProfile(
        gym_id=gym.id,
        user_id=user.id,
        member_number=max_num + 1,
        whatsapp_opt_in=True,
        consent_recorded_at=now_utc,
        joined_at=now_utc,
    )
    db.add(mp)
    db.flush()
    return mp


def _membership_net_paid(db: Session, membership_id: uuid.UUID) -> int:
    val = db.scalar(
        select(func.coalesce(func.sum(Payment.amount_paise), 0)).where(Payment.membership_id == membership_id)
    )
    return int(val or 0)


def _latest_confirmed_membership(db: Session, gym_id: uuid.UUID, member_id: uuid.UUID) -> Membership | None:
    return db.scalar(
        select(Membership)
        .where(
            Membership.gym_id == gym_id,
            Membership.member_id == member_id,
            Membership.status.in_(["active", "expired"]),
        )
        .order_by(desc(Membership.end_date), desc(Membership.created_at))
        .limit(1)
    )


def get_member_streak(db: Session, gym: Gym, member_id: uuid.UUID) -> StreakOut:
    today = ist_today()
    records = list(
        db.scalars(
            select(Attendance).where(
                Attendance.gym_id == gym.id,
                Attendance.member_id == member_id,
            )
        )
    )
    attended_dates = {r.attendance_date for r in records}
    today_rec = next((r for r in records if r.attendance_date == today), None)
    streak_days = compute_streak(attended_dates, today, weekly_off_weekday=gym.weekly_off_weekday)

    # Monday..Sunday of current week in IST
    monday = today - timedelta(days=today.weekday())
    labels = ["M", "T", "W", "T", "F", "S", "S"]
    week_boxes = [
        WeekDayBoxOut(
            label=labels[i],
            date_ist=monday + timedelta(days=i),
            attended=(monday + timedelta(days=i)) in attended_dates,
            is_today=(monday + timedelta(days=i)) == today,
            is_weekly_off=(gym.weekly_off_weekday == i),
        )
        for i in range(7)
    ]

    return StreakOut(
        streak_days=streak_days,
        attended_today=today_rec is not None,
        today_time_display=format_time_12h(today_rec.checked_in_at) if today_rec else None,
        today_batch=today_rec.batch if today_rec else None,
        week_boxes=week_boxes,
    )


def get_member_home(db: Session, gym: Gym, user: User) -> MemberHomeOut:
    mp = _ensure_member_profile(db, gym, user)
    db.commit()
    today = ist_today()
    latest = _latest_confirmed_membership(db, gym.id, mp.id)
    streak = get_member_streak(db, gym, mp.id)

    has_active = False
    summary: MemberMembershipSummaryOut | None = None
    next_start = today

    if latest is not None:
        days_left = (latest.end_date - today).days
        paid = _membership_net_paid(db, latest.id)
        pending = compute_pending_paise(latest.price_paise, paid)
        next_start = compute_renewal_start_date(latest.end_date, today)
        if latest.status == "active" and latest.end_date >= today:
            has_active = True
            ms_status = "expiring_soon" if days_left <= 6 else "active"
        else:
            ms_status = "expired"

        summary = MemberMembershipSummaryOut(
            membership_id=latest.id,
            plan_name=latest.plan_name_snapshot,
            start_date=latest.start_date,
            end_date=latest.end_date,
            days_left=days_left,
            status=ms_status,
            price_paise=latest.price_paise,
            paid_paise=paid,
            pending_paise=pending,
            pending_display=format_inr(pending),
        )

    return MemberHomeOut(
        member_id=mp.id,
        member_number=mp.member_number,
        full_name=user.full_name,
        phone_e164=user.phone_e164,
        goal=mp.goal,
        has_active_plan=has_active,
        active_membership=summary,
        streak_days=streak.streak_days,
        attended_today=streak.attended_today,
        next_start_date=next_start,
    )


def create_joining_order(
    db: Session,
    gym: Gym,
    user: User,
    plan_id: uuid.UUID,
    full_name: str | None,
    gateway: PaymentGateway,
) -> JoiningOrderOut:
    if full_name and full_name.strip():
        user.full_name = full_name.strip()

    mp = _ensure_member_profile(db, gym, user)
    plan = db.scalar(select(Plan).where(Plan.id == plan_id, Plan.gym_id == gym.id, Plan.is_active.is_(True)))
    if plan is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan nahi mila.")

    today = ist_today()
    prior = _latest_confirmed_membership(db, gym.id, mp.id)
    start_d = compute_renewal_start_date(prior.end_date if prior else None, today)
    end_d = compute_validity_end_date(start_d, plan.duration_months)
    kind = "new" if prior is None else "renewal"

    ms_id = uuid.uuid4()
    gw_order = gateway.create_order(plan.price_paise, receipt_ref=ms_id.hex[:16])

    ms = Membership(
        id=ms_id,
        gym_id=gym.id,
        member_id=mp.id,
        plan_id=plan.id,
        plan_name_snapshot=plan.name,
        price_paise=plan.price_paise,
        start_date=start_d,
        end_date=end_d,
        kind=kind,
        status="pending_payment",
        gateway_order_id=gw_order.order_id,
        created_by_user_id=user.id,
    )
    db.add(ms)
    db.commit()

    return JoiningOrderOut(
        order_id=gw_order.order_id,
        membership_id=ms.id,
        plan_name=plan.name,
        start_date=start_d,
        end_date=end_d,
        amount_paise=plan.price_paise,
        amount_display=format_inr(plan.price_paise),
        provider=gw_order.provider,
        status=ms.status,
    )


def get_joining_order_status(db: Session, gym_id: uuid.UUID, user: User, order_id: str) -> JoiningOrderStatusOut:
    mp = db.scalar(select(MemberProfile).where(MemberProfile.gym_id == gym_id, MemberProfile.user_id == user.id))
    if mp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order nahi mila.")
    ms = db.scalar(
        select(Membership).where(
            Membership.gym_id == gym_id,
            Membership.member_id == mp.id,
            Membership.gateway_order_id == order_id,
        )
    )
    if ms is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order nahi mila.")

    paid = _membership_net_paid(db, ms.id) > 0
    welcome = (
        f"Swagat hai {user.full_name}! Aapka {ms.plan_name_snapshot} plan "
        f"({ms.start_date.strftime('%d %b')} - {ms.end_date.strftime('%d %b %Y')}) chalu ho gaya."
        if ms.status == "active"
        else None
    )
    return JoiningOrderStatusOut(
        order_id=order_id,
        membership_id=ms.id,
        membership_status=ms.status,
        payment_recorded=paid,
        welcome_message=welcome,
    )


def process_payment_webhook(db: Session, event: VerifiedPaymentWebhook) -> dict[str, str]:
    # 1. Idempotency by gateway_payment_id
    existing_payment = db.scalar(select(Payment).where(Payment.gateway_payment_id == event.payment_id))
    if existing_payment is not None:
        return {"status": "already_processed", "membership_id": str(existing_payment.membership_id)}

    ms = db.scalar(select(Membership).where(Membership.gateway_order_id == event.order_id))
    if ms is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order nahi mila.")

    # 2. If membership already activated (duplicate callback with new payment_id), do not double-charge or double-activate
    if ms.status == "active":
        return {"status": "already_processed", "membership_id": str(ms.id)}

    if event.status in {"failed", "cancelled"}:
        if ms.status == "pending_payment":
            ms.status = "payment_failed" if event.status == "failed" else "cancelled"
            db.add(
                AuditLog(
                    gym_id=ms.gym_id,
                    actor_user_id=ms.created_by_user_id,
                    action=f"online_payment_{event.status}",
                    entity_type="membership",
                    entity_id=str(ms.id),
                    metadata_json={"order_id": event.order_id, "payment_id": event.payment_id},
                )
            )
            db.commit()
        return {"status": ms.status, "membership_id": str(ms.id)}

    # event.status == "paid"
    if event.amount_paise != ms.price_paise:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Amount mismatch in payment webhook.")

    if ms.status != "pending_payment":
        # Do not silently resurrect a failed/cancelled order with a late/stale webhook without review
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Order state '{ms.status}' cannot be activated.")

    today = ist_today()
    now_utc = datetime.now(timezone.utc)
    ms.status = "active"
    db.add(
        Payment(
            gym_id=ms.gym_id,
            membership_id=ms.id,
            member_id=ms.member_id,
            amount_paise=event.amount_paise,
            mode="upi_online",
            gateway_order_id=event.order_id,
            gateway_payment_id=event.payment_id,
            is_reversal=False,
            recorded_by_user_id=None,
            paid_at=now_utc,
            paid_date_ist=today,
        )
    )
    db.add(
        AuditLog(
            gym_id=ms.gym_id,
            actor_user_id=ms.created_by_user_id,
            action="online_payment_verified",
            entity_type="membership",
            entity_id=str(ms.id),
            metadata_json={"order_id": event.order_id, "payment_id": event.payment_id, "amount_paise": event.amount_paise},
        )
    )
    db.commit()
    return {"status": "activated", "membership_id": str(ms.id)}


def scan_gate_qr(db: Session, gym: Gym, user: User, body: QrScanIn) -> QrScanOut:
    mp = _ensure_member_profile(db, gym, user)
    streak = get_member_streak(db, gym, mp.id)

    if body.qr_token.strip() != gym.gate_qr_token:
        return QrScanOut(
            outcome="invalid_qr",
            message="Yeh valid Gate QR nahi hai. Gate par laga QR scan karein.",
            streak=streak,
        )

    dist_m: int | None = None
    if gym.latitude is not None and gym.longitude is not None:
        if body.location_denied or body.latitude is None or body.longitude is None:
            return QrScanOut(
                outcome="location_required",
                message="Location band hai — gate entry ke liye Reception par attendance lagwayein.",
                streak=streak,
            )
        dist = haversine_meters(gym.latitude, gym.longitude, body.latitude, body.longitude)
        dist_m = int(round(dist))
        if dist > gym.checkin_radius_m:
            return QrScanOut(
                outcome="out_of_range",
                message=f"Aap gym se {dist_m}m door hain. Gate ke paas aake scan karein.",
                distance_meters=dist_m,
                streak=streak,
            )

    today = ist_today()
    now_utc = datetime.now(timezone.utc)

    # Check active plan covering today first (unless already checked in today)
    existing = db.scalar(
        select(Attendance).where(
            Attendance.gym_id == gym.id,
            Attendance.member_id == mp.id,
            Attendance.attendance_date == today,
        )
    )
    if existing is not None:
        return QrScanOut(
            outcome="already_checked_in",
            message="Aaj ki attendance pehle se lagi hai.",
            time_display=format_time_12h(existing.checked_in_at),
            batch="Morning" if existing.batch == "morning" else "Evening",
            distance_meters=dist_m,
            streak=streak,
        )

    active_ms = db.scalar(
        select(Membership)
        .where(
            Membership.gym_id == gym.id,
            Membership.member_id == mp.id,
            Membership.status == "active",
            Membership.start_date <= today,
            Membership.end_date >= today,
        )
        .limit(1)
    )
    if active_ms is None:
        # Log alert so Reception sees the expired scan attempt
        db.add(
            AuditLog(
                gym_id=gym.id,
                actor_user_id=user.id,
                action="expired_gate_scan",
                entity_type="member_profile",
                entity_id=str(mp.id),
                metadata_json={
                    "member_id": str(mp.id),
                    "member_number": mp.member_number,
                    "member_name": user.full_name,
                    "scanned_date_ist": today.isoformat(),
                },
            )
        )
        db.commit()
        return QrScanOut(
            outcome="expired",
            message="Aapka plan khatam ho chuka hai! Reception par renew karein.",
            distance_meters=dist_m,
            streak=streak,
        )

    batch = compute_batch(now_utc, gym.morning_cutoff_time)
    att = Attendance(
        gym_id=gym.id,
        member_id=mp.id,
        attendance_date=today,
        checked_in_at=now_utc,
        batch=batch,
        source="qr",
        latitude=body.latitude,
        longitude=body.longitude,
        within_geofence=True,
    )
    db.add(att)
    db.commit()

    updated_streak = get_member_streak(db, gym, mp.id)
    return QrScanOut(
        outcome="checked_in",
        message="Attendance lag gayi",
        time_display=format_time_12h(now_utc),
        batch="Morning" if batch == "morning" else "Evening",
        distance_meters=dist_m,
        streak=updated_streak,
    )


def get_today_expired_scan_alerts(db: Session, gym_id: uuid.UUID) -> list[ExpiredScanAlertOut]:
    today = ist_today()
    logs = list(
        db.scalars(
            select(AuditLog)
            .where(AuditLog.gym_id == gym_id, AuditLog.action == "expired_gate_scan")
            .order_by(desc(AuditLog.created_at))
            .limit(20)
        )
    )
    alerts: list[ExpiredScanAlertOut] = []
    seen_members: set[str] = set()
    for log in logs:
        if to_ist_date(log.created_at) != today:
            continue
        mid = str(log.metadata_json.get("member_id", log.entity_id))
        if mid in seen_members:
            continue
        seen_members.add(mid)
        alerts.append(
            ExpiredScanAlertOut(
                id=log.id,
                member_id=uuid.UUID(mid),
                member_number=int(log.metadata_json.get("member_number", 0)),
                member_name=str(log.metadata_json.get("member_name", "Member")),
                time_display=format_time_12h(log.created_at),
                scanned_at=log.created_at,
            )
        )
    return alerts


def get_member_workout_today(db: Session, gym_id: uuid.UUID, user: User) -> WorkoutTodayOut:
    mp = db.scalar(select(MemberProfile).where(MemberProfile.gym_id == gym_id, MemberProfile.user_id == user.id))
    if mp is None:
        return WorkoutTodayOut(has_plan=False)

    wp = db.scalar(
        select(WorkoutPlan)
        .options(selectinload(WorkoutPlan.items))
        .where(WorkoutPlan.gym_id == gym_id, WorkoutPlan.member_id == mp.id, WorkoutPlan.is_active.is_(True))
        .order_by(desc(WorkoutPlan.updated_at))
        .limit(1)
    )
    if wp is None or not wp.items:
        return WorkoutTodayOut(has_plan=False)

    trainer = db.scalar(select(User).where(User.id == wp.trainer_user_id))
    today = ist_today()
    completed_ids = {
        wl.workout_item_id
        for wl in db.scalars(
            select(WorkoutLog).where(
                WorkoutLog.gym_id == gym_id,
                WorkoutLog.member_id == mp.id,
                WorkoutLog.log_date == today,
            )
        )
    }

    items_out: list[WorkoutItemOut] = []
    abhi_assigned = False
    for item in sorted(wp.items, key=lambda i: i.sort_order):
        done = item.id in completed_ids
        is_current = False
        if not done and not abhi_assigned:
            is_current = True
            abhi_assigned = True
        if item.duration_seconds is not None:
            presc = f"{item.sets}×{item.duration_seconds} sec"
        else:
            presc = f"{item.sets}×{item.reps or 0}"
        items_out.append(
            WorkoutItemOut(
                id=item.id,
                exercise_name=item.exercise_name,
                sets=item.sets,
                reps=item.reps,
                duration_seconds=item.duration_seconds,
                prescription_display=presc,
                completed_today=done,
                is_current=is_current,
            )
        )

    return WorkoutTodayOut(
        has_plan=True,
        muscle_group=wp.muscle_group,
        trainer_name=trainer.full_name if trainer else None,
        completed_count=sum(1 for i in items_out if i.completed_today),
        total_count=len(items_out),
        items=items_out,
    )


def toggle_workout_item(
    db: Session,
    gym_id: uuid.UUID,
    user: User,
    item_id: uuid.UUID,
) -> WorkoutTodayOut:
    mp = db.scalar(select(MemberProfile).where(MemberProfile.gym_id == gym_id, MemberProfile.user_id == user.id))
    if mp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member profile nahi mila.")

    item = db.scalar(
        select(WorkoutItem)
        .join(WorkoutPlan, WorkoutItem.workout_plan_id == WorkoutPlan.id)
        .where(
            WorkoutItem.id == item_id,
            WorkoutPlan.gym_id == gym_id,
            WorkoutPlan.member_id == mp.id,
            WorkoutPlan.is_active.is_(True),
        )
    )
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exercise item nahi mila.")

    today = ist_today()
    existing = db.scalar(
        select(WorkoutLog).where(
            WorkoutLog.gym_id == gym_id,
            WorkoutLog.member_id == mp.id,
            WorkoutLog.workout_item_id == item.id,
            WorkoutLog.log_date == today,
        )
    )
    if existing is not None:
        db.delete(existing)
    else:
        db.add(
            WorkoutLog(
                gym_id=gym_id,
                member_id=mp.id,
                workout_item_id=item.id,
                log_date=today,
                completed_at=datetime.now(timezone.utc),
            )
        )
    db.commit()
    return get_member_workout_today(db, gym_id, user)


def get_member_profile(db: Session, gym: Gym, user: User) -> MemberProfileOut:
    mp = _ensure_member_profile(db, gym, user)
    db.commit()

    payments = list(
        db.scalars(
            select(Payment)
            .where(Payment.gym_id == gym.id, Payment.member_id == mp.id)
            .order_by(desc(Payment.paid_at))
        )
    )
    ms_ids = {p.membership_id for p in payments}
    ms_map = (
        {ms.id: ms for ms in db.scalars(select(Membership).where(Membership.id.in_(ms_ids)))}
        if ms_ids
        else {}
    )
    payment_items = [
        MemberPaymentItemOut(
            id=p.id,
            plan_name=ms_map[p.membership_id].plan_name_snapshot if p.membership_id in ms_map else "Plan",
            amount_paise=p.amount_paise,
            amount_display=format_inr(p.amount_paise),
            mode=p.mode,
            is_reversal=p.is_reversal,
            paid_date_ist=p.paid_date_ist,
        )
        for p in payments
    ]

    dp = db.scalar(
        select(DietPlan)
        .options(selectinload(DietPlan.meals))
        .where(
            DietPlan.gym_id == gym.id,
            DietPlan.member_id == mp.id,
            DietPlan.sent_to_member_at.is_not(None),
        )
        .order_by(desc(DietPlan.updated_at))
        .limit(1)
    )
    if dp is None:
        diet_out = MemberDietSummaryOut(has_diet=False)
    else:
        trainer = db.scalar(select(User).where(User.id == dp.trainer_user_id))
        meals = [
            MemberDietMealOut(slot=m.slot, items_text=m.items_text, kcal=m.kcal)
            for m in sorted(dp.meals, key=lambda x: x.sort_order)
        ]
        diet_out = MemberDietSummaryOut(
            has_diet=True,
            trainer_name=trainer.full_name if trainer else None,
            target_kcal=dp.target_kcal,
            computed_kcal=sum(m.kcal for m in meals),
            protein_g=dp.protein_g,
            carbs_g=dp.carbs_g,
            fat_g=dp.fat_g,
            meals=meals,
        )

    return MemberProfileOut(
        member_id=mp.id,
        member_number=mp.member_number,
        full_name=user.full_name,
        phone_e164=user.phone_e164,
        goal=mp.goal,
        payments=payment_items,
        diet=diet_out,
    )
