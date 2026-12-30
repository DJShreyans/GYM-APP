import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import AuthContext, require_roles
from app.db.session import get_db
from app.models import (
    Attendance,
    AuditLog,
    DietPlan,
    Gym,
    Meal,
    MemberProfile,
    Membership,
    MessageLog,
    Payment,
    Plan,
    TrainerAssignment,
    User,
    WeightLog,
    WorkoutItem,
    WorkoutLog,
    WorkoutPlan,
)
from app.schemas.phase2 import (
    CsvCommitIn,
    CsvCommitOut,
    CsvPreviewOut,
    OwnerFeesLedgerOut,
    OwnerMemberRowOut,
)
from app.schemas.phase5 import (
    GayabListOut,
    GayabSendIn,
    GayabSendOut,
    OwnerDailyReportOut,
)
from app.services.phase2 import (
    commit_csv_import,
    get_owner_fees_ledger,
    get_owner_members_list,
    preview_csv_import,
)
from app.services.phase5 import (
    get_gayab_members,
    get_owner_daily_report,
    send_gayab_outreach,
)

router = APIRouter(prefix="/api/v1/owner", tags=["owner-ops"])


def _get_gym(db: Session, gym_id: uuid.UUID) -> Gym:
    gym = db.scalar(select(Gym).where(Gym.id == gym_id))
    assert gym is not None
    return gym


@router.get("/members", response_model=list[OwnerMemberRowOut])
def owner_members_list(
    q: str = Query(default=""),
    ctx: AuthContext = Depends(require_roles("owner")),
    db: Session = Depends(get_db),
) -> list[OwnerMemberRowOut]:
    return get_owner_members_list(db, ctx.gym_id, q=q)


@router.get("/fees", response_model=OwnerFeesLedgerOut)
def owner_fees_ledger(
    ctx: AuthContext = Depends(require_roles("owner")),
    db: Session = Depends(get_db),
) -> OwnerFeesLedgerOut:
    gym = _get_gym(db, ctx.gym_id)
    return get_owner_fees_ledger(db, gym)


@router.post("/import/csv/preview", response_model=CsvPreviewOut)
def owner_csv_preview(
    body: CsvCommitIn,
    ctx: AuthContext = Depends(require_roles("owner")),
    db: Session = Depends(get_db),
) -> CsvPreviewOut:
    return preview_csv_import(db, ctx.gym_id, body.csv_text)


@router.post("/import/csv/commit", response_model=CsvCommitOut)
def owner_csv_commit(
    body: CsvCommitIn,
    ctx: AuthContext = Depends(require_roles("owner")),
    db: Session = Depends(get_db),
) -> CsvCommitOut:
    gym = _get_gym(db, ctx.gym_id)
    return commit_csv_import(db, gym, body.csv_text, ctx.user.id)


@router.get("/report/today", response_model=OwnerDailyReportOut)
def owner_report_today(
    ctx: AuthContext = Depends(require_roles("owner")),
    db: Session = Depends(get_db),
) -> OwnerDailyReportOut:
    gym = _get_gym(db, ctx.gym_id)
    return get_owner_daily_report(db, gym)


@router.get("/members/gayab", response_model=GayabListOut)
def owner_gayab_members(
    ctx: AuthContext = Depends(require_roles("owner")),
    db: Session = Depends(get_db),
) -> GayabListOut:
    return get_gayab_members(db, ctx.gym_id)


@router.post("/gayab/send", response_model=GayabSendOut)
def owner_gayab_send(
    body: GayabSendIn,
    ctx: AuthContext = Depends(require_roles("owner")),
    db: Session = Depends(get_db),
) -> GayabSendOut:
    gym = _get_gym(db, ctx.gym_id)
    return send_gayab_outreach(db, gym, ctx.user.id, body.message, body.member_ids)


def _dump_rows(db: Session, model, gym_id: uuid.UUID) -> list[dict]:
    rows = list(db.scalars(select(model).where(model.gym_id == gym_id)))
    out: list[dict] = []
    for r in rows:
        item = {}
        for col in model.__table__.columns:
            val = getattr(r, col.name)
            if isinstance(val, (uuid.UUID, datetime)):
                item[col.name] = val.isoformat() if isinstance(val, datetime) else str(val)
            elif hasattr(val, "isoformat"):
                item[col.name] = val.isoformat()
            elif hasattr(val, "__float__") and not isinstance(val, (int, bool)):
                item[col.name] = float(val)
            else:
                item[col.name] = val
        out.append(item)
    return out


@router.get("/export")
def owner_export_all_data(
    ctx: AuthContext = Depends(require_roles("owner")),
    db: Session = Depends(get_db),
) -> dict:
    """Export all gym-scoped data as JSON (excludes OTP challenge hashes)."""
    gym = _get_gym(db, ctx.gym_id)
    gym_dict = {
        col.name: (
            str(getattr(gym, col.name))
            if isinstance(getattr(gym, col.name), uuid.UUID)
            else getattr(gym, col.name).isoformat()
            if hasattr(getattr(gym, col.name), "isoformat")
            else getattr(gym, col.name)
        )
        for col in Gym.__table__.columns
        if col.name != "gate_qr_token"
    }
    data = {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "gym": gym_dict,
        "users": _dump_rows(db, User, ctx.gym_id),
        "member_profiles": _dump_rows(db, MemberProfile, ctx.gym_id),
        "trainer_assignments": _dump_rows(db, TrainerAssignment, ctx.gym_id),
        "plans": _dump_rows(db, Plan, ctx.gym_id),
        "memberships": _dump_rows(db, Membership, ctx.gym_id),
        "payments": _dump_rows(db, Payment, ctx.gym_id),
        "attendances": _dump_rows(db, Attendance, ctx.gym_id),
        "workout_plans": _dump_rows(db, WorkoutPlan, ctx.gym_id),
        "workout_items": _dump_rows(db, WorkoutItem, ctx.gym_id),
        "workout_logs": _dump_rows(db, WorkoutLog, ctx.gym_id),
        "weight_logs": _dump_rows(db, WeightLog, ctx.gym_id),
        "diet_plans": _dump_rows(db, DietPlan, ctx.gym_id),
        "meals": _dump_rows(db, Meal, ctx.gym_id),
        "message_logs": _dump_rows(db, MessageLog, ctx.gym_id),
        "audit_logs": _dump_rows(db, AuditLog, ctx.gym_id),
    }
    db.add(
        AuditLog(
            gym_id=ctx.gym_id,
            actor_user_id=ctx.user.id,
            action="data_export",
            entity_type="gym",
            entity_id=str(ctx.gym_id),
            metadata_json={"members_exported": len(data["member_profiles"]), "payments_exported": len(data["payments"])},
        )
    )
    db.commit()
    return data
