from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env.local", env_ignore_empty=True, extra="ignore")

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


class NotifierSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env.local", env_ignore_empty=True, extra="ignore")

    rabbitmq_url: SecretStr


@lru_cache
def get_notifier_settings() -> NotifierSettings:
    return NotifierSettings()  # type: ignore[call-arg]


@lru_cache
def get_settings() -> Settings:
    return Settings()
