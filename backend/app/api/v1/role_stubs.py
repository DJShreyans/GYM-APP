from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.security import AuthContext, require_roles
from app.db.session import get_db
from app.models import MemberProfile, TrainerAssignment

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


@router.get("/trainer/members")
def trainer_members_preview(
    ctx: AuthContext = Depends(require_roles("trainer")),
    db: Session = Depends(get_db),
) -> dict:
    # Strictly assigned members only; zero money fields returned
    assignments = list(
        db.scalars(
            select(TrainerAssignment)
            .where(
                TrainerAssignment.gym_id == ctx.gym_id,
                TrainerAssignment.trainer_user_id == ctx.user.id,
                TrainerAssignment.active.is_(True),
            )
        )
    )
    member_ids = [a.member_id for a in assignments]
    members = []
    if member_ids:
        profiles = list(
            db.scalars(
                select(MemberProfile)
                .options(selectinload(MemberProfile.user))
                .where(MemberProfile.id.in_(member_ids))
                .order_by(MemberProfile.member_number)
            )
        )
        members = [
            {
                "id": str(mp.id),
                "member_number": mp.member_number,
                "full_name": mp.user.full_name,
                "goal": mp.goal,
            }
            for mp in profiles
        ]
    return {"assigned_count": len(members), "members": members}


@router.get("/trainer/members/{member_id}")
def trainer_member_detail_preview(
    member_id: str,
    ctx: AuthContext = Depends(require_roles("trainer")),
    db: Session = Depends(get_db),
) -> dict:
    assignment = db.scalar(
        select(TrainerAssignment).where(
            TrainerAssignment.gym_id == ctx.gym_id,
            TrainerAssignment.trainer_user_id == ctx.user.id,
            TrainerAssignment.active.is_(True),
        )
    )
    # Match exact member_id against trainer's active assignments
    all_assigned = {
        str(a.member_id)
        for a in db.scalars(
            select(TrainerAssignment).where(
                TrainerAssignment.gym_id == ctx.gym_id,
                TrainerAssignment.trainer_user_id == ctx.user.id,
                TrainerAssignment.active.is_(True),
            )
        )
    }
    _ = assignment
    if member_id not in all_assigned:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Yeh member aapko assign nahi hai.",
        )
    mp = db.scalar(
        select(MemberProfile)
        .options(selectinload(MemberProfile.user))
        .where(MemberProfile.gym_id == ctx.gym_id)
    )
    for candidate in db.scalars(
        select(MemberProfile)
        .options(selectinload(MemberProfile.user))
        .where(MemberProfile.gym_id == ctx.gym_id)
    ):
        if str(candidate.id) == member_id:
            mp = candidate
            break
    return {
        "id": str(mp.id),
        "member_number": mp.member_number,
        "full_name": mp.user.full_name,
        "goal": mp.goal,
    }
