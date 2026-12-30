import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings, get_settings
from app.core.money import format_inr
from app.core.security import (
    ROLE_LABELS,
    AuthContext,
    create_role_selection_token,
    create_session_token,
    decode_token,
    generate_otp_code,
    get_auth_context,
    get_client_ip,
    hash_otp,
    normalize_indian_phone,
    otp_rate_limiter,
    verify_otp_hash,
)
from app.db.seed import ensure_base_gym_and_roles
from app.db.session import get_db
from app.integrations.otp import get_otp_provider
from app.models import Gym, MemberProfile, OtpChallenge, Plan, Role, User, UserRole
from app.schemas.phase1 import (
    GymPublicOut,
    OtpRequestIn,
    OtpRequestOut,
    OtpVerifyIn,
    OtpVerifyOut,
    PlanPublicOut,
    RoleOption,
    SelectRoleIn,
    UserSummaryOut,
)

router = APIRouter(prefix="/api/v1", tags=["auth"])


def _build_user_summary(user: User, active_role: str) -> UserSummaryOut:
    role_options = [
        RoleOption(code=ur.role.code, label=ROLE_LABELS.get(ur.role.code, ur.role.label))
        for ur in user.roles
    ]
    return UserSummaryOut(
        id=user.id,
        gym_id=user.gym_id,
        phone_e164=user.phone_e164,
        full_name=user.full_name,
        active_role=active_role,
        active_role_label=ROLE_LABELS.get(active_role, active_role.title()),
        assigned_roles=role_options,
    )


def _set_session_cookie(response: Response, token: str, settings: Settings) -> None:
    response.set_cookie(
        key=settings.cookie_name,
        value=token,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=settings.session_expire_hours * 3600,
        path="/",
    )


@router.get("/public/gym", response_model=GymPublicOut)
def get_public_gym(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> GymPublicOut:
    gym, _, _ = ensure_base_gym_and_roles(db)
    plans = list(
        db.scalars(
            select(Plan)
            .where(Plan.gym_id == gym.id, Plan.is_active.is_(True))
            .order_by(Plan.sort_order)
        )
    )
    db.commit()
    return GymPublicOut(
        id=gym.id,
        name=gym.name,
        logo_url=gym.logo_url,
        accent_color=gym.accent_color,
        opening_time=gym.opening_time,
        demo_mode=settings.demo_mode,
        plans=[
            PlanPublicOut(
                id=p.id,
                name=p.name,
                duration_months=p.duration_months,
                price_paise=p.price_paise,
                price_display=format_inr(p.price_paise),
                includes_text=p.includes_text,
                badge_text=p.badge_text,
                includes_diet_plan=p.includes_diet_plan,
                includes_trainer_support=p.includes_trainer_support,
                includes_qr_entry=p.includes_qr_entry,
                is_default_selected=p.is_default_selected,
            )
            for p in plans
        ],
    )


@router.post("/auth/otp/request", response_model=OtpRequestOut)
def request_otp(
    body: OtpRequestIn,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> OtpRequestOut:
    phone_e164 = normalize_indian_phone(body.phone)
    client_ip = get_client_ip(request)
    otp_rate_limiter.check_and_record(
        f"otp_req_ip:{client_ip}",
        settings.otp_rate_limit_max_requests,
        settings.otp_rate_limit_window_seconds,
    )
    otp_rate_limiter.check_and_record(
        f"otp_req_phone:{phone_e164}",
        settings.otp_rate_limit_max_requests,
        settings.otp_rate_limit_window_seconds,
    )

    gym, _, _ = ensure_base_gym_and_roles(db)
    now = datetime.now(timezone.utc)

    latest = db.scalar(
        select(OtpChallenge)
        .where(OtpChallenge.gym_id == gym.id, OtpChallenge.phone_e164 == phone_e164)
        .order_by(desc(OtpChallenge.created_at))
        .limit(1)
    )
    if latest is not None and latest.consumed_at is None:
        created = latest.created_at
        if created.tzinfo is None:
            created = created.replace(tzinfo=timezone.utc)
        elapsed = (now - created).total_seconds()
        if elapsed < settings.otp_resend_cooldown_seconds:
            wait_sec = int(settings.otp_resend_cooldown_seconds - elapsed) + 1
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"{wait_sec} second baad dobara OTP bhejein.",
            )

    otp_code = generate_otp_code(demo_mode=settings.demo_mode)
    challenge = OtpChallenge(
        gym_id=gym.id,
        phone_e164=phone_e164,
        otp_hash=hash_otp(phone_e164, otp_code, settings.secret_key),
        expires_at=now + timedelta(minutes=settings.otp_expiry_minutes),
        attempts=0,
    )
    db.add(challenge)
    db.commit()

    get_otp_provider().send_otp(phone_e164, otp_code, gym.name)

    return OtpRequestOut(
        message="4-digit OTP bhej diya gaya hai.",
        expires_in_seconds=settings.otp_expiry_minutes * 60,
        resend_after_seconds=settings.otp_resend_cooldown_seconds,
        demo_otp_hint=otp_code if (settings.demo_mode and settings.app_env == "development") else None,
    )


@router.post("/auth/otp/verify", response_model=OtpVerifyOut)
def verify_otp(
    body: OtpVerifyIn,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> OtpVerifyOut:
    phone_e164 = normalize_indian_phone(body.phone)
    client_ip = get_client_ip(request)
    otp_rate_limiter.check_and_record(
        f"otp_verify_ip:{client_ip}",
        settings.otp_rate_limit_max_requests * 2,
        settings.otp_rate_limit_window_seconds,
    )

    gym = db.scalar(select(Gym).limit(1))
    if gym is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Pehle OTP bhejein.")

    challenge = db.scalar(
        select(OtpChallenge)
        .where(
            OtpChallenge.gym_id == gym.id,
            OtpChallenge.phone_e164 == phone_e164,
            OtpChallenge.consumed_at.is_(None),
        )
        .order_by(desc(OtpChallenge.created_at))
        .limit(1)
    )
    if challenge is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Valid OTP nahi mila. Dobara bhejein.")

    now = datetime.now(timezone.utc)
    expires_at = challenge.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if now > expires_at:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="OTP expire ho gaya. Naya OTP bhejein.")

    if challenge.attempts >= settings.otp_max_attempts:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Galat OTP ki limit poori ho gayi. Naya OTP bhejein.",
        )

    if not verify_otp_hash(phone_e164, body.otp, challenge.otp_hash, settings.secret_key):
        challenge.attempts += 1
        db.commit()
        remaining = max(0, settings.otp_max_attempts - challenge.attempts)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Galat OTP. {remaining} koshish baaki hai.",
        )

    challenge.consumed_at = now

    user = db.scalar(
        select(User)
        .options(selectinload(User.roles).selectinload(UserRole.role))
        .where(User.gym_id == gym.id, User.phone_e164 == phone_e164)
    )
    if user is None:
        # Self-signup ALWAYS creates Member role only (never staff/owner)
        member_role = db.scalar(select(Role).where(Role.code == "member"))
        if member_role is None:
            _, roles_by_code, _ = ensure_base_gym_and_roles(db)
            member_role = roles_by_code["member"]
        user_name = (body.full_name or "").strip() or f"Member {phone_e164[-4:]}"
        user = User(gym_id=gym.id, phone_e164=phone_e164, full_name=user_name, is_active=True)
        db.add(user)
        db.flush()
        db.add(UserRole(gym_id=gym.id, user_id=user.id, role_id=member_role.id))
        max_num = db.scalar(select(func.max(MemberProfile.member_number)).where(MemberProfile.gym_id == gym.id)) or 100
        db.add(
            MemberProfile(
                gym_id=gym.id,
                user_id=user.id,
                member_number=max_num + 1,
                whatsapp_opt_in=True,
                consent_recorded_at=now,
            )
        )
        db.flush()
        user = db.scalar(
            select(User)
            .options(selectinload(User.roles).selectinload(UserRole.role))
            .execution_options(populate_existing=True)
            .where(User.id == user.id)
        )

    if not user.is_active:
        db.commit()
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Yeh account band hai. Gym se sampark karein.")

    assigned_codes = [ur.role.code for ur in user.roles]
    if not assigned_codes:
        db.commit()
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Koi role assign nahi hai.")

    db.commit()

    if len(assigned_codes) == 1:
        active_role = assigned_codes[0]
        token = create_session_token(user.id, gym.id, active_role, settings)
        _set_session_cookie(response, token, settings)
        return OtpVerifyOut(
            status="authenticated",
            user=_build_user_summary(user, active_role),
        )

    # Multiple server-assigned roles: let user choose ONLY among those server roles
    role_options = [
        RoleOption(code=code, label=ROLE_LABELS.get(code, code.title()))
        for code in assigned_codes
    ]
    select_token = create_role_selection_token(user.id, gym.id, assigned_codes, settings)
    return OtpVerifyOut(
        status="select_role",
        role_selection_token=select_token,
        available_roles=role_options,
    )


@router.post("/auth/select-role", response_model=OtpVerifyOut)
def select_role(
    body: SelectRoleIn,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> OtpVerifyOut:
    payload = decode_token(body.role_selection_token, settings, expected_type="role_select")
    user_id = uuid.UUID(payload["sub"])
    gym_id = uuid.UUID(payload["gym_id"])

    user = db.scalar(
        select(User)
        .options(selectinload(User.roles).selectinload(UserRole.role))
        .where(User.id == user_id, User.gym_id == gym_id, User.is_active.is_(True))
    )
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account nahi mila.")

    assigned_codes = [ur.role.code for ur in user.roles]
    if body.role not in assigned_codes:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Yeh role aapke account ke liye valid nahi hai.",
        )

    token = create_session_token(user.id, gym_id, body.role, settings)
    _set_session_cookie(response, token, settings)
    return OtpVerifyOut(
        status="authenticated",
        user=_build_user_summary(user, body.role),
    )


@router.post("/auth/logout")
def logout(response: Response, settings: Settings = Depends(get_settings)) -> dict[str, bool]:
    response.delete_cookie(key=settings.cookie_name, path="/")
    return {"ok": True}


@router.get("/auth/me", response_model=UserSummaryOut)
def auth_me(ctx: AuthContext = Depends(get_auth_context)) -> UserSummaryOut:
    return _build_user_summary(ctx.user, ctx.active_role)
