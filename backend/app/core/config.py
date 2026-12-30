from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    demo_mode: bool = True
    secret_key: str = "dev-only-insecure-secret-change-in-prod"
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/aapka_gym"
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    otp_expiry_minutes: int = 5
    otp_max_attempts: int = 5
    otp_resend_cooldown_seconds: int = 30
    otp_rate_limit_window_seconds: int = 300
    otp_rate_limit_max_requests: int = 10

    session_expire_hours: int = 168
    cookie_name: str = "gym_session"
    cookie_secure: bool = False

    payment_provider: str = "mock"
    payment_webhook_secret: str = "dev-only-webhook-secret-change-in-prod"

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    if settings.app_env == "production":
        if settings.secret_key == "dev-only-insecure-secret-change-in-prod" or len(settings.secret_key) < 32:
            raise RuntimeError("A strong SECRET_KEY (>=32 chars) must be set in production")
        if settings.payment_webhook_secret == "dev-only-webhook-secret-change-in-prod":
            raise RuntimeError("PAYMENT_WEBHOOK_SECRET must be set in production")
        if not settings.cookie_secure:
            raise RuntimeError("COOKIE_SECURE must be true in production")
    return settings
