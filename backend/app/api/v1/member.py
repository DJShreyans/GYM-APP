import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import AuthContext, require_roles
from app.db.session import get_db
from app.integrations.payments import get_payment_gateway
from app.models import Gym
from app.schemas.phase3 import (
    JoiningOrderIn,
    JoiningOrderOut,
    JoiningOrderStatusOut,
    MemberHomeOut,
    MemberProfileOut,
    QrScanIn,
    QrScanOut,
    StreakOut,
    WorkoutTodayOut,
)
from app.services.phase3 import (
    create_joining_order,
    get_member_home,
    get_member_profile,
    get_member_streak,
    get_joining_order_status,
    get_member_workout_today,
    scan_gate_qr,
    toggle_workout_item,
    _ensure_member_profile,
)

router = APIRouter(prefix="/api/v1/member", tags=["member"])


def _get_gym(db: Session, gym_id: uuid.UUID) -> Gym:
    gym = db.scalar(select(Gym).where(Gym.id == gym_id))
    assert gym is not None
    return gym


@router.get("/home", response_model=MemberHomeOut)
def member_home(
    ctx: AuthContext = Depends(require_roles("member")),
    db: Session = Depends(get_db),
) -> MemberHomeOut:
    gym = _get_gym(db, ctx.gym_id)
    return get_member_home(db, gym, ctx.user)


@router.post("/joining/orders", response_model=JoiningOrderOut)
def member_create_joining_order(
    body: JoiningOrderIn,
    ctx: AuthContext = Depends(require_roles("member")),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> JoiningOrderOut:
    gym = _get_gym(db, ctx.gym_id)
    gateway = get_payment_gateway(settings.payment_provider, settings.payment_webhook_secret)
    return create_joining_order(db, gym, ctx.user, body.plan_id, body.full_name, gateway)


@router.get("/joining/orders/{order_id}", response_model=JoiningOrderStatusOut)
def member_get_joining_order_status(
    order_id: str,
    ctx: AuthContext = Depends(require_roles("member")),
    db: Session = Depends(get_db),
) -> JoiningOrderStatusOut:
    return get_joining_order_status(db, ctx.gym_id, ctx.user, order_id)


@router.post("/attendance/scan", response_model=QrScanOut)
def member_scan_gate_qr(
    body: QrScanIn,
    ctx: AuthContext = Depends(require_roles("member")),
    db: Session = Depends(get_db),
) -> QrScanOut:
    gym = _get_gym(db, ctx.gym_id)
    return scan_gate_qr(db, gym, ctx.user, body)


@router.get("/attendance/streak", response_model=StreakOut)
def member_attendance_streak(
    ctx: AuthContext = Depends(require_roles("member")),
    db: Session = Depends(get_db),
) -> StreakOut:
    gym = _get_gym(db, ctx.gym_id)
    mp = _ensure_member_profile(db, gym, ctx.user)
    db.commit()
    return get_member_streak(db, gym, mp.id)


@router.get("/workout/today", response_model=WorkoutTodayOut)
def member_workout_today(
    ctx: AuthContext = Depends(require_roles("member")),
    db: Session = Depends(get_db),
) -> WorkoutTodayOut:
    return get_member_workout_today(db, ctx.gym_id, ctx.user)


@router.post("/workout/items/{item_id}/toggle", response_model=WorkoutTodayOut)
def member_toggle_workout_item(
    item_id: uuid.UUID,
    ctx: AuthContext = Depends(require_roles("member")),
    db: Session = Depends(get_db),
) -> WorkoutTodayOut:
    return toggle_workout_item(db, ctx.gym_id, ctx.user, item_id)


@router.get("/profile", response_model=MemberProfileOut)
def member_profile(
    ctx: AuthContext = Depends(require_roles("member")),
    db: Session = Depends(get_db),
) -> MemberProfileOut:
    gym = _get_gym(db, ctx.gym_id)
    return get_member_profile(db, gym, ctx.user)
