import csv
import io
import uuid
from datetime import date, datetime, time, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.dates import (
    IST,
    compute_batch,
    compute_renewal_start_date,
    compute_validity_end_date,
    ist_now,
    ist_today,
)
from app.core.money import compute_pending_paise, format_inr, paise_from_rupees
from app.core.security import normalize_indian_phone
from app.integrations.messaging import WhatsAppClickToChatProvider
from app.models import (
    Attendance,
    AuditLog,
    Gym,
    MemberProfile,
    Membership,
    MessageLog,
    Payment,
    Plan,
    Role,
    TrainerAssignment,
    User,
    UserRole,
)
from app.schemas.phase2 import (
    CsvCommitOut,
    CsvPreviewOut,
    CsvPreviewRowOut,
    FeePaymentCreateIn,
    MemberSearchItemOut,
    OwnerFeesLedgerOut,
    OwnerMemberRowOut,
    PaymentRecordOut,
    ReminderSendOut,
    RenewalItemOut,
    RenewalListOut,
    TodayAttendanceOut,
    TodayAttendanceRowOut,
    WalkInMemberCreateIn,
)

_whatsapp = WhatsAppClickToChatProvider()


def mask_indian_phone(phone_e164: str) -> str:
    """Format +919876543210 -> +91 98XXX XX210."""
    digits = phone_e164.replace("+91", "")
    if len(digits) == 10:
        return f"+91 {digits[:2]}XXX XX{digits[-3:]}"
    return phone_e164


def format_time_12h(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    local = dt.astimezone(IST)
    return local.strftime("%I:%M %p").lstrip("0")


def format_opening_time(t: time) -> str:
    dt = datetime.combine(date(2026, 1, 1), t)
    return dt.strftime("%I:%M %p").lstrip("0")


def _membership_net_paid(db: Session, membership_id: uuid.UUID) -> int:
    val = db.scalar(
        select(func.coalesce(func.sum(Payment.amount_paise), 0)).where(Payment.membership_id == membership_id)
    )
    return int(val or 0)


def _latest_membership_for_member(db: Session, gym_id: uuid.UUID, member_id: uuid.UUID) -> Membership | None:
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


def _build_member_search_item(db: Session, mp: MemberProfile, today: date) -> MemberSearchItemOut:
    latest_ms = _latest_membership_for_member(db, mp.gym_id, mp.id)
    pending_paise = 0
    status_code = "none"
    status_label = "Plan nahi hai"
    plan_name = None
    start_date = None
    end_date = None
    active_ms_id = None
    next_start = today

    if latest_ms is not None:
        plan_name = latest_ms.plan_name_snapshot
        start_date = latest_ms.start_date
        end_date = latest_ms.end_date
        active_ms_id = latest_ms.id
        net_paid = _membership_net_paid(db, latest_ms.id)
        pending_paise = compute_pending_paise(latest_ms.price_paise, net_paid)
        next_start = compute_renewal_start_date(latest_ms.end_date, today)

        days_left = (latest_ms.end_date - today).days
        if days_left < 0:
            status_code = "expired"
            status_label = "Plan khatam"
        elif days_left <= 6:
            status_code = "expiring_soon"
            status_label = "Aaj khatam" if days_left == 0 else f"{days_left} din baaki"
        else:
            status_code = "active"
            status_label = "Active"

    return MemberSearchItemOut(
        member_id=mp.id,
        member_number=mp.member_number,
        full_name=mp.user.full_name,
        phone_e164=mp.user.phone_e164,
        phone_masked=mask_indian_phone(mp.user.phone_e164),
        goal=mp.goal,
        has_personal_trainer=mp.has_personal_trainer,
        status_code=status_code,
        status_label=status_label,
        current_plan_name=plan_name,
        current_start_date=start_date,
        current_end_date=end_date,
        active_membership_id=active_ms_id,
        pending_paise=pending_paise,
        pending_display=format_inr(pending_paise),
        next_start_date=next_start,
    )


def get_today_attendance(db: Session, gym: Gym, batch_filter: str | None = None, trainer_only: bool = False) -> TodayAttendanceOut:
    today = ist_today()
    stmt = (
        select(Attendance)
        .where(Attendance.gym_id == gym.id, Attendance.attendance_date == today)
        .order_by(desc(Attendance.checked_in_at))
    )
    records = list(db.scalars(stmt))

    member_ids = [r.member_id for r in records]
    profiles_by_id: dict[uuid.UUID, MemberProfile] = {}
    if member_ids:
        for mp in db.scalars(
            select(MemberProfile)
            .options(selectinload(MemberProfile.user))
            .where(MemberProfile.id.in_(member_ids))
        ):
            profiles_by_id[mp.id] = mp

    marker_ids = {r.marked_by_user_id for r in records if r.marked_by_user_id is not None}
    markers_by_id: dict[uuid.UUID, str] = {}
    if marker_ids:
        for u in db.scalars(select(User).where(User.id.in_(marker_ids))):
            markers_by_id[u.id] = u.full_name

    # Totals always reflect full day (morning + evening == total)
    morning_count = sum(1 for r in records if r.batch == "morning")
    evening_count = sum(1 for r in records if r.batch == "evening")

    rows: list[TodayAttendanceRowOut] = []
    for r in records:
        mp = profiles_by_id.get(r.member_id)
        if mp is None:
            continue
        if batch_filter in {"morning", "evening"} and r.batch != batch_filter:
            continue
        if trainer_only and not mp.has_personal_trainer:
            continue
        rows.append(
            TodayAttendanceRowOut(
                id=r.id,
                member_id=mp.id,
                member_number=mp.member_number,
                member_name=mp.user.full_name,
                checked_in_at=r.checked_in_at,
                time_display=format_time_12h(r.checked_in_at),
                batch=r.batch,
                source=r.source,
                marked_by_name=markers_by_id.get(r.marked_by_user_id) if r.marked_by_user_id else None,
                has_personal_trainer=mp.has_personal_trainer,
            )
        )

    from app.services.phase3 import get_today_expired_scan_alerts

    return TodayAttendanceOut(
        date_ist=today,
        date_display=today.strftime("%d %b %Y"),
        opening_time_display=format_opening_time(gym.opening_time),
        total_count=morning_count + evening_count,
        morning_count=morning_count,
        evening_count=evening_count,
        rows=rows,
        expired_alerts=get_today_expired_scan_alerts(db, gym.id),
    )


def mark_manual_attendance(
    db: Session,
    gym: Gym,
    member_id: uuid.UUID,
    staff_user_id: uuid.UUID,
    batch_override: str | None = None,
) -> tuple[TodayAttendanceRowOut, bool]:
    mp = db.scalar(
        select(MemberProfile)
        .options(selectinload(MemberProfile.user))
        .where(MemberProfile.id == member_id, MemberProfile.gym_id == gym.id)
    )
    if mp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member nahi mila.")

    today = ist_today()
    existing = db.scalar(
        select(Attendance).where(
            Attendance.gym_id == gym.id,
            Attendance.member_id == mp.id,
            Attendance.attendance_date == today,
        )
    )
    staff = db.scalar(select(User).where(User.id == staff_user_id))
    staff_name = staff.full_name if staff else None

    if existing is not None:
        marker_name = None
        if existing.marked_by_user_id:
            m_user = db.scalar(select(User).where(User.id == existing.marked_by_user_id))
            marker_name = m_user.full_name if m_user else None
        return (
            TodayAttendanceRowOut(
                id=existing.id,
                member_id=mp.id,
                member_number=mp.member_number,
                member_name=mp.user.full_name,
                checked_in_at=existing.checked_in_at,
                time_display=format_time_12h(existing.checked_in_at),
                batch=existing.batch,
                source=existing.source,
                marked_by_name=marker_name,
                has_personal_trainer=mp.has_personal_trainer,
            ),
            True,
        )

    now_utc = datetime.now(timezone.utc)
    batch = batch_override or compute_batch(now_utc, gym.morning_cutoff_time)
    att = Attendance(
        gym_id=gym.id,
        member_id=mp.id,
        attendance_date=today,
        checked_in_at=now_utc,
        batch=batch,
        source="manual",
        marked_by_user_id=staff_user_id,
        within_geofence=True,
    )
    db.add(att)
    db.flush()
    db.add(
        AuditLog(
            gym_id=gym.id,
            actor_user_id=staff_user_id,
            action="manual_attendance",
            entity_type="attendance",
            entity_id=str(att.id),
            metadata_json={"member_id": str(mp.id), "member_number": mp.member_number, "batch": batch},
        )
    )
    db.commit()
    return (
        TodayAttendanceRowOut(
            id=att.id,
            member_id=mp.id,
            member_number=mp.member_number,
            member_name=mp.user.full_name,
            checked_in_at=att.checked_in_at,
            time_display=format_time_12h(att.checked_in_at),
            batch=att.batch,
            source="manual",
            marked_by_name=staff_name,
            has_personal_trainer=mp.has_personal_trainer,
        ),
        False,
    )


def search_members(db: Session, gym_id: uuid.UUID, query: str, limit: int = 25) -> list[MemberSearchItemOut]:
    q = query.strip()
    stmt = (
        select(MemberProfile)
        .join(User, MemberProfile.user_id == User.id)
        .options(selectinload(MemberProfile.user))
        .where(MemberProfile.gym_id == gym_id)
    )
    if q:
        clean_num = q.lstrip("#").strip()
        conditions = [
            User.full_name.ilike(f"%{q}%"),
            User.phone_e164.ilike(f"%{q}%"),
        ]
        if clean_num.isdigit():
            conditions.append(MemberProfile.member_number == int(clean_num))
        stmt = stmt.where(or_(*conditions))

    stmt = stmt.order_by(MemberProfile.member_number).limit(limit)
    profiles = list(db.scalars(stmt))
    today = ist_today()
    return [_build_member_search_item(db, mp, today) for mp in profiles]


def create_walkin_member(
    db: Session,
    gym: Gym,
    body: WalkInMemberCreateIn,
    staff_user_id: uuid.UUID,
) -> MemberSearchItemOut:
    phone_e164 = normalize_indian_phone(body.phone)
    existing_user = db.scalar(select(User).where(User.gym_id == gym.id, User.phone_e164 == phone_e164))
    member_role = db.scalar(select(Role).where(Role.code == "member"))
    if member_role is None:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Member role missing.")

    now_utc = datetime.now(timezone.utc)
    if existing_user is not None:
        existing_profile = db.scalar(
            select(MemberProfile)
            .options(selectinload(MemberProfile.user))
            .where(MemberProfile.gym_id == gym.id, MemberProfile.user_id == existing_user.id)
        )
        if existing_profile is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Yeh number pehle se Member #{existing_profile.member_number} par registered hai.",
            )
        user = existing_user
        user.full_name = body.full_name.strip()
    else:
        user = User(gym_id=gym.id, phone_e164=phone_e164, full_name=body.full_name.strip(), is_active=True)
        db.add(user)
        db.flush()

    has_member_role = db.scalar(
        select(UserRole).where(UserRole.gym_id == gym.id, UserRole.user_id == user.id, UserRole.role_id == member_role.id)
    )
    if has_member_role is None:
        db.add(UserRole(gym_id=gym.id, user_id=user.id, role_id=member_role.id))

    max_num = db.scalar(select(func.max(MemberProfile.member_number)).where(MemberProfile.gym_id == gym.id)) or 100
    mp = MemberProfile(
        gym_id=gym.id,
        user_id=user.id,
        member_number=max_num + 1,
        goal=body.goal,
        has_personal_trainer=body.has_personal_trainer,
        whatsapp_opt_in=body.whatsapp_opt_in,
        consent_recorded_at=now_utc if body.whatsapp_opt_in else None,
        joined_at=now_utc,
    )
    db.add(mp)
    db.flush()
    db.add(
        AuditLog(
            gym_id=gym.id,
            actor_user_id=staff_user_id,
            action="walkin_member_created",
            entity_type="member_profile",
            entity_id=str(mp.id),
            metadata_json={"member_number": mp.member_number, "phone": phone_e164},
        )
    )
    db.commit()
    mp = db.scalar(
        select(MemberProfile)
        .options(selectinload(MemberProfile.user))
        .where(MemberProfile.id == mp.id)
    )
    assert mp is not None
    return _build_member_search_item(db, mp, ist_today())


def _serialize_payment(
    db: Session,
    gym: Gym,
    payment: Payment,
    mp: MemberProfile,
    ms: Membership,
    deduplicated: bool = False,
    whatsapp_url: str | None = None,
) -> PaymentRecordOut:
    net_paid = _membership_net_paid(db, ms.id)
    pending = compute_pending_paise(ms.price_paise, net_paid)
    rec_name = None
    if payment.recorded_by_user_id:
        u = db.scalar(select(User).where(User.id == payment.recorded_by_user_id))
        rec_name = u.full_name if u else None

    already_reversed = (
        db.scalar(select(Payment.id).where(Payment.reversed_payment_id == payment.id).limit(1)) is not None
    )

    return PaymentRecordOut(
        id=payment.id,
        membership_id=ms.id,
        member_id=mp.id,
        member_number=mp.member_number,
        member_name=mp.user.full_name,
        plan_name=ms.plan_name_snapshot,
        amount_paise=payment.amount_paise,
        amount_display=format_inr(payment.amount_paise),
        mode=payment.mode,
        upi_ref=payment.upi_ref,
        is_reversal=payment.is_reversal,
        reversed_payment_id=payment.reversed_payment_id,
        reversal_reason=payment.reversal_reason,
        already_reversed=already_reversed,
        recorded_by_name=rec_name,
        paid_at=payment.paid_at,
        paid_date_ist=payment.paid_date_ist,
        pending_paise=pending,
        pending_display=format_inr(pending),
        whatsapp_receipt_url=whatsapp_url,
        deduplicated=deduplicated,
    )


def get_recent_payments(db: Session, gym: Gym, limit: int = 20) -> list[PaymentRecordOut]:
    payments = list(
        db.scalars(
            select(Payment)
            .where(Payment.gym_id == gym.id)
            .order_by(desc(Payment.paid_at))
            .limit(limit)
        )
    )
    if not payments:
        return []
    member_ids = {p.member_id for p in payments}
    ms_ids = {p.membership_id for p in payments}
    profiles = {
        mp.id: mp
        for mp in db.scalars(
            select(MemberProfile).options(selectinload(MemberProfile.user)).where(MemberProfile.id.in_(member_ids))
        )
    }
    memberships = {ms.id: ms for ms in db.scalars(select(Membership).where(Membership.id.in_(ms_ids)))}
    return [
        _serialize_payment(db, gym, p, profiles[p.member_id], memberships[p.membership_id])
        for p in payments
        if p.member_id in profiles and p.membership_id in memberships
    ]


def record_fee_payment(
    db: Session,
    gym: Gym,
    body: FeePaymentCreateIn,
    staff_user_id: uuid.UUID,
) -> PaymentRecordOut:
    if body.mode == "upi_counter" and not body.upi_confirmed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Counter UPI payment ke liye receipt confirm karein.",
        )

    # Idempotency check against double-tap
    existing_pay = db.scalar(
        select(Payment).where(Payment.gym_id == gym.id, Payment.idempotency_key == body.idempotency_key)
    )
    if existing_pay is not None:
        mp = db.scalar(
            select(MemberProfile).options(selectinload(MemberProfile.user)).where(MemberProfile.id == existing_pay.member_id)
        )
        ms = db.scalar(select(Membership).where(Membership.id == existing_pay.membership_id))
        assert mp is not None and ms is not None
        return _serialize_payment(db, gym, existing_pay, mp, ms, deduplicated=True)

    mp = db.scalar(
        select(MemberProfile)
        .options(selectinload(MemberProfile.user))
        .where(MemberProfile.id == body.member_id, MemberProfile.gym_id == gym.id)
    )
    if mp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member nahi mila.")

    today = ist_today()
    now_utc = datetime.now(timezone.utc)

    if body.membership_id is not None:
        ms = db.scalar(
            select(Membership).where(
                Membership.id == body.membership_id,
                Membership.gym_id == gym.id,
                Membership.member_id == mp.id,
            )
        )
        if ms is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Membership nahi mili.")
        current_pending = compute_pending_paise(ms.price_paise, _membership_net_paid(db, ms.id))
        if current_pending <= 0:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Is plan par koi pending due nahi hai.")
        if body.amount_paise > current_pending:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Pending amount sirf {format_inr(current_pending)} hai.",
            )
    else:
        if body.plan_id is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Plan select karein.")
        plan = db.scalar(select(Plan).where(Plan.id == body.plan_id, Plan.gym_id == gym.id, Plan.is_active.is_(True)))
        if plan is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan nahi mila.")
        if body.amount_paise > plan.price_paise:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Amount plan price ({format_inr(plan.price_paise)}) se zyada nahi ho sakta.",
            )

        prior_ms = _latest_membership_for_member(db, gym.id, mp.id)
        start_d = compute_renewal_start_date(prior_ms.end_date if prior_ms else None, today)
        end_d = compute_validity_end_date(start_d, plan.duration_months)
        kind = "new" if prior_ms is None else "renewal"

        ms = Membership(
            gym_id=gym.id,
            member_id=mp.id,
            plan_id=plan.id,
            plan_name_snapshot=plan.name,
            price_paise=plan.price_paise,
            start_date=start_d,
            end_date=end_d,
            kind=kind,
            status="active",
            created_by_user_id=staff_user_id,
        )
        db.add(ms)
        db.flush()

    payment = Payment(
        gym_id=gym.id,
        membership_id=ms.id,
        member_id=mp.id,
        amount_paise=body.amount_paise,
        mode=body.mode,
        upi_ref=body.upi_ref.strip() if body.upi_ref else None,
        idempotency_key=body.idempotency_key,
        is_reversal=False,
        recorded_by_user_id=staff_user_id,
        paid_at=now_utc,
        paid_date_ist=today,
    )
    db.add(payment)
    db.flush()

    net_paid = _membership_net_paid(db, ms.id)
    pending_after = compute_pending_paise(ms.price_paise, net_paid)

    receipt_text = (
        f"Namaste {mp.user.full_name}! {gym.name} mein {format_inr(body.amount_paise)} "
        f"({ms.plan_name_snapshot}, valid {ms.start_date.strftime('%d %b')} - {ms.end_date.strftime('%d %b %Y')}) "
        f"jama ho gaye."
    )
    if pending_after > 0:
        receipt_text += f" Baaki due: {format_inr(pending_after)}."

    whatsapp_url = None
    if mp.whatsapp_opt_in:
        msg_res = _whatsapp.prepare_message(mp.user.phone_e164, receipt_text)
        whatsapp_url = msg_res.click_to_chat_url
        db.add(
            MessageLog(
                gym_id=gym.id,
                member_id=mp.id,
                category="fee_receipt",
                channel=msg_res.channel,
                message_preview=receipt_text,
                sent_by_user_id=staff_user_id,
                sent_at=now_utc,
                sent_date_ist=today,
            )
        )

    db.add(
        AuditLog(
            gym_id=gym.id,
            actor_user_id=staff_user_id,
            action="payment_recorded",
            entity_type="payment",
            entity_id=str(payment.id),
            metadata_json={
                "member_number": mp.member_number,
                "amount_paise": body.amount_paise,
                "mode": body.mode,
                "membership_id": str(ms.id),
            },
        )
    )
    db.commit()
    return _serialize_payment(db, gym, payment, mp, ms, deduplicated=False, whatsapp_url=whatsapp_url)


def reverse_payment(
    db: Session,
    gym: Gym,
    payment_id: uuid.UUID,
    reason: str,
    staff_user_id: uuid.UUID,
) -> PaymentRecordOut:
    orig = db.scalar(select(Payment).where(Payment.id == payment_id, Payment.gym_id == gym.id))
    if orig is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment record nahi mila.")
    if orig.is_reversal:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Reversal entry ko dobara reverse nahi kar sakte.")
    existing_rev = db.scalar(select(Payment).where(Payment.reversed_payment_id == orig.id))
    if existing_rev is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Yeh payment pehle hi reverse ho chuki hai.")

    today = ist_today()
    now_utc = datetime.now(timezone.utc)
    rev = Payment(
        gym_id=gym.id,
        membership_id=orig.membership_id,
        member_id=orig.member_id,
        amount_paise=-orig.amount_paise,
        mode=orig.mode,
        upi_ref=orig.upi_ref,
        is_reversal=True,
        reversed_payment_id=orig.id,
        reversal_reason=reason.strip(),
        recorded_by_user_id=staff_user_id,
        paid_at=now_utc,
        paid_date_ist=today,
    )
    db.add(rev)
    db.flush()

    ms = db.scalar(select(Membership).where(Membership.id == orig.membership_id))
    mp = db.scalar(
        select(MemberProfile).options(selectinload(MemberProfile.user)).where(MemberProfile.id == orig.member_id)
    )
    assert ms is not None and mp is not None

    # If the membership now has 0 net paid and was created by this single payment, mark cancelled
    if _membership_net_paid(db, ms.id) <= 0 and ms.status == "active":
        ms.status = "cancelled"

    db.add(
        AuditLog(
            gym_id=gym.id,
            actor_user_id=staff_user_id,
            action="payment_reversed",
            entity_type="payment",
            entity_id=str(rev.id),
            metadata_json={
                "original_payment_id": str(orig.id),
                "amount_paise": rev.amount_paise,
                "reason": rev.reversal_reason,
            },
        )
    )
    db.commit()
    return _serialize_payment(db, gym, rev, mp, ms)


def get_renewal_list(db: Session, gym_id: uuid.UUID, tab: str = "upcoming") -> RenewalListOut:
    today = ist_today()
    cutoff = today + timedelta(days=6)

    memberships = list(
        db.scalars(
            select(Membership)
            .where(Membership.gym_id == gym_id, Membership.status.in_(["active", "expired"]))
            .order_by(Membership.end_date.asc())
        )
    )
    by_member: dict[uuid.UUID, list[Membership]] = {}
    for ms in memberships:
        by_member.setdefault(ms.member_id, []).append(ms)

    # Members reminded today
    reminded_today_ids = {
        mid
        for mid in db.scalars(
            select(MessageLog.member_id).where(
                MessageLog.gym_id == gym_id,
                MessageLog.category == "renewal_reminder",
                MessageLog.sent_date_ist == today,
            )
        )
    }

    upcoming_rows: list[tuple[int, MemberProfile, Membership]] = []
    lapsed_rows: list[tuple[int, MemberProfile, Membership]] = []

    all_member_ids = list(by_member.keys())
    profiles: dict[uuid.UUID, MemberProfile] = {}
    if all_member_ids:
        for mp in db.scalars(
            select(MemberProfile)
            .options(selectinload(MemberProfile.user))
            .where(MemberProfile.id.in_(all_member_ids))
        ):
            profiles[mp.id] = mp

    for member_id, ms_list in by_member.items():
        mp = profiles.get(member_id)
        if mp is None:
            continue
        # Latest membership by end_date determines whether they already renewed past cutoff
        latest = max(ms_list, key=lambda m: (m.end_date, m.created_at))
        days_left = (latest.end_date - today).days

        # Also check if an active membership ends in 0..6 days AND no subsequent active membership exists after it
        if 0 <= days_left <= 6 and latest.status == "active":
            upcoming_rows.append((days_left, mp, latest))
        elif days_left < 0:
            lapsed_rows.append((days_left, mp, latest))

    upcoming_rows.sort(key=lambda x: (x[0], x[1].member_number))
    lapsed_rows.sort(key=lambda x: (-x[0], x[1].member_number))  # most recently lapsed first

    selected = upcoming_rows if tab == "upcoming" else lapsed_rows
    items: list[RenewalItemOut] = []
    for days_left, mp, ms in selected:
        if days_left == 0:
            pill_label, pill_tone = "Aaj khatam", "danger"
        elif days_left == 1:
            pill_label, pill_tone = "Kal", "warning"
        elif days_left == 2:
            pill_label, pill_tone = "2 din", "warning"
        elif days_left >= 3:
            pill_label, pill_tone = f"{days_left} din", "warning_amber"
        else:
            ago = abs(days_left)
            pill_label, pill_tone = f"{ago} din pehle khatam", "danger"

        items.append(
            RenewalItemOut(
                member_id=mp.id,
                member_number=mp.member_number,
                full_name=mp.user.full_name,
                phone_e164=mp.user.phone_e164,
                phone_masked=mask_indian_phone(mp.user.phone_e164),
                membership_id=ms.id,
                plan_name=ms.plan_name_snapshot,
                end_date=ms.end_date,
                days_left=days_left,
                pill_label=pill_label,
                pill_tone=pill_tone,
                reminded_today=mp.id in reminded_today_ids,
                whatsapp_opt_in=mp.whatsapp_opt_in,
            )
        )

    return RenewalListOut(
        tab=tab,
        upcoming_count=len(upcoming_rows),
        lapsed_count=len(lapsed_rows),
        items=items,
    )


def send_renewal_reminder(
    db: Session,
    gym: Gym,
    member_id: uuid.UUID,
    staff_user_id: uuid.UUID,
) -> ReminderSendOut:
    mp = db.scalar(
        select(MemberProfile)
        .options(selectinload(MemberProfile.user))
        .where(MemberProfile.id == member_id, MemberProfile.gym_id == gym.id)
    )
    if mp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member nahi mila.")

    today = ist_today()
    already = db.scalar(
        select(MessageLog).where(
            MessageLog.gym_id == gym.id,
            MessageLog.member_id == mp.id,
            MessageLog.category == "renewal_reminder",
            MessageLog.sent_date_ist == today,
        )
    )
    if already is not None:
        return ReminderSendOut(
            member_id=mp.id,
            member_name=mp.user.full_name,
            sent=False,
            already_reminded_today=True,
            message_preview=already.message_preview,
            whatsapp_url=None,
        )

    latest = _latest_membership_for_member(db, gym.id, mp.id)
    if latest is not None and latest.end_date >= today:
        days_left = (latest.end_date - today).days
        when_str = "aaj" if days_left == 0 else ("kal" if days_left == 1 else f"{days_left} din mein")
        msg = (
            f"Namaste {mp.user.full_name}! {gym.name} par aapka {latest.plan_name_snapshot} plan "
            f"{when_str} ({latest.end_date.strftime('%d %b')}) khatam ho raha hai. Time par renew karein!"
        )
    else:
        msg = (
            f"Namaste {mp.user.full_name}! {gym.name} par aapka plan khatam ho chuka hai. "
            f"Aaj hi renew karke workout jaari rakhein!"
        )

    msg_res = _whatsapp.prepare_message(mp.user.phone_e164, msg) if mp.whatsapp_opt_in else None
    db.add(
        MessageLog(
            gym_id=gym.id,
            member_id=mp.id,
            category="renewal_reminder",
            channel=msg_res.channel if msg_res else "whatsapp_click",
            message_preview=msg,
            sent_by_user_id=staff_user_id,
            sent_at=datetime.now(timezone.utc),
            sent_date_ist=today,
        )
    )
    db.commit()
    return ReminderSendOut(
        member_id=mp.id,
        member_name=mp.user.full_name,
        sent=True,
        already_reminded_today=False,
        message_preview=msg,
        whatsapp_url=msg_res.click_to_chat_url if msg_res else None,
    )


def get_owner_members_list(db: Session, gym_id: uuid.UUID, q: str = "") -> list[OwnerMemberRowOut]:
    items = search_members(db, gym_id, q, limit=250)
    member_ids = [i.member_id for i in items]
    trainer_names: dict[uuid.UUID, str] = {}
    if member_ids:
        assignments = list(
            db.scalars(
                select(TrainerAssignment).where(
                    TrainerAssignment.gym_id == gym_id,
                    TrainerAssignment.member_id.in_(member_ids),
                    TrainerAssignment.active.is_(True),
                )
            )
        )
        t_ids = {a.trainer_user_id for a in assignments}
        t_users = {u.id: u.full_name for u in db.scalars(select(User).where(User.id.in_(t_ids)))} if t_ids else {}
        for a in assignments:
            if a.trainer_user_id in t_users:
                trainer_names[a.member_id] = t_users[a.trainer_user_id]

    tone_map = {
        "active": "success",
        "expiring_soon": "warning",
        "expired": "danger",
        "none": "neutral",
    }
    return [
        OwnerMemberRowOut(
            member_id=i.member_id,
            member_number=i.member_number,
            full_name=i.full_name,
            phone_e164=i.phone_e164,
            goal=i.goal,
            status_label=i.status_label,
            status_tone=tone_map.get(i.status_code, "neutral"),
            plan_name=i.current_plan_name,
            end_date=i.current_end_date,
            pending_paise=i.pending_paise,
            pending_display=i.pending_display,
            trainer_name=trainer_names.get(i.member_id),
        )
        for i in items
    ]


def get_owner_fees_ledger(db: Session, gym: Gym) -> OwnerFeesLedgerOut:
    today = ist_today()
    payments = list(
        db.scalars(
            select(Payment)
            .where(Payment.gym_id == gym.id)
            .order_by(desc(Payment.paid_at))
            .limit(100)
        )
    )
    member_ids = {p.member_id for p in payments}
    ms_ids = {p.membership_id for p in payments}
    profiles = (
        {
            mp.id: mp
            for mp in db.scalars(
                select(MemberProfile).options(selectinload(MemberProfile.user)).where(MemberProfile.id.in_(member_ids))
            )
        }
        if member_ids
        else {}
    )
    memberships = (
        {ms.id: ms for ms in db.scalars(select(Membership).where(Membership.id.in_(ms_ids)))}
        if ms_ids
        else {}
    )

    serialized_payments = [
        _serialize_payment(db, gym, p, profiles[p.member_id], memberships[p.membership_id])
        for p in payments
        if p.member_id in profiles and p.membership_id in memberships
    ]

    total_collected_today = int(
        db.scalar(
            select(func.coalesce(func.sum(Payment.amount_paise), 0)).where(
                Payment.gym_id == gym.id,
                Payment.paid_date_ist == today,
            )
        )
        or 0
    )

    all_active_ms = list(
        db.scalars(
            select(Membership).where(
                Membership.gym_id == gym.id,
                Membership.status.in_(["active", "expired"]),
            )
        )
    )
    total_pending = 0
    pending_member_ids: list[uuid.UUID] = []
    for ms in all_active_ms:
        net = _membership_net_paid(db, ms.id)
        pend = compute_pending_paise(ms.price_paise, net)
        if pend > 0:
            total_pending += pend
            if ms.member_id not in pending_member_ids:
                pending_member_ids.append(ms.member_id)

    pending_members: list[MemberSearchItemOut] = []
    if pending_member_ids:
        for mp in db.scalars(
            select(MemberProfile)
            .options(selectinload(MemberProfile.user))
            .where(MemberProfile.id.in_(pending_member_ids))
            .order_by(MemberProfile.member_number)
        ):
            pending_members.append(_build_member_search_item(db, mp, today))

    return OwnerFeesLedgerOut(
        total_collected_paise=total_collected_today,
        total_collected_display=format_inr(total_collected_today),
        total_pending_paise=total_pending,
        total_pending_display=format_inr(total_pending),
        payments=serialized_payments,
        pending_members=pending_members,
    )


def _parse_csv_date(raw: str) -> date | None:
    s = (raw or "").strip()
    if not s:
        return None
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Invalid date format '{s}' (use YYYY-MM-DD or DD-MM-YYYY)")


def preview_csv_import(db: Session, gym_id: uuid.UUID, csv_text: str) -> CsvPreviewOut:
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    plans = {p.name.lower(): p for p in db.scalars(select(Plan).where(Plan.gym_id == gym_id, Plan.is_active.is_(True)))}
    existing_phones = {u.phone_e164 for u in db.scalars(select(User).where(User.gym_id == gym_id))}
    existing_numbers = {mp.member_number for mp in db.scalars(select(MemberProfile).where(MemberProfile.gym_id == gym_id))}

    seen_phones: set[str] = set()
    rows_out: list[CsvPreviewRowOut] = []
    for idx, raw_row in enumerate(reader, start=2):
        # Normalize keys case-insensitively
        row = {(k or "").strip().lower(): (v or "").strip() for k, v in raw_row.items()}
        errors: list[str] = []
        warnings: list[str] = []

        full_name = row.get("name") or row.get("full_name") or ""
        phone_raw = row.get("phone") or row.get("mobile") or ""
        if len(full_name) < 2:
            errors.append("Naam zaroori hai")

        phone_e164: str | None = None
        try:
            phone_e164 = normalize_indian_phone(phone_raw)
            if phone_e164 in existing_phones:
                errors.append("Phone pehle se database mein hai")
            elif phone_e164 in seen_phones:
                errors.append("CSV mein duplicate phone")
            seen_phones.add(phone_e164)
        except HTTPException:
            errors.append("Invalid +91 mobile number")

        member_num: int | None = None
        raw_num = row.get("member_number") or row.get("member_no") or ""
        if raw_num:
            if raw_num.lstrip("#").isdigit():
                member_num = int(raw_num.lstrip("#"))
                if member_num in existing_numbers:
                    errors.append(f"Member #{member_num} pehle se maujood hai")
            else:
                errors.append("Invalid member_number")

        plan_name = row.get("plan") or row.get("plan_name") or ""
        matched_plan = plans.get(plan_name.lower()) if plan_name else None
        if plan_name and matched_plan is None:
            warnings.append(f"Plan '{plan_name}' exact match nahi hua; custom snapshot save hoga")

        start_d: date | None = None
        end_d: date | None = None
        try:
            start_d = _parse_csv_date(row.get("start_date", ""))
            end_d = _parse_csv_date(row.get("end_date", ""))
        except ValueError as exc:
            errors.append(str(exc))

        if start_d and not end_d and matched_plan:
            end_d = compute_validity_end_date(start_d, matched_plan.duration_months)
        if start_d and end_d and end_d < start_d:
            errors.append("end_date, start_date se pehle nahi ho sakti")

        paid_paise = 0
        pending_paise = 0
        raw_paid = row.get("paid_rupees") or row.get("paid") or "0"
        raw_pend = row.get("pending_rupees") or row.get("pending") or "0"
        try:
            paid_paise = paise_from_rupees(float(raw_paid or 0))
            pending_paise = paise_from_rupees(float(raw_pend or 0))
            if paid_paise < 0 or pending_paise < 0:
                errors.append("Amount negative nahi ho sakta")
        except ValueError:
            errors.append("Invalid rupees amount")

        rows_out.append(
            CsvPreviewRowOut(
                row_number=idx,
                full_name=full_name,
                phone_raw=phone_raw,
                phone_e164=phone_e164,
                member_number=member_num,
                plan_name=matched_plan.name if matched_plan else (plan_name or None),
                start_date=start_d,
                end_date=end_d,
                paid_paise=paid_paise,
                pending_paise=pending_paise,
                valid=len(errors) == 0,
                errors=errors,
                warnings=warnings,
            )
        )

    valid_count = sum(1 for r in rows_out if r.valid)
    return CsvPreviewOut(
        total_rows=len(rows_out),
        valid_rows=valid_count,
        invalid_rows=len(rows_out) - valid_count,
        rows=rows_out,
    )


def commit_csv_import(
    db: Session,
    gym: Gym,
    csv_text: str,
    staff_user_id: uuid.UUID,
) -> CsvCommitOut:
    preview = preview_csv_import(db, gym.id, csv_text)
    member_role = db.scalar(select(Role).where(Role.code == "member"))
    assert member_role is not None
    plans = list(db.scalars(select(Plan).where(Plan.gym_id == gym.id)))
    plans_by_name = {p.name.lower(): p for p in plans}
    fallback_plan = plans[0] if plans else None

    next_num = (db.scalar(select(func.max(MemberProfile.member_number)).where(MemberProfile.gym_id == gym.id)) or 100) + 1
    today = ist_today()
    now_utc = datetime.now(timezone.utc)
    imported_members = 0
    imported_memberships = 0

    for row in preview.rows:
        if not row.valid or not row.phone_e164:
            continue
        user = User(gym_id=gym.id, phone_e164=row.phone_e164, full_name=row.full_name, is_active=True)
        db.add(user)
        db.flush()
        db.add(UserRole(gym_id=gym.id, user_id=user.id, role_id=member_role.id))

        assigned_num = row.member_number if row.member_number is not None else next_num
        if row.member_number is None:
            next_num += 1
        else:
            next_num = max(next_num, assigned_num + 1)

        mp = MemberProfile(
            gym_id=gym.id,
            user_id=user.id,
            member_number=assigned_num,
            whatsapp_opt_in=True,
            consent_recorded_at=now_utc,
            joined_at=now_utc,
        )
        db.add(mp)
        db.flush()
        imported_members += 1

        if row.start_date and row.end_date and fallback_plan is not None:
            plan = plans_by_name.get((row.plan_name or "").lower(), fallback_plan)
            total_price = row.paid_paise + row.pending_paise
            if total_price <= 0:
                total_price = plan.price_paise
            ms = Membership(
                gym_id=gym.id,
                member_id=mp.id,
                plan_id=plan.id,
                plan_name_snapshot=row.plan_name or plan.name,
                price_paise=total_price,
                start_date=row.start_date,
                end_date=row.end_date,
                kind="new",
                status="active" if row.end_date >= today else "expired",
                created_by_user_id=staff_user_id,
            )
            db.add(ms)
            db.flush()
            imported_memberships += 1

            if row.paid_paise > 0:
                db.add(
                    Payment(
                        gym_id=gym.id,
                        membership_id=ms.id,
                        member_id=mp.id,
                        amount_paise=row.paid_paise,
                        mode="cash",
                        recorded_by_user_id=staff_user_id,
                        paid_at=now_utc,
                        paid_date_ist=row.start_date,
                    )
                )

    db.add(
        AuditLog(
            gym_id=gym.id,
            actor_user_id=staff_user_id,
            action="csv_import",
            entity_type="gym",
            entity_id=str(gym.id),
            metadata_json={"imported_members": imported_members, "imported_memberships": imported_memberships},
        )
    )
    db.commit()
    return CsvCommitOut(
        imported_members=imported_members,
        imported_memberships=imported_memberships,
        skipped_rows=preview.invalid_rows,
    )
