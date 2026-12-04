from __future__ import annotations

from enum import StrEnum
from functools import lru_cache

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError


class AppEnvironment(StrEnum):
    DEVELOPMENT = "development"
    TEST = "test"
    STAGING = "staging"
    PRODUCTION = "production"


class ArtifactProvider(StrEnum):
    FILESYSTEM = "filesystem"
    R2 = "r2"


class LogLevel(StrEnum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"


class NotificationProvider(StrEnum):
    DISABLED = "disabled"
    CLOUDFLARE_EMAIL = "cloudflare_email"


class CredentialProvider(StrEnum):
    DEVELOPMENT_ENV = "development_env"
    FLY_SECRET = "fly_secret"


def _query_value(url: URL, key: str) -> str | None:
    value = url.query.get(key)
    if isinstance(value, tuple):
        return value[0] if value else None
    return value


def normalize_database_url(raw_url: str, environment: AppEnvironment) -> URL:
    try:
        url = make_url(raw_url.strip())
    except ArgumentError as exc:
        raise ValueError("DATABASE_URL is not a valid SQLAlchemy URL") from exc
    if url.drivername not in {"postgresql", "postgresql+psycopg"}:
        raise ValueError("DATABASE_URL must use PostgreSQL with Psycopg 3")
    if not url.database:
        raise ValueError("DATABASE_URL must include a database name")
    if environment is not AppEnvironment.DEVELOPMENT:
        if _query_value(url, "sslmode") not in {"require", "verify-full"}:
            raise ValueError("DATABASE_URL must require TLS outside development")
        if _query_value(url, "channel_binding") != "require":
            raise ValueError("DATABASE_URL must require channel binding outside development")
    return url.set(drivername="postgresql+psycopg")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        case_sensitive=True,
        env_file=None,
        extra="ignore",
        populate_by_name=True,
    )

    app_env: AppEnvironment = Field(alias="APP_ENV")
    app_version: str = Field(alias="APP_VERSION", min_length=1)
    log_level: LogLevel = Field(default=LogLevel.INFO, alias="LOG_LEVEL")
    database_url: str = Field(alias="DATABASE_URL", min_length=1)
    artifact_storage_provider: ArtifactProvider = Field(alias="ARTIFACT_STORAGE_PROVIDER")
    artifact_local_root: str | None = Field(default=None, alias="ARTIFACT_LOCAL_ROOT")
    r2_account_id: str | None = Field(default=None, alias="R2_ACCOUNT_ID")
    r2_bucket: str | None = Field(default=None, alias="R2_BUCKET")
    r2_access_key_id: str | None = Field(default=None, alias="R2_ACCESS_KEY_ID")
    r2_secret_access_key: SecretStr | None = Field(default=None, alias="R2_SECRET_ACCESS_KEY")
    api_auth_secret: SecretStr | None = Field(default=None, alias="API_AUTH_SECRET")
    api_auth_previous_secret: SecretStr | None = Field(
        default=None, alias="API_AUTH_PREVIOUS_SECRET"
    )
    github_admin_user_id: int | None = Field(default=None, alias="GITHUB_ADMIN_USER_ID", gt=0)
    github_user_access_token: SecretStr | None = Field(
        default=None, alias="GITHUB_USER_ACCESS_TOKEN"
    )
    github_credential_provider: CredentialProvider = Field(
        default=CredentialProvider.DEVELOPMENT_ENV,
        alias="GITHUB_CREDENTIAL_PROVIDER",
    )
    github_webhook_secret: SecretStr | None = Field(default=None, alias="GITHUB_WEBHOOK_SECRET")
    notification_provider: NotificationProvider = Field(
        default=NotificationProvider.DISABLED, alias="NOTIFICATION_PROVIDER"
    )
    cloudflare_email_account_id: str | None = Field(
        default=None, alias="CLOUDFLARE_EMAIL_ACCOUNT_ID"
    )
    cloudflare_email_api_token: SecretStr | None = Field(
        default=None, alias="CLOUDFLARE_EMAIL_API_TOKEN"
    )
    approval_email_from: str | None = Field(default=None, alias="APPROVAL_EMAIL_FROM")
    approval_email_to: str | None = Field(default=None, alias="APPROVAL_EMAIL_TO")
    app_base_url: str = Field(default="http://localhost:3000", alias="APP_BASE_URL")
    public_api_base_url: str | None = Field(default=None, alias="PUBLIC_API_BASE_URL")
    production_runner_enabled: bool = Field(default=False, alias="PRODUCTION_RUNNER_ENABLED")
    fly_api_token: SecretStr | None = Field(default=None, alias="FLY_API_TOKEN")
    fly_runner_app: str | None = Field(default=None, alias="FLY_RUNNER_APP")
    fly_runner_region: str | None = Field(default=None, alias="FLY_RUNNER_REGION")
    fly_runner_image_digest: str | None = Field(default=None, alias="FLY_RUNNER_IMAGE_DIGEST")
    runner_capability_secret: SecretStr | None = Field(
        default=None, alias="RUNNER_CAPABILITY_SECRET"
    )
    runner_daily_budget_usd: float = Field(default=1.0, alias="RUNNER_DAILY_BUDGET_USD", gt=0)
    runner_monthly_budget_usd: float = Field(default=10.0, alias="RUNNER_MONTHLY_BUDGET_USD", gt=0)

    @model_validator(mode="after")
    def validate_runtime_boundaries(self) -> Settings:
        normalize_database_url(self.database_url, self.app_env)
        if self.notification_provider is NotificationProvider.CLOUDFLARE_EMAIL:
            email_values = {
                "CLOUDFLARE_EMAIL_ACCOUNT_ID": self.cloudflare_email_account_id,
                "CLOUDFLARE_EMAIL_API_TOKEN": self.cloudflare_email_api_token,
                "APPROVAL_EMAIL_FROM": self.approval_email_from,
                "APPROVAL_EMAIL_TO": self.approval_email_to,
            }
            missing_email = [name for name, value in email_values.items() if value is None]
            if missing_email:
                raise ValueError(
                    "Cloudflare email configuration is incomplete: "
                    f"{', '.join(sorted(missing_email))}"
                )
        if self.app_env is AppEnvironment.DEVELOPMENT:
            if self.artifact_storage_provider is not ArtifactProvider.FILESYSTEM:
                raise ValueError("R2 remains deferred; development must use filesystem storage")
            if not self.artifact_local_root:
                raise ValueError("ARTIFACT_LOCAL_ROOT is required for development")
            return self

        if self.artifact_storage_provider is not ArtifactProvider.R2:
            raise ValueError("Local filesystem artifact storage is forbidden outside development")
        required_r2 = {
            "R2_ACCOUNT_ID": self.r2_account_id,
            "R2_BUCKET": self.r2_bucket,
            "R2_ACCESS_KEY_ID": self.r2_access_key_id,
            "R2_SECRET_ACCESS_KEY": self.r2_secret_access_key,
        }
        missing = [name for name, value in required_r2.items() if value is None]
        if missing:
            raise ValueError(f"R2 configuration is incomplete: {', '.join(sorted(missing))}")
        if (
            self.github_user_access_token is not None
            and self.github_credential_provider is not CredentialProvider.FLY_SECRET
        ):
            raise ValueError("Production GitHub user tokens must be injected from a Fly secret")
        if self.production_runner_enabled:
            runner_values = {
                "PUBLIC_API_BASE_URL": self.public_api_base_url,
                "FLY_API_TOKEN": self.fly_api_token,
                "FLY_RUNNER_APP": self.fly_runner_app,
                "FLY_RUNNER_REGION": self.fly_runner_region,
                "FLY_RUNNER_IMAGE_DIGEST": self.fly_runner_image_digest,
                "RUNNER_CAPABILITY_SECRET": self.runner_capability_secret,
            }
            missing_runner = [name for name, value in runner_values.items() if value is None]
            if missing_runner:
                raise ValueError(
                    "Production runner configuration is incomplete: "
                    f"{', '.join(sorted(missing_runner))}"
                )
            if self.public_api_base_url and not self.public_api_base_url.startswith("https://"):
                raise ValueError("PUBLIC_API_BASE_URL must use HTTPS")
            if self.fly_runner_image_digest and "@sha256:" not in self.fly_runner_image_digest:
                raise ValueError("FLY_RUNNER_IMAGE_DIGEST must pin an immutable sha256 digest")
        return self

    def sqlalchemy_url(self) -> URL:
        return normalize_database_url(self.database_url, self.app_env)


@lru_cache
def get_settings() -> Settings:
    return Settings()
