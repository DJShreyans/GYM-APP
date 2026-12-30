import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import AuthContext, require_roles
from app.db.session import get_db
from app.models import Gym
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
