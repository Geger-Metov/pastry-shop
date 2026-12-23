import pytest
from pydantic import ValidationError

from notifier.core.config import NotifierSettings, get_settings

URL = "amqp://shop:s3cret-pass@broker:5672/"
DATABASE_URL = "postgresql+asyncpg://notifier:db-s3cret@db:5432/notifier"


CHANNEL_VARIABLES = [
    "RABBITMQ_URL",
    "DATABASE_URL",
    "TELEGRAM_BOT_TOKEN",
    "TELEGRAM_CHAT_ID",
    "SMTP_HOST",
    "SMTP_PORT",
    "SMTP_USER",
    "SMTP_PASSWORD",
    "MAIL_FROM",
    "MAIL_TO",
]


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in CHANNEL_VARIABLES:
        monkeypatch.delenv(name, raising=False)


def test_url_is_read_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RABBITMQ_URL", URL)
    monkeypatch.setenv("DATABASE_URL", DATABASE_URL)

    settings = NotifierSettings(_env_file=None)  # type: ignore[call-arg]

    assert settings.rabbitmq_url.get_secret_value() == URL


def test_url_is_not_shown_in_repr_or_str(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RABBITMQ_URL", URL)
    monkeypatch.setenv("DATABASE_URL", DATABASE_URL)

    settings = NotifierSettings(_env_file=None)  # type: ignore[call-arg]

    for text in (repr(settings), str(settings), repr(settings.rabbitmq_url)):
        assert "s3cret-pass" not in text


def test_database_url_is_read_and_hidden(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RABBITMQ_URL", URL)
    monkeypatch.setenv("DATABASE_URL", DATABASE_URL)

    settings = NotifierSettings(_env_file=None)  # type: ignore[call-arg]

    assert settings.database_url.get_secret_value() == DATABASE_URL
    for text in (repr(settings), str(settings), repr(settings.database_url)):
        assert "db-s3cret" not in text


def test_database_url_is_required(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RABBITMQ_URL", URL)

    with pytest.raises(ValidationError, match="database_url"):
        NotifierSettings(_env_file=None)  # type: ignore[call-arg]


def test_url_is_required() -> None:
    with pytest.raises(ValidationError, match="rabbitmq_url"):
        NotifierSettings(_env_file=None)  # type: ignore[call-arg]


def test_empty_url_is_treated_as_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RABBITMQ_URL", "")

    with pytest.raises(ValidationError, match="rabbitmq_url"):
        NotifierSettings(_env_file=None)  # type: ignore[call-arg]


def test_unknown_variables_are_ignored(monkeypatch: pytest.MonkeyPatch) -> None:
    # the environment of a container holds many variables that are not ours
    monkeypatch.setenv("RABBITMQ_URL", URL)
    monkeypatch.setenv("DATABASE_URL", DATABASE_URL)
    monkeypatch.setenv("SOMETHING_ELSE", "value")

    NotifierSettings(_env_file=None)  # type: ignore[call-arg]


def test_get_settings_reads_the_environment_once(monkeypatch: pytest.MonkeyPatch) -> None:
    get_settings.cache_clear()
    monkeypatch.setenv("RABBITMQ_URL", URL)
    monkeypatch.setenv("DATABASE_URL", DATABASE_URL)

    try:
        assert get_settings() is get_settings()  # cached: the same object
    finally:
        get_settings.cache_clear()


def test_channels_are_off_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RABBITMQ_URL", URL)
    monkeypatch.setenv("DATABASE_URL", DATABASE_URL)

    settings = NotifierSettings(_env_file=None)  # type: ignore[call-arg]

    assert settings.telegram_bot_token is None
    assert settings.telegram_chat_id is None
    assert settings.smtp_user is None
    assert settings.smtp_password is None
    assert settings.smtp_host == "smtp.gmail.com"
    assert settings.smtp_port == 587


def test_channel_settings_are_read_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RABBITMQ_URL", URL)
    monkeypatch.setenv("DATABASE_URL", DATABASE_URL)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:token")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "-100")
    monkeypatch.setenv("SMTP_PORT", "465")
    monkeypatch.setenv("SMTP_PASSWORD", "mail-pass")

    settings = NotifierSettings(_env_file=None)  # type: ignore[call-arg]

    assert settings.telegram_bot_token is not None
    assert settings.telegram_bot_token.get_secret_value() == "123:token"
    assert settings.telegram_chat_id == "-100"
    assert settings.smtp_port == 465
    assert settings.smtp_password is not None
    assert settings.smtp_password.get_secret_value() == "mail-pass"


def test_tokens_and_passwords_are_not_shown_in_repr_or_str(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("RABBITMQ_URL", URL)
    monkeypatch.setenv("DATABASE_URL", DATABASE_URL)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:token-value")
    monkeypatch.setenv("SMTP_PASSWORD", "mail-pass-value")

    settings = NotifierSettings(_env_file=None)  # type: ignore[call-arg]

    for text in (repr(settings), str(settings)):
        assert "token-value" not in text
        assert "mail-pass-value" not in text
