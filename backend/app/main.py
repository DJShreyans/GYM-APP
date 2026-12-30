from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.auth import router as auth_router
from app.api.v1.member import router as member_router
from app.api.v1.owner import router as owner_settings_router
from app.api.v1.owner_ops import router as owner_ops_router
from app.api.v1.reception import router as reception_router
from app.api.v1.role_stubs import router as role_stubs_router
from app.api.v1.trainer import router as trainer_router
from app.api.v1.webhooks import router as webhooks_router
from app.core.config import get_settings
from app.db.seed import ensure_base_gym_and_roles, seed_demo_data
from app.db.session import SessionLocal


def create_app(enable_lifespan_seed: bool = True) -> FastAPI:
    settings = get_settings()

    @asynccontextmanager
    async def managed_lifespan(_app: FastAPI):
        if enable_lifespan_seed and settings.app_env != "testing":
            with SessionLocal() as db:
                if settings.demo_mode:
                    seed_demo_data(db)
                else:
                    ensure_base_gym_and_roles(db)
                    db.commit()
        yield

    app = FastAPI(
        title="Aapka Gym API",
        version="0.1.0",
        lifespan=managed_lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-Webhook-Signature"],
    )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(self), geolocation=(self)")
        return response

    app.include_router(auth_router)
    app.include_router(member_router)
    app.include_router(owner_settings_router)
    app.include_router(owner_ops_router)
    app.include_router(reception_router)
    app.include_router(role_stubs_router)
    app.include_router(trainer_router)
    app.include_router(webhooks_router)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
