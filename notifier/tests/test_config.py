import pytest
from pydantic import ValidationError

from notifier.config import NotifierSettings, get_notifier_settings

URL = "amqp://shop:s3cret-pass@broker:5672/"


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("RABBITMQ_URL", raising=False)


def test_url_is_read_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RABBITMQ_URL", URL)

    settings = NotifierSettings(_env_file=None)  # type: ignore[call-arg]

    assert settings.rabbitmq_url.get_secret_value() == URL


def test_url_is_not_shown_in_repr_or_str(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RABBITMQ_URL", URL)

    settings = NotifierSettings(_env_file=None)  # type: ignore[call-arg]

    for text in (repr(settings), str(settings), repr(settings.rabbitmq_url)):
        assert "s3cret-pass" not in text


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
    monkeypatch.setenv("SOMETHING_ELSE", "value")

    NotifierSettings(_env_file=None)  # type: ignore[call-arg]


def test_get_settings_reads_the_environment_once(monkeypatch: pytest.MonkeyPatch) -> None:
    get_notifier_settings.cache_clear()
    monkeypatch.setenv("RABBITMQ_URL", URL)

    try:
        assert get_notifier_settings() is get_notifier_settings()  # cached: the same object
    finally:
        get_notifier_settings.cache_clear()
