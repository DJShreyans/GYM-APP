import uuid
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, selectinload

from app.core.dates import ist_today, to_ist_date
from app.models import (
    Attendance,
    DietPlan,
    Exercise,
    Gym,
    Meal,
    MemberProfile,
    MessageLog,
    TrainerAssignment,
    User,
    WeightLog,
    WorkoutItem,
    WorkoutPlan,
)
from app.schemas.phase4 import (
    ExerciseOut,
    TrainerDietPlanOut,
    TrainerDietSaveIn,
    TrainerMealOut,
    TrainerMemberDetailOut,
    TrainerMemberListItemOut,
    TrainerMembersOut,
    TrainerWeekBoxOut,
    TrainerWorkoutItemOut,
    TrainerWorkoutPlanOut,
    TrainerWorkoutSaveIn,
    WeightLogOut,
)

GOAL_LABELS = {
    "fat_loss": "Fat loss",
    "muscle_gain": "Muscle gain",
    "fitness": "Fitness",
}


def _assert_assigned_member(
    db: Session,
    gym_id: uuid.UUID,
    trainer_user_id: uuid.UUID,
    member_id: uuid.UUID,
) -> MemberProfile:
    assignment = db.scalar(
        select(TrainerAssignment).where(
            TrainerAssignment.gym_id == gym_id,
            TrainerAssignment.trainer_user_id == trainer_user_id,
            TrainerAssignment.member_id == member_id,
            TrainerAssignment.active.is_(True),
        )
    )
    if assignment is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Yeh member aapko assign nahi hai.",
        )
    mp = db.scalar(
        select(MemberProfile)
        .options(selectinload(MemberProfile.user))
        .where(MemberProfile.id == member_id, MemberProfile.gym_id == gym_id)
    )
    if mp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member nahi mila.")
    return mp


def _compute_weight_progress(weights: list[WeightLog], goal: str | None) -> tuple[float | None, float | None, str | None, str]:
    if not weights:
        return None, None, None, "neutral"
    ordered = sorted(weights, key=lambda w: w.recorded_at)
    first_w = float(ordered[0].weight_kg)
    latest_w = float(ordered[-1].weight_kg)
    if len(ordered) < 2:
        return latest_w, None, None, "neutral"

    delta = round(latest_w - first_w, 1)
    sign = "+" if delta > 0 else ""
    display = f"{sign}{delta:.1f} kg"

    if goal == "fat_loss":
        tone = "success" if delta < 0 else ("danger" if delta > 0 else "neutral")
    elif goal == "muscle_gain":
        tone = "success" if delta > 0 else ("warning" if delta < 0 else "neutral")
    else:
        tone = "info"
    return latest_w, delta, display, tone


def _build_week_boxes(attended_dates: set, today) -> list[TrainerWeekBoxOut]:
    monday = today - timedelta(days=today.weekday())
    labels = ["M", "T", "W", "T", "F", "S", "S"]
    return [
        TrainerWeekBoxOut(
            label=labels[i],
            date_ist=monday + timedelta(days=i),
            attended=(monday + timedelta(days=i)) in attended_dates,
        )
        for i in range(7)
    ]


def get_trainer_members(db: Session, gym_id: uuid.UUID, trainer_user_id: uuid.UUID) -> TrainerMembersOut:
    assignments = list(
        db.scalars(
            select(TrainerAssignment).where(
                TrainerAssignment.gym_id == gym_id,
                TrainerAssignment.trainer_user_id == trainer_user_id,
                TrainerAssignment.active.is_(True),
            )
        )
    )
    member_ids = [a.member_id for a in assignments]
    if not member_ids:
        return TrainerMembersOut(assigned_count=0, attended_today_count=0, members=[])

    profiles = list(
        db.scalars(
            select(MemberProfile)
            .options(selectinload(MemberProfile.user))
            .where(MemberProfile.id.in_(member_ids))
            .order_by(MemberProfile.member_number)
        )
    )

    today = ist_today()
    monday = today - timedelta(days=today.weekday())
    sunday = monday + timedelta(days=6)

    att_records = list(
        db.scalars(
            select(Attendance).where(
                Attendance.gym_id == gym_id,
                Attendance.member_id.in_(member_ids),
                Attendance.attendance_date >= monday,
                Attendance.attendance_date <= sunday,
            )
        )
    )
    att_by_member: dict[uuid.UUID, set] = {}
    for rec in att_records:
        att_by_member.setdefault(rec.member_id, set()).add(rec.attendance_date)

    weight_records = list(
        db.scalars(
            select(WeightLog)
            .where(WeightLog.gym_id == gym_id, WeightLog.member_id.in_(member_ids))
            .order_by(WeightLog.recorded_at)
        )
    )
    weights_by_member: dict[uuid.UUID, list[WeightLog]] = {}
    for w in weight_records:
        weights_by_member.setdefault(w.member_id, []).append(w)

    items: list[TrainerMemberListItemOut] = []
    attended_today_count = 0
    for mp in profiles:
        att_dates = att_by_member.get(mp.id, set())
        att_today = today in att_dates
        if att_today:
            attended_today_count += 1
        latest_w, delta_w, delta_disp, delta_tone = _compute_weight_progress(
            weights_by_member.get(mp.id, []), mp.goal
        )
        items.append(
            TrainerMemberListItemOut(
                id=mp.id,
                member_number=mp.member_number,
                full_name=mp.user.full_name,
                goal=mp.goal,
                goal_label=GOAL_LABELS.get(mp.goal or "", "Fitness"),
                attended_today=att_today,
                week_boxes=_build_week_boxes(att_dates, today),
                latest_weight_kg=latest_w,
                weight_delta_kg=delta_w,
                weight_delta_display=delta_disp,
                weight_delta_tone=delta_tone,
            )
        )

    return TrainerMembersOut(
        assigned_count=len(items),
        attended_today_count=attended_today_count,
        members=items,
    )


def _serialize_workout_plan(wp: WorkoutPlan | None) -> TrainerWorkoutPlanOut:
    if wp is None or not wp.items:
        return TrainerWorkoutPlanOut(has_plan=False)
    items_out = []
    for item in sorted(wp.items, key=lambda i: i.sort_order):
        if item.duration_seconds is not None:
            presc = f"{item.sets}×{item.duration_seconds} sec"
        else:
            presc = f"{item.sets}×{item.reps or 0}"
        items_out.append(
            TrainerWorkoutItemOut(
                id=item.id,
                exercise_name=item.exercise_name,
                sets=item.sets,
                reps=item.reps,
                duration_seconds=item.duration_seconds,
                prescription_display=presc,
            )
        )
    return TrainerWorkoutPlanOut(has_plan=True, muscle_group=wp.muscle_group, items=items_out)


def _serialize_diet_plan(dp: DietPlan | None) -> TrainerDietPlanOut:
    if dp is None:
        return TrainerDietPlanOut(has_diet=False)
    meals = [
        TrainerMealOut(slot=m.slot, items_text=m.items_text, kcal=m.kcal)
        for m in sorted(dp.meals, key=lambda x: x.sort_order)
    ]
    return TrainerDietPlanOut(
        has_diet=True,
        target_kcal=dp.target_kcal,
        computed_kcal=sum(m.kcal for m in meals),
        protein_g=dp.protein_g,
        carbs_g=dp.carbs_g,
        fat_g=dp.fat_g,
        sent_to_member_at=dp.sent_to_member_at,
        meals=meals,
    )


def get_trainer_member_detail(
    db: Session,
    gym_id: uuid.UUID,
    trainer_user_id: uuid.UUID,
    member_id: uuid.UUID,
) -> TrainerMemberDetailOut:
    mp = _assert_assigned_member(db, gym_id, trainer_user_id, member_id)
    today = ist_today()
    monday = today - timedelta(days=today.weekday())
    sunday = monday + timedelta(days=6)

    att_dates = {
        rec.attendance_date
        for rec in db.scalars(
            select(Attendance).where(
                Attendance.gym_id == gym_id,
                Attendance.member_id == mp.id,
                Attendance.attendance_date >= monday,
                Attendance.attendance_date <= sunday,
            )
        )
    }

    weights = list(
        db.scalars(
            select(WeightLog)
            .where(WeightLog.gym_id == gym_id, WeightLog.member_id == mp.id)
            .order_by(desc(WeightLog.recorded_at))
        )
    )
    latest_w, delta_w, delta_disp, delta_tone = _compute_weight_progress(weights, mp.goal)
    weight_logs_out = [
        WeightLogOut(
            id=w.id,
            weight_kg=float(w.weight_kg),
            recorded_at=w.recorded_at,
            date_display=to_ist_date(w.recorded_at).strftime("%d %b %Y"),
        )
        for w in weights
    ]

    wp = db.scalar(
        select(WorkoutPlan)
        .options(selectinload(WorkoutPlan.items))
        .where(WorkoutPlan.gym_id == gym_id, WorkoutPlan.member_id == mp.id, WorkoutPlan.is_active.is_(True))
        .order_by(desc(WorkoutPlan.updated_at))
        .limit(1)
    )
    dp = db.scalar(
        select(DietPlan)
        .options(selectinload(DietPlan.meals))
        .where(DietPlan.gym_id == gym_id, DietPlan.member_id == mp.id)
        .order_by(desc(DietPlan.updated_at))
        .limit(1)
    )

    return TrainerMemberDetailOut(
        id=mp.id,
        member_number=mp.member_number,
        full_name=mp.user.full_name,
        goal=mp.goal,
        goal_label=GOAL_LABELS.get(mp.goal or "", "Fitness"),
        attended_today=today in att_dates,
        week_boxes=_build_week_boxes(att_dates, today),
        latest_weight_kg=latest_w,
        weight_delta_kg=delta_w,
        weight_delta_display=delta_disp,
        weight_delta_tone=delta_tone,
        weight_logs=weight_logs_out,
        workout=_serialize_workout_plan(wp),
        diet=_serialize_diet_plan(dp),
    )


def add_member_weight_log(
    db: Session,
    gym_id: uuid.UUID,
    trainer_user_id: uuid.UUID,
    member_id: uuid.UUID,
    weight_kg: float,
) -> WeightLogOut:
    mp = _assert_assigned_member(db, gym_id, trainer_user_id, member_id)
    now_utc = datetime.now(timezone.utc)
    wl = WeightLog(
        gym_id=gym_id,
        member_id=mp.id,
        weight_kg=round(weight_kg, 2),
        recorded_by_user_id=trainer_user_id,
        recorded_at=now_utc,
    )
    db.add(wl)
    db.commit()
    return WeightLogOut(
        id=wl.id,
        weight_kg=float(wl.weight_kg),
        recorded_at=wl.recorded_at,
        date_display=to_ist_date(wl.recorded_at).strftime("%d %b %Y"),
    )


def list_exercises(db: Session, gym_id: uuid.UUID) -> list[ExerciseOut]:
    rows = list(
        db.scalars(
            select(Exercise)
            .where((Exercise.gym_id == gym_id) | (Exercise.gym_id.is_(None)))
            .order_by(Exercise.muscle_group, Exercise.name)
        )
    )
    return [
        ExerciseOut(id=e.id, name=e.name, muscle_group=e.muscle_group, default_unit=e.default_unit)
        for e in rows
    ]


def save_member_workout_plan(
    db: Session,
    gym_id: uuid.UUID,
    trainer_user_id: uuid.UUID,
    member_id: uuid.UUID,
    body: TrainerWorkoutSaveIn,
) -> TrainerWorkoutPlanOut:
    mp = _assert_assigned_member(db, gym_id, trainer_user_id, member_id)

    for existing in db.scalars(
        select(WorkoutPlan).where(
            WorkoutPlan.gym_id == gym_id,
            WorkoutPlan.member_id == mp.id,
            WorkoutPlan.is_active.is_(True),
        )
    ):
        existing.is_active = False

    wp = WorkoutPlan(
        gym_id=gym_id,
        member_id=mp.id,
        trainer_user_id=trainer_user_id,
        muscle_group=body.muscle_group.strip(),
        is_active=True,
    )
    db.add(wp)
    db.flush()

    for idx, item in enumerate(body.items):
        if item.reps is None and item.duration_seconds is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Har exercise ke liye reps ya duration_seconds zaroori hai.",
            )
        db.add(
            WorkoutItem(
                gym_id=gym_id,
                workout_plan_id=wp.id,
                exercise_id=item.exercise_id,
                exercise_name=item.exercise_name.strip(),
                sets=item.sets,
                reps=item.reps,
                duration_seconds=item.duration_seconds,
                sort_order=idx,
            )
        )
    db.commit()

    wp = db.scalar(
        select(WorkoutPlan)
        .options(selectinload(WorkoutPlan.items))
        .where(WorkoutPlan.id == wp.id)
    )
    return _serialize_workout_plan(wp)


def save_member_diet_plan(
    db: Session,
    gym_id: uuid.UUID,
    trainer_user_id: uuid.UUID,
    member_id: uuid.UUID,
    body: TrainerDietSaveIn,
    send_to_member: bool = False,
) -> TrainerDietPlanOut:
    mp = _assert_assigned_member(db, gym_id, trainer_user_id, member_id)
    now_utc = datetime.now(timezone.utc)

    dp = db.scalar(
        select(DietPlan)
        .options(selectinload(DietPlan.meals))
        .where(DietPlan.gym_id == gym_id, DietPlan.member_id == mp.id)
        .order_by(desc(DietPlan.updated_at))
        .limit(1)
    )
    if dp is None:
        dp = DietPlan(
            gym_id=gym_id,
            member_id=mp.id,
            trainer_user_id=trainer_user_id,
        )
        db.add(dp)
        db.flush()
    else:
        dp.trainer_user_id = trainer_user_id
        for old_meal in list(dp.meals):
            db.delete(old_meal)
        db.flush()

    dp.target_kcal = body.target_kcal
    dp.protein_g = body.protein_g
    dp.carbs_g = body.carbs_g
    dp.fat_g = body.fat_g
    if send_to_member:
        dp.sent_to_member_at = now_utc

    slot_order = {"breakfast": 0, "lunch": 1, "snack": 2, "dinner": 3}
    for meal in sorted(body.meals, key=lambda m: slot_order.get(m.slot, 9)):
        db.add(
            Meal(
                gym_id=gym_id,
                diet_plan_id=dp.id,
                slot=meal.slot,
                items_text=meal.items_text.strip(),
                kcal=meal.kcal,
                sort_order=slot_order.get(meal.slot, 9),
            )
        )

    if send_to_member:
        computed = sum(m.kcal for m in body.meals)
        db.add(
            MessageLog(
                gym_id=gym_id,
                member_id=mp.id,
                category="diet_sent",
                channel="whatsapp_click",
                message_preview=f"Diet plan bheja gaya ({computed} kcal).",
                sent_by_user_id=trainer_user_id,
                sent_at=now_utc,
                sent_date_ist=ist_today(),
            )
        )

    db.commit()
    dp = db.scalar(
        select(DietPlan)
        .options(selectinload(DietPlan.meals))
        .execution_options(populate_existing=True)
        .where(DietPlan.id == dp.id)
    )
    return _serialize_diet_plan(dp)
