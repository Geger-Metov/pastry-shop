from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class NotifierSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env.local", env_ignore_empty=True, extra="ignore")

    rabbitmq_url: SecretStr


@lru_cache
def get_settings() -> NotifierSettings:
    return NotifierSettings()  # type: ignore[call-arg]
