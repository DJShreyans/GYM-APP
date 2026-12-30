import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.security import AuthContext, require_roles
from app.db.session import get_db
from app.schemas.phase4 import (
    ExerciseOut,
    TrainerDietPlanOut,
    TrainerDietSaveIn,
    TrainerMemberDetailOut,
    TrainerMembersOut,
    TrainerWorkoutPlanOut,
    TrainerWorkoutSaveIn,
    WeightLogCreateIn,
    WeightLogOut,
)
from app.services.phase4 import (
    add_member_weight_log,
    get_trainer_member_detail,
    get_trainer_members,
    list_exercises,
    save_member_diet_plan,
    save_member_workout_plan,
)

router = APIRouter(prefix="/api/v1/trainer", tags=["trainer"])


@router.get("/members", response_model=TrainerMembersOut)
def trainer_members(
    ctx: AuthContext = Depends(require_roles("trainer")),
    db: Session = Depends(get_db),
) -> TrainerMembersOut:
    return get_trainer_members(db, ctx.gym_id, ctx.user.id)


@router.get("/members/{member_id}", response_model=TrainerMemberDetailOut)
def trainer_member_detail(
    member_id: uuid.UUID,
    ctx: AuthContext = Depends(require_roles("trainer")),
    db: Session = Depends(get_db),
) -> TrainerMemberDetailOut:
    return get_trainer_member_detail(db, ctx.gym_id, ctx.user.id, member_id)


@router.post("/members/{member_id}/weights", response_model=WeightLogOut)
def trainer_add_weight(
    member_id: uuid.UUID,
    body: WeightLogCreateIn,
    ctx: AuthContext = Depends(require_roles("trainer")),
    db: Session = Depends(get_db),
) -> WeightLogOut:
    return add_member_weight_log(db, ctx.gym_id, ctx.user.id, member_id, body.weight_kg)


@router.get("/exercises", response_model=list[ExerciseOut])
def trainer_exercises(
    ctx: AuthContext = Depends(require_roles("trainer")),
    db: Session = Depends(get_db),
) -> list[ExerciseOut]:
    return list_exercises(db, ctx.gym_id)


@router.put("/members/{member_id}/workout", response_model=TrainerWorkoutPlanOut)
def trainer_save_workout(
    member_id: uuid.UUID,
    body: TrainerWorkoutSaveIn,
    ctx: AuthContext = Depends(require_roles("trainer")),
    db: Session = Depends(get_db),
) -> TrainerWorkoutPlanOut:
    return save_member_workout_plan(db, ctx.gym_id, ctx.user.id, member_id, body)


@router.put("/members/{member_id}/diet", response_model=TrainerDietPlanOut)
def trainer_save_diet(
    member_id: uuid.UUID,
    body: TrainerDietSaveIn,
    send: bool = Query(default=False),
    ctx: AuthContext = Depends(require_roles("trainer")),
    db: Session = Depends(get_db),
) -> TrainerDietPlanOut:
    return save_member_diet_plan(db, ctx.gym_id, ctx.user.id, member_id, body, send_to_member=send)


@router.post("/members/{member_id}/diet/send", response_model=TrainerDietPlanOut)
def trainer_send_diet(
    member_id: uuid.UUID,
    body: TrainerDietSaveIn,
    ctx: AuthContext = Depends(require_roles("trainer")),
    db: Session = Depends(get_db),
) -> TrainerDietPlanOut:
    return save_member_diet_plan(db, ctx.gym_id, ctx.user.id, member_id, body, send_to_member=True)
