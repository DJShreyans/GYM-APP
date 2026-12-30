import base64
import io
import secrets
import uuid

import qrcode
import qrcode.image.svg
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.money import format_inr
from app.core.security import ROLE_LABELS, AuthContext, normalize_indian_phone, require_roles
from app.db.session import get_db
from app.models import AuditLog, Gym, MemberProfile, Plan, Role, TrainerAssignment, User, UserRole
from app.schemas.phase1 import (
    GymSettingsOut,
    GymSettingsUpdateIn,
    PlanAdminOut,
    PlanCreateIn,
    PlanUpdateIn,
    RoleOption,
    SettingsBundleOut,
    StaffCreateIn,
    StaffOut,
    StaffUpdateIn,
    TrainerAssignmentOut,
    TrainerMemberAssignIn,
)

router = APIRouter(prefix="/api/v1/owner/settings", tags=["owner-settings"])

VALID_ROLE_CODES = {"member", "reception", "trainer", "owner"}


def _qr_svg_data_url(qr_token: str) -> str:
    img = qrcode.make(qr_token, image_factory=qrcode.image.svg.SvgPathImage)
    buf = io.BytesIO()
    img.save(buf)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/svg+xml;base64,{b64}"


def _serialize_gym(gym: Gym) -> GymSettingsOut:
    return GymSettingsOut(
        id=gym.id,
        name=gym.name,
        logo_url=gym.logo_url,
        accent_color=gym.accent_color,
        opening_time=gym.opening_time,
        weekly_off_weekday=gym.weekly_off_weekday,
        morning_cutoff_time=gym.morning_cutoff_time,
        latitude=gym.latitude,
        longitude=gym.longitude,
        checkin_radius_m=gym.checkin_radius_m,
        gate_qr_token=gym.gate_qr_token,
        gate_qr_svg_data_url=_qr_svg_data_url(gym.gate_qr_token),
    )


def _serialize_plan(plan: Plan) -> PlanAdminOut:
    return PlanAdminOut(
        id=plan.id,
        name=plan.name,
        duration_months=plan.duration_months,
        price_paise=plan.price_paise,
        price_display=format_inr(plan.price_paise),
        includes_text=plan.includes_text,
        badge_text=plan.badge_text,
        includes_diet_plan=plan.includes_diet_plan,
        includes_trainer_support=plan.includes_trainer_support,
        includes_qr_entry=plan.includes_qr_entry,
        is_default_selected=plan.is_default_selected,
        is_active=plan.is_active,
        sort_order=plan.sort_order,
    )


def _serialize_staff(user: User) -> StaffOut:
    return StaffOut(
        id=user.id,
        phone_e164=user.phone_e164,
        full_name=user.full_name,
        is_active=user.is_active,
        roles=[
            RoleOption(code=ur.role.code, label=ROLE_LABELS.get(ur.role.code, ur.role.label))
            for ur in user.roles
        ],
    )


@router.get("", response_model=SettingsBundleOut)
def get_settings_bundle(
    ctx: AuthContext = Depends(require_roles("owner")),
    db: Session = Depends(get_db),
) -> SettingsBundleOut:
    gym = db.scalar(select(Gym).where(Gym.id == ctx.gym_id))
    assert gym is not None
    plans = list(db.scalars(select(Plan).where(Plan.gym_id == gym.id).order_by(Plan.sort_order)))

    # Staff = users who have at least one non-member role (reception, trainer, owner)
    users = list(
        db.scalars(
            select(User)
            .options(selectinload(User.roles).selectinload(UserRole.role))
            .where(User.gym_id == gym.id)
            .order_by(User.full_name)
        )
    )
    staff = [
        _serialize_staff(u)
        for u in users
        if any(ur.role.code in {"reception", "trainer", "owner"} for ur in u.roles)
    ]

    member_profiles = list(
        db.scalars(
            select(MemberProfile)
            .options(selectinload(MemberProfile.user))
            .where(MemberProfile.gym_id == gym.id)
            .order_by(MemberProfile.member_number)
            .limit(50)
        )
    )
    active_assignments = {
        a.member_id: a.trainer_user_id
        for a in db.scalars(
            select(TrainerAssignment).where(TrainerAssignment.gym_id == gym.id, TrainerAssignment.active.is_(True))
        )
    }
    users_by_id = {u.id: u for u in users}
    assignments_out = []
    for mp in member_profiles:
        tid = active_assignments.get(mp.id)
        t_user = users_by_id.get(tid) if tid else None
        assignments_out.append(
            TrainerAssignmentOut(
                member_id=mp.id,
                member_number=mp.member_number,
                member_name=mp.user.full_name,
                trainer_user_id=tid,
                trainer_name=t_user.full_name if t_user else None,
            )
        )

    return SettingsBundleOut(
        gym=_serialize_gym(gym),
        plans=[_serialize_plan(p) for p in plans],
        staff=staff,
        trainer_assignments=assignments_out,
    )


@router.patch("/gym", response_model=GymSettingsOut)
def update_gym_settings(
    body: GymSettingsUpdateIn,
    ctx: AuthContext = Depends(require_roles("owner")),
    db: Session = Depends(get_db),
) -> GymSettingsOut:
    gym = db.scalar(select(Gym).where(Gym.id == ctx.gym_id))
    assert gym is not None

    if body.name is not None:
        gym.name = body.name.strip()
    if body.logo_url is not None:
        gym.logo_url = body.logo_url.strip() or None
    if body.accent_color is not None:
        gym.accent_color = body.accent_color.upper()
    if body.opening_time is not None:
        gym.opening_time = body.opening_time
    if body.clear_weekly_off:
        gym.weekly_off_weekday = None
    elif body.weekly_off_weekday is not None:
        gym.weekly_off_weekday = body.weekly_off_weekday
    if body.morning_cutoff_time is not None:
        gym.morning_cutoff_time = body.morning_cutoff_time
    if body.latitude is not None:
        gym.latitude = body.latitude
    if body.longitude is not None:
        gym.longitude = body.longitude
    if body.checkin_radius_m is not None:
        gym.checkin_radius_m = body.checkin_radius_m

    db.add(
        AuditLog(
            gym_id=gym.id,
            actor_user_id=ctx.user.id,
            action="gym_settings_updated",
            entity_type="gym",
            entity_id=str(gym.id),
            metadata_json=body.model_dump(mode="json", exclude_none=True),
        )
    )
    db.commit()
    db.refresh(gym)
    return _serialize_gym(gym)


@router.post("/gate-qr/rotate", response_model=GymSettingsOut)
def rotate_gate_qr(
    ctx: AuthContext = Depends(require_roles("owner")),
    db: Session = Depends(get_db),
) -> GymSettingsOut:
    gym = db.scalar(select(Gym).where(Gym.id == ctx.gym_id))
    assert gym is not None
    gym.gate_qr_token = f"AGY-GATE-{secrets.token_urlsafe(12)}"
    db.add(
        AuditLog(
            gym_id=gym.id,
            actor_user_id=ctx.user.id,
            action="gate_qr_rotated",
            entity_type="gym",
            entity_id=str(gym.id),
            metadata_json={},
        )
    )
    db.commit()
    db.refresh(gym)
    return _serialize_gym(gym)


@router.post("/plans", response_model=PlanAdminOut, status_code=status.HTTP_201_CREATED)
def create_plan(
    body: PlanCreateIn,
    ctx: AuthContext = Depends(require_roles("owner")),
    db: Session = Depends(get_db),
) -> PlanAdminOut:
    if body.is_default_selected:
        for existing in db.scalars(select(Plan).where(Plan.gym_id == ctx.gym_id)):
            existing.is_default_selected = False

    max_order = max((p.sort_order for p in db.scalars(select(Plan).where(Plan.gym_id == ctx.gym_id))), default=0)
    plan = Plan(
        gym_id=ctx.gym_id,
        name=body.name.strip(),
        duration_months=body.duration_months,
        price_paise=body.price_paise,
        includes_text=body.includes_text.strip(),
        badge_text=body.badge_text.strip() if body.badge_text else None,
        includes_diet_plan=body.includes_diet_plan,
        includes_trainer_support=body.includes_trainer_support,
        includes_qr_entry=body.includes_qr_entry,
        is_default_selected=body.is_default_selected,
        is_active=True,
        sort_order=max_order + 1,
    )
    db.add(plan)
    db.flush()
    db.add(
        AuditLog(
            gym_id=ctx.gym_id,
            actor_user_id=ctx.user.id,
            action="plan_created",
            entity_type="plan",
            entity_id=str(plan.id),
            metadata_json={"name": plan.name, "price_paise": plan.price_paise},
        )
    )
    db.commit()
    return _serialize_plan(plan)


@router.patch("/plans/{plan_id}", response_model=PlanAdminOut)
def update_plan(
    plan_id: uuid.UUID,
    body: PlanUpdateIn,
    ctx: AuthContext = Depends(require_roles("owner")),
    db: Session = Depends(get_db),
) -> PlanAdminOut:
    plan = db.scalar(select(Plan).where(Plan.id == plan_id, Plan.gym_id == ctx.gym_id))
    if plan is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan nahi mila.")

    old_price = plan.price_paise
    if body.is_default_selected:
        for existing in db.scalars(select(Plan).where(Plan.gym_id == ctx.gym_id)):
            existing.is_default_selected = False

    for field in (
        "name",
        "duration_months",
        "price_paise",
        "includes_text",
        "badge_text",
        "includes_diet_plan",
        "includes_trainer_support",
        "includes_qr_entry",
        "is_default_selected",
        "is_active",
    ):
        val = getattr(body, field)
        if val is not None:
            setattr(plan, field, val.strip() if isinstance(val, str) else val)

    action = "plan_price_changed" if body.price_paise is not None and body.price_paise != old_price else "plan_updated"
    db.add(
        AuditLog(
            gym_id=ctx.gym_id,
            actor_user_id=ctx.user.id,
            action=action,
            entity_type="plan",
            entity_id=str(plan.id),
            metadata_json={"old_price_paise": old_price, "new_price_paise": plan.price_paise},
        )
    )
    db.commit()
    return _serialize_plan(plan)


@router.post("/staff", response_model=StaffOut, status_code=status.HTTP_201_CREATED)
def upsert_staff(
    body: StaffCreateIn,
    ctx: AuthContext = Depends(require_roles("owner")),
    db: Session = Depends(get_db),
) -> StaffOut:
    phone_e164 = normalize_indian_phone(body.phone)
    invalid = [r for r in body.roles if r not in VALID_ROLE_CODES]
    if invalid:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Invalid roles: {invalid}")

    roles_map = {r.code: r for r in db.scalars(select(Role))}
    user = db.scalar(
        select(User)
        .options(selectinload(User.roles).selectinload(UserRole.role))
        .where(User.gym_id == ctx.gym_id, User.phone_e164 == phone_e164)
    )
    if user is None:
        user = User(gym_id=ctx.gym_id, phone_e164=phone_e164, full_name=body.full_name.strip(), is_active=True)
        db.add(user)
        db.flush()
    else:
        user.full_name = body.full_name.strip()
        user.is_active = True

    existing_codes = {ur.role.code for ur in user.roles}
    for code in body.roles:
        if code not in existing_codes:
            db.add(UserRole(gym_id=ctx.gym_id, user_id=user.id, role_id=roles_map[code].id))
            existing_codes.add(code)

    db.add(
        AuditLog(
            gym_id=ctx.gym_id,
            actor_user_id=ctx.user.id,
            action="staff_updated",
            entity_type="user",
            entity_id=str(user.id),
            metadata_json={"phone": phone_e164, "roles": sorted(existing_codes)},
        )
    )
    db.commit()
    user = db.scalar(
        select(User)
        .options(selectinload(User.roles).selectinload(UserRole.role))
        .execution_options(populate_existing=True)
        .where(User.id == user.id)
    )
    assert user is not None
    return _serialize_staff(user)


@router.patch("/staff/{user_id}", response_model=StaffOut)
def update_staff(
    user_id: uuid.UUID,
    body: StaffUpdateIn,
    ctx: AuthContext = Depends(require_roles("owner")),
    db: Session = Depends(get_db),
) -> StaffOut:
    user = db.scalar(
        select(User)
        .options(selectinload(User.roles).selectinload(UserRole.role))
        .where(User.id == user_id, User.gym_id == ctx.gym_id)
    )
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Staff account nahi mila.")

    if body.full_name is not None:
        user.full_name = body.full_name.strip()
    if body.is_active is not None:
        if user.id == ctx.user.id and not body.is_active:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Khud ka owner account deactivate nahi kar sakte.")
        user.is_active = body.is_active
    if body.roles is not None:
        invalid = [r for r in body.roles if r not in VALID_ROLE_CODES]
        if invalid:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Invalid roles: {invalid}")
        if user.id == ctx.user.id and "owner" not in body.roles:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Khud ka owner role hata nahi sakte.")
        roles_map = {r.code: r for r in db.scalars(select(Role))}
        for ur in list(user.roles):
            db.delete(ur)
        db.flush()
        for code in set(body.roles):
            db.add(UserRole(gym_id=ctx.gym_id, user_id=user.id, role_id=roles_map[code].id))

    db.add(
        AuditLog(
            gym_id=ctx.gym_id,
            actor_user_id=ctx.user.id,
            action="staff_updated",
            entity_type="user",
            entity_id=str(user.id),
            metadata_json=body.model_dump(mode="json", exclude_none=True),
        )
    )
    db.commit()
    user = db.scalar(
        select(User)
        .options(selectinload(User.roles).selectinload(UserRole.role))
        .execution_options(populate_existing=True)
        .where(User.id == user.id)
    )
    assert user is not None
    return _serialize_staff(user)


@router.post("/trainer-assignments", response_model=TrainerAssignmentOut)
def assign_trainer(
    body: TrainerMemberAssignIn,
    ctx: AuthContext = Depends(require_roles("owner")),
    db: Session = Depends(get_db),
) -> TrainerAssignmentOut:
    trainer = db.scalar(
        select(User)
        .options(selectinload(User.roles).selectinload(UserRole.role))
        .where(User.id == body.trainer_user_id, User.gym_id == ctx.gym_id, User.is_active.is_(True))
    )
    if trainer is None or not any(ur.role.code == "trainer" for ur in trainer.roles):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Valid trainer select karein.")

    member = db.scalar(
        select(MemberProfile)
        .options(selectinload(MemberProfile.user))
        .where(MemberProfile.id == body.member_id, MemberProfile.gym_id == ctx.gym_id)
    )
    if member is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member nahi mila.")

    for existing in db.scalars(
        select(TrainerAssignment).where(
            TrainerAssignment.gym_id == ctx.gym_id,
            TrainerAssignment.member_id == member.id,
            TrainerAssignment.active.is_(True),
        )
    ):
        existing.active = False

    db.add(
        TrainerAssignment(
            gym_id=ctx.gym_id,
            trainer_user_id=trainer.id,
            member_id=member.id,
            active=True,
        )
    )
    member.has_personal_trainer = True
    db.commit()
    return TrainerAssignmentOut(
        member_id=member.id,
        member_number=member.member_number,
        member_name=member.user.full_name,
        trainer_user_id=trainer.id,
        trainer_name=trainer.full_name,
    )
