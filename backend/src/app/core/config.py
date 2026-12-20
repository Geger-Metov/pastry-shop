from functools import lru_cache

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    """Database connection only. Used by Alembic and the migrate container (no shop settings)."""

    # env_ignore_empty: an empty variable (FOO=) is treated as unset, not as an empty string
    model_config = SettingsConfigDict(env_file=".env.local", env_ignore_empty=True, extra="ignore")

    # postgresql+asyncpg://user:password@localhost:5432/dbname
    database_url: str


class BrokerSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env.local", env_ignore_empty=True, extra="ignore")

    rabbitmq_url: SecretStr


class Settings(DatabaseSettings):
    """Application settings. Values come from environment variables."""

    # Shop currency (ISO 4217) and country code for national phone numbers.
    # Not hardcoded anywhere: switching the UI language does not affect them.
    shop_currency: str
    phone_default_country_code: str | None = None
    cors_origins: list[str] = []

    # Session signing key. Required, at least 32 characters
    jwt_secret: SecretStr
    # Login session lifetime in minutes
    session_ttl_minutes: int = 480
    # HTTPS-only cookie; set to false for local work over http
    cookie_secure: bool = True

    @field_validator("jwt_secret")
    @classmethod
    def _secret_is_long_enough(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value()) < 32:
            raise ValueError("jwt_secret must be at least 32 characters")
        return value

    # Lead notifications via Telegram. If not set, leads are only saved to the database
    telegram_bot_token: str | None = None
    telegram_chat_id: str | None = None

    # Lead notifications by email (SMTP). Enabled when smtp_user and smtp_password are set.
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    # Sender and recipients. If not set, the email is sent from smtp_user to itself.
    mail_from: str | None = None
    # Multiple recipients separated by commas
    mail_to: str | None = None


@lru_cache
def get_database_settings() -> DatabaseSettings:
    return DatabaseSettings()  # type: ignore[call-arg]


@lru_cache
def get_broker_settings() -> BrokerSettings:
    return BrokerSettings()  # type: ignore[call-arg]


@lru_cache
def get_settings() -> Settings:
    # database_url and shop_currency are loaded from the environment / .env.local
    # at runtime; mypy only sees them as required __init__ arguments.
    return Settings()  # type: ignore[call-arg]
