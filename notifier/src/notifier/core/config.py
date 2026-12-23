from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class NotifierSettings(BaseSettings):
    """Everything the notifier reads from the environment."""

    model_config = SettingsConfigDict(env_file=".env.local", env_ignore_empty=True, extra="ignore")

    # amqp://USER:PASSWORD@localhost:5672/
    rabbitmq_url: SecretStr

    # postgresql+asyncpg://user:password@localhost:5432/dbname
    database_url: SecretStr

    # Telegram channel. Enabled when both values are set.
    telegram_bot_token: SecretStr | None = None
    telegram_chat_id: str | None = None

    # E-mail channel (SMTP). Enabled when smtp_user and smtp_password are set.
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: SecretStr | None = None
    # Sender and recipients. If not set, the e-mail is sent from smtp_user to itself.
    mail_from: str | None = None
    # Several recipients, separated by commas
    mail_to: str | None = None


@lru_cache
def get_settings() -> NotifierSettings:
    return NotifierSettings()  # type: ignore[call-arg]
