from enum import StrEnum
from functools import lru_cache
from typing import Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class DeploymentMode(StrEnum):
    SELF_HOSTED = "self_hosted"
    HOSTED = "hosted"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Study-Buddy"
    api_v1_prefix: str = "/api/v1"
    environment: str = "development"
    deployment_mode: DeploymentMode = DeploymentMode.SELF_HOSTED

    # Async SQLAlchemy / SQLModel URL (e.g. postgresql+asyncpg://... or sqlite+aiosqlite:///...)
    database_url: str = "sqlite+aiosqlite:///./dev.db"

    jwt_secret: SecretStr = Field(default=SecretStr("dev-only-change-me"))
    jwt_algorithm: str = "HS256"
    access_token_ttl_seconds: int = Field(default=900, ge=60)

    # Feature & entitlement defaults (evaluated centrally via kernel/entitlements.py)
    enable_public_bank: bool = True
    outbox_poll_interval_seconds: float = Field(default=1.0, gt=0)
    outbox_batch_size: int = Field(default=50, ge=1, le=500)

    @model_validator(mode="after")
    def validate_hosted_security(self) -> Self:
        if (
            self.deployment_mode == DeploymentMode.HOSTED
            and self.jwt_secret.get_secret_value() == "dev-only-change-me"
        ):
            msg = "JWT_SECRET must be explicitly set when DEPLOYMENT_MODE=hosted"
            raise ValueError(msg)
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
