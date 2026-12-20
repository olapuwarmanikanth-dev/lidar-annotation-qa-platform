"""Application settings, loaded from environment variables (see .env.example)."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_JWT_SECRET = "change-me-in-env"  # noqa: S105 - placeholder, rejected in production


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["development", "test", "production"] = "development"
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/lidarqa"
    data_dir: Path = Path("data")

    jwt_secret: SecretStr = SecretStr(DEFAULT_JWT_SECRET)
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = Field(default=30, ge=1, le=24 * 60)
    # Proxies in front of the API that append to X-Forwarded-For (see app/core/client_ip.py).
    # 0 ignores the header. Set it only to the number of proxies the deployment really has.
    trusted_proxy_hops: int = Field(default=0, ge=0, le=5)

    # Read-only guest access for a public demo (off by default). The guest signs in as an
    # existing user whose role is viewer, and every write is refused (20 guest sign-ins per
    # minute per client).
    guest_demo_enabled: bool = False
    guest_demo_email: str = "viewer@demo.local"

    max_upload_mb: int = Field(default=20, ge=1, le=200)
    max_frames_per_import: int = 2_000
    max_objects_per_import: int = 200_000

    cors_origins: list[str] = ["http://localhost:5173"]

    ai_provider: Literal["off", "mock", "anthropic"] = "mock"
    anthropic_api_key: SecretStr | None = None
    anthropic_model: str = "claude-opus-5-5"
    anthropic_max_tokens: int = Field(default=4096, ge=256, le=16000)

    demo_password: SecretStr | None = None
    test_database_url: str | None = None

    log_level: str = "INFO"

    @field_validator("database_url", "test_database_url")
    @classmethod
    def _psycopg_driver(cls, url: str | None) -> str | None:
        """Hosted Postgres (e.g. Neon) hands out postgres:// URLs; use the psycopg 3 driver."""
        if url is None:
            return None
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url[len(prefix) :]
        return url

    @model_validator(mode="after")
    def _production_guard(self) -> "Settings":
        """Refuse to start a production instance with development-grade settings."""
        if self.app_env == "production":
            secret = self.jwt_secret.get_secret_value()
            if secret == DEFAULT_JWT_SECRET or len(secret) < 32:
                raise ValueError(
                    "JWT_SECRET must be a random value of at least 32 characters in production"
                )
            if "*" in self.cors_origins:
                raise ValueError("CORS_ORIGINS must list explicit origins in production")
        return self

    @property
    def uploads_dir(self) -> Path:
        return self.data_dir / "uploads"


@lru_cache
def get_settings() -> Settings:
    return Settings()
