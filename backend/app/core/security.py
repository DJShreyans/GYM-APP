import hashlib
import hmac
import re
import secrets
import time as time_module
import uuid
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Cookie, Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.models.user import User, UserRole

PHONE_REGEX = re.compile(r"^\+91[6-9]\d{9}$")
TEN_DIGIT_REGEX = re.compile(r"^[6-9]\d{9}$")

ROLE_LABELS = {
    "member": "Member",
    "reception": "Reception",
    "trainer": "Trainer",
    "owner": "Malik",
}


def normalize_indian_phone(raw_phone: str) -> str:
    """Normalize a 10-digit or +91 Indian mobile number to E.164 (+91XXXXXXXXXX)."""
    cleaned = re.sub(r"[\s\-()]+", "", raw_phone.strip())
    if cleaned.startswith("91") and len(cleaned) == 12:
        cleaned = "+" + cleaned
    elif TEN_DIGIT_REGEX.match(cleaned):
        cleaned = "+91" + cleaned
    if not PHONE_REGEX.match(cleaned):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Valid 10-digit Indian mobile number (+91) daalein.",
        )
    return cleaned


def generate_otp_code(demo_mode: bool = False) -> str:
    if demo_mode:
        # Still 4 digits, still hashed and verified via OtpChallenge in DB
        return f"{secrets.randbelow(9000) + 1000}"
    return f"{secrets.randbelow(9000) + 1000}"


def hash_otp(phone_e164: str, otp_code: str, secret_key: str) -> str:
    msg = f"{phone_e164}:{otp_code}".encode("utf-8")
    return hmac.new(secret_key.encode("utf-8"), msg, hashlib.sha256).hexdigest()


def verify_otp_hash(phone_e164: str, otp_code: str, expected_hash: str, secret_key: str) -> bool:
    actual_hash = hash_otp(phone_e164, otp_code, secret_key)
    return hmac.compare_digest(actual_hash, expected_hash)


class SlidingWindowRateLimiter:
    """Simple in-memory rate limiter for login and OTP endpoints."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check_and_record(self, key: str, max_hits: int, window_seconds: int) -> None:
        now = time_module.monotonic()
        bucket = self._hits[key]
        cutoff = now - window_seconds
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= max_hits:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Bahut zyada koshish hui. Thodi der baad try karein.",
            )
        bucket.append(now)

    def reset(self) -> None:
        self._hits.clear()


otp_rate_limiter = SlidingWindowRateLimiter()


def create_session_token(
    user_id: uuid.UUID,
    gym_id: uuid.UUID,
    active_role: str,
    settings: Settings,
) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "gym_id": str(gym_id),
        "role": active_role,
        "typ": "session",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=settings.session_expire_hours)).timestamp()),
    }
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


def create_role_selection_token(
    user_id: uuid.UUID,
    gym_id: uuid.UUID,
    allowed_roles: list[str],
    settings: Settings,
) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "gym_id": str(gym_id),
        "allowed_roles": allowed_roles,
        "typ": "role_select",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=10)).timestamp()),
    }
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


def decode_token(token: str, settings: Settings, expected_type: str) -> dict:
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expire ho gaya hai. Dobara login karein.",
        ) from exc
    if payload.get("typ") != expected_type:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid session token.",
        )
    return payload


@dataclass(frozen=True)
class AuthContext:
    user: User
    gym_id: uuid.UUID
    active_role: str
    assigned_roles: list[str]


def get_auth_context(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    authorization: str | None = Header(default=None),
    gym_session: str | None = Cookie(default=None),
) -> AuthContext:
    token: str | None = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    elif gym_session:
        token = gym_session

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Login zaroori hai.",
        )

    payload = decode_token(token, settings, expected_type="session")
    try:
        user_id = uuid.UUID(payload["sub"])
        gym_id = uuid.UUID(payload["gym_id"])
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid session.") from exc

    active_role = payload.get("role")
    user = db.scalar(
        select(User)
        .options(selectinload(User.roles).selectinload(UserRole.role))
        .where(User.id == user_id, User.gym_id == gym_id)
    )
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account inactive ya nahi mila.")

    assigned_roles = [ur.role.code for ur in user.roles]
    if active_role not in assigned_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Is role ki permission nahi hai.",
        )

    return AuthContext(
        user=user,
        gym_id=gym_id,
        active_role=active_role,
        assigned_roles=assigned_roles,
    )


def require_roles(*allowed_roles: str):
    def dependency(ctx: AuthContext = Depends(get_auth_context)) -> AuthContext:
        if ctx.active_role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Aapko is hisse ka access nahi hai.",
            )
        return ctx

    return dependency


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"
