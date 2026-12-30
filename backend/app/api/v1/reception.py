import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import AuthContext, require_roles
from app.db.session import get_db
from app.models import Gym
from app.schemas.phase2 import (
    FeePaymentCreateIn,
    ManualAttendanceIn,
    MemberSearchItemOut,
    PaymentRecordOut,
    PaymentReverseIn,
    ReminderSendOut,
    RenewalListOut,
    TodayAttendanceOut,
    TodayAttendanceRowOut,
    WalkInMemberCreateIn,
)
from app.services.phase2 import (
    create_walkin_member,
    get_recent_payments,
    get_renewal_list,
    get_today_attendance,
    mark_manual_attendance,
    record_fee_payment,
    reverse_payment,
    search_members,
    send_renewal_reminder,
)

router = APIRouter(prefix="/api/v1/reception", tags=["reception"])


def _get_gym(db: Session, gym_id: uuid.UUID) -> Gym:
    gym = db.scalar(select(Gym).where(Gym.id == gym_id))
    assert gym is not None
    return gym


@router.get("/attendance/today", response_model=TodayAttendanceOut)
def reception_attendance_today(
    batch: str | None = Query(default=None, pattern=r"^(morning|evening)$"),
    trainer_only: bool = Query(default=False),
    ctx: AuthContext = Depends(require_roles("reception", "owner")),
    db: Session = Depends(get_db),
) -> TodayAttendanceOut:
    gym = _get_gym(db, ctx.gym_id)
    return get_today_attendance(db, gym, batch_filter=batch, trainer_only=trainer_only)


@router.post("/attendance/manual", response_model=dict)
def reception_manual_attendance(
    body: ManualAttendanceIn,
    ctx: AuthContext = Depends(require_roles("reception", "owner")),
    db: Session = Depends(get_db),
) -> dict:
    gym = _get_gym(db, ctx.gym_id)
    row, already_marked = mark_manual_attendance(
        db, gym, body.member_id, ctx.user.id, batch_override=body.batch_override
    )
    return {"already_marked": already_marked, "record": row.model_dump(mode="json")}


@router.get("/members/search", response_model=list[MemberSearchItemOut])
def reception_member_search(
    q: str = Query(default=""),
    ctx: AuthContext = Depends(require_roles("reception", "owner")),
    db: Session = Depends(get_db),
) -> list[MemberSearchItemOut]:
    return search_members(db, ctx.gym_id, q)


@router.post("/members", response_model=MemberSearchItemOut, status_code=status.HTTP_201_CREATED)
def reception_create_walkin(
    body: WalkInMemberCreateIn,
    ctx: AuthContext = Depends(require_roles("reception", "owner")),
    db: Session = Depends(get_db),
) -> MemberSearchItemOut:
    gym = _get_gym(db, ctx.gym_id)
    return create_walkin_member(db, gym, body, ctx.user.id)


@router.get("/payments/recent", response_model=list[PaymentRecordOut])
def reception_recent_payments(
    ctx: AuthContext = Depends(require_roles("reception", "owner")),
    db: Session = Depends(get_db),
) -> list[PaymentRecordOut]:
    gym = _get_gym(db, ctx.gym_id)
    return get_recent_payments(db, gym)


@router.post("/payments", response_model=PaymentRecordOut, status_code=status.HTTP_201_CREATED)
def reception_record_payment(
    body: FeePaymentCreateIn,
    ctx: AuthContext = Depends(require_roles("reception", "owner")),
    db: Session = Depends(get_db),
) -> PaymentRecordOut:
    gym = _get_gym(db, ctx.gym_id)
    return record_fee_payment(db, gym, body, ctx.user.id)


@router.post("/payments/{payment_id}/reverse", response_model=PaymentRecordOut)
def reception_reverse_payment(
    payment_id: uuid.UUID,
    body: PaymentReverseIn,
    ctx: AuthContext = Depends(require_roles("reception", "owner")),
    db: Session = Depends(get_db),
) -> PaymentRecordOut:
    gym = _get_gym(db, ctx.gym_id)
    return reverse_payment(db, gym, payment_id, body.reason, ctx.user.id)


@router.get("/renewals", response_model=RenewalListOut)
def reception_renewals(
    tab: str = Query(default="upcoming", pattern=r"^(upcoming|lapsed)$"),
    ctx: AuthContext = Depends(require_roles("reception", "owner")),
    db: Session = Depends(get_db),
) -> RenewalListOut:
    return get_renewal_list(db, ctx.gym_id, tab=tab)


@router.post("/renewals/{member_id}/remind", response_model=ReminderSendOut)
def reception_send_reminder(
    member_id: uuid.UUID,
    ctx: AuthContext = Depends(require_roles("reception", "owner")),
    db: Session = Depends(get_db),
) -> ReminderSendOut:
    gym = _get_gym(db, ctx.gym_id)
    return send_renewal_reminder(db, gym, member_id, ctx.user.id)
