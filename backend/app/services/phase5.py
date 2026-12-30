import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.dates import is_gayab, ist_today
from app.core.money import compute_pending_paise, format_inr
from app.integrations.messaging import WhatsAppClickToChatProvider
from app.models import (
    Attendance,
    Gym,
    MemberProfile,
    Membership,
    MessageLog,
    Payment,
)
from app.schemas.phase5 import (
    GayabListOut,
    GayabMemberOut,
    GayabSendItemOut,
    GayabSendOut,
    OwnerDailyReportOut,
    WeekBarOut,
)
from app.services.phase2 import mask_indian_phone

DEFAULT_GAYAB_MESSAGE = "Sab theek? Aapka plan abhi baaki hai, kal milte hain gym mein!"
_whatsapp = WhatsAppClickToChatProvider()


def get_owner_daily_report(db: Session, gym: Gym) -> OwnerDailyReportOut:
    today = ist_today()

    # 1. Today's Cash & UPI net collections (reversals carry negative amount_paise)
    cash_paise = int(
        db.scalar(
            select(func.coalesce(func.sum(Payment.amount_paise), 0)).where(
                Payment.gym_id == gym.id,
                Payment.paid_date_ist == today,
                Payment.mode == "cash",
            )
        )
        or 0
    )
    upi_paise = int(
        db.scalar(
            select(func.coalesce(func.sum(Payment.amount_paise), 0)).where(
                Payment.gym_id == gym.id,
                Payment.paid_date_ist == today,
                Payment.mode.in_(["upi_counter", "upi_online"]),
            )
        )
        or 0
    )
    total_fees_paise = cash_paise + upi_paise

    # 2. Total pending dues across active & expired memberships (matches Owner Fees ledger)
    memberships = list(
        db.scalars(
            select(Membership).where(
                Membership.gym_id == gym.id,
                Membership.status.in_(["active", "expired"]),
            )
        )
    )
    pending_paise = 0
    paid_by_ms: dict[uuid.UUID, int] = {}
    if memberships:
        rows = db.execute(
            select(Payment.membership_id, func.coalesce(func.sum(Payment.amount_paise), 0))
            .where(Payment.gym_id == gym.id)
            .group_by(Payment.membership_id)
        ).all()
        paid_by_ms = {ms_id: int(total or 0) for ms_id, total in rows}
        for ms in memberships:
            pending_paise += compute_pending_paise(ms.price_paise, paid_by_ms.get(ms.id, 0))

    # 3. Naye member vs Renewals: memberships whose FIRST non-reversal payment date is today
    first_pay_rows = db.execute(
        select(Payment.membership_id, func.min(Payment.paid_date_ist))
        .where(Payment.gym_id == gym.id, Payment.is_reversal.is_(False))
        .group_by(Payment.membership_id)
    ).all()
    today_first_ms_ids = {ms_id for ms_id, min_date in first_pay_rows if min_date == today}
    naye_member = sum(1 for ms in memberships if ms.id in today_first_ms_ids and ms.kind == "new")
    renewals = sum(1 for ms in memberships if ms.id in today_first_ms_ids and ms.kind == "renewal")

    # 4. Today's attendance count & M-S weekly chart
    monday = today - timedelta(days=today.weekday())
    sunday = monday + timedelta(days=6)
    att_counts_rows = db.execute(
        select(Attendance.attendance_date, func.count(Attendance.id))
        .where(
            Attendance.gym_id == gym.id,
            Attendance.attendance_date >= monday,
            Attendance.attendance_date <= sunday,
        )
        .group_by(Attendance.attendance_date)
    ).all()
    counts_by_date = {d: int(c) for d, c in att_counts_rows}
    aaj_aaye = counts_by_date.get(today, 0)

    labels = ["M", "T", "W", "T", "F", "S", "S"]
    week_bars: list[WeekBarOut] = []
    for i in range(7):
        d = monday + timedelta(days=i)
        week_bars.append(
            WeekBarOut(
                label=labels[i],
                date_ist=d,
                count=counts_by_date.get(d, 0),
                is_today=(d == today),
                is_weekly_off=(gym.weekly_off_weekday == i),
            )
        )

    # Calculated trend caption (never hard-coded)
    prior_days = [
        b.count
        for b in week_bars
        if b.date_ist < today and not b.is_weekly_off and b.count > 0
    ]
    if prior_days:
        avg_prior = sum(prior_days) / len(prior_days)
        diff = round(aaj_aaye - avg_prior)
        if diff > 0:
            pct = round((diff / avg_prior) * 100)
            trend_caption = f"Is hafte avg se +{diff} zyada (+{pct}%)"
        elif diff < 0:
            pct = round((abs(diff) / avg_prior) * 100)
            trend_caption = f"Is hafte avg se {diff} kam (-{pct}%)"
        else:
            trend_caption = f"Is hafte avg ({round(avg_prior)}) ke barabar"
    else:
        trend_caption = f"Is hafte ka pehla open din: {aaj_aaye} attendance"

    return OwnerDailyReportOut(
        date_ist=today,
        date_display=today.strftime("%d %b %Y"),
        total_fees_paise=total_fees_paise,
        total_fees_display=format_inr(total_fees_paise),
        cash_paise=cash_paise,
        cash_display=format_inr(cash_paise),
        upi_paise=upi_paise,
        upi_display=format_inr(upi_paise),
        pending_paise=pending_paise,
        pending_display=format_inr(pending_paise),
        aaj_aaye=aaj_aaye,
        naye_member=naye_member,
        renewals=renewals,
        week_bars=week_bars,
        trend_caption=trend_caption,
    )


def get_gayab_members(db: Session, gym_id: uuid.UUID) -> GayabListOut:
    today = ist_today()

    # Active plans covering today
    active_memberships = list(
        db.scalars(
            select(Membership).where(
                Membership.gym_id == gym_id,
                Membership.status == "active",
                Membership.start_date <= today,
                Membership.end_date >= today,
            )
        )
    )
    if not active_memberships:
        return GayabListOut(count=0, default_message=DEFAULT_GAYAB_MESSAGE, items=[])

    # Keep the latest active membership per member
    ms_by_member: dict[uuid.UUID, Membership] = {}
    for ms in active_memberships:
        prev = ms_by_member.get(ms.member_id)
        if prev is None or ms.end_date > prev.end_date:
            ms_by_member[ms.member_id] = ms

    member_ids = list(ms_by_member.keys())
    last_att_rows = db.execute(
        select(Attendance.member_id, func.max(Attendance.attendance_date))
        .where(Attendance.gym_id == gym_id, Attendance.member_id.in_(member_ids))
        .group_by(Attendance.member_id)
    ).all()
    last_att_by_member = {mid: max_d for mid, max_d in last_att_rows}

    contacted_today = {
        mid
        for mid in db.scalars(
            select(MessageLog.member_id).where(
                MessageLog.gym_id == gym_id,
                MessageLog.category == "gayab_checkin",
                MessageLog.sent_date_ist == today,
            )
        )
    }

    profiles = {
        mp.id: mp
        for mp in db.scalars(
            select(MemberProfile)
            .options(selectinload(MemberProfile.user))
            .where(MemberProfile.id.in_(member_ids))
        )
    }

    items: list[GayabMemberOut] = []
    for mid, ms in ms_by_member.items():
        mp = profiles.get(mid)
        if mp is None:
            continue
        last_att = last_att_by_member.get(mid)
        if not is_gayab(ms.start_date, ms.end_date, last_att, today, threshold_days=7):
            continue
        anchor = last_att if last_att is not None else ms.start_date
        days_absent = (today - anchor).days
        last_label = (
            f"Last visit: {days_absent} din pehle"
            if last_att is not None
            else f"Never attended · join: {days_absent} din pehle"
        )
        items.append(
            GayabMemberOut(
                member_id=mp.id,
                member_number=mp.member_number,
                full_name=mp.user.full_name,
                phone_e164=mp.user.phone_e164,
                phone_masked=mask_indian_phone(mp.user.phone_e164),
                plan_name=ms.plan_name_snapshot,
                end_date=ms.end_date,
                last_visit_date=last_att,
                days_absent=days_absent,
                last_visit_label=last_label,
                pill_label=f"{days_absent} din",
                contacted_today=mp.id in contacted_today,
                whatsapp_opt_in=mp.whatsapp_opt_in,
            )
        )

    # Longest absence first
    items.sort(key=lambda x: (-x.days_absent, x.member_number))
    return GayabListOut(count=len(items), default_message=DEFAULT_GAYAB_MESSAGE, items=items)


def send_gayab_outreach(
    db: Session,
    gym: Gym,
    staff_user_id: uuid.UUID,
    message: str,
    member_ids: list[uuid.UUID] | None = None,
) -> GayabSendOut:
    gayab = get_gayab_members(db, gym.id)
    target_set = set(member_ids) if member_ids else None
    today = ist_today()
    now_utc = datetime.now(timezone.utc)
    clean_msg = message.strip()

    out_items: list[GayabSendItemOut] = []
    logged_count = 0
    for item in gayab.items:
        if target_set is not None and item.member_id not in target_set:
            continue
        if item.contacted_today:
            out_items.append(
                GayabSendItemOut(
                    member_id=item.member_id,
                    member_name=item.full_name,
                    phone_masked=item.phone_masked,
                    whatsapp_url=None,
                    already_contacted_today=True,
                )
            )
            continue

        msg_res = _whatsapp.prepare_message(item.phone_e164, clean_msg) if item.whatsapp_opt_in else None
        db.add(
            MessageLog(
                gym_id=gym.id,
                member_id=item.member_id,
                category="gayab_checkin",
                channel=msg_res.channel if msg_res else "whatsapp_click",
                message_preview=clean_msg,
                sent_by_user_id=staff_user_id,
                sent_at=now_utc,
                sent_date_ist=today,
            )
        )
        logged_count += 1
        out_items.append(
            GayabSendItemOut(
                member_id=item.member_id,
                member_name=item.full_name,
                phone_masked=item.phone_masked,
                whatsapp_url=msg_res.click_to_chat_url if msg_res else None,
                already_contacted_today=False,
            )
        )

    db.commit()
    return GayabSendOut(logged_count=logged_count, items=out_items)
