from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import AuthContext, require_roles
from app.db.session import get_db
from app.models import MemberProfile

router = APIRouter(prefix="/api/v1", tags=["role-boundaries"])


@router.get("/member/overview")
def member_overview(
    ctx: AuthContext = Depends(require_roles("member")),
    db: Session = Depends(get_db),
) -> dict:
    profile = db.scalar(
        select(MemberProfile).where(MemberProfile.gym_id == ctx.gym_id, MemberProfile.user_id == ctx.user.id)
    )
    return {
        "role": "member",
        "member_number": profile.member_number if profile else None,
        "full_name": ctx.user.full_name,
        "tabs": ["home", "workout", "qr", "profile"],
    }


@router.get("/reception/overview")
def reception_overview(
    ctx: AuthContext = Depends(require_roles("reception", "owner")),
) -> dict:
    return {
        "role": ctx.active_role,
        "full_name": ctx.user.full_name,
        "tabs": ["aaj", "fees", "renewal", "more"],
    }
