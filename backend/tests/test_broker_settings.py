import pytest
from pydantic import ValidationError

from app.core.config import BrokerSettings

URL = "amqp://shop:s3cret-pass@broker:5672/"


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("RABBITMQ_URL", raising=False)


def test_url_is_read_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RABBITMQ_URL", URL)

    settings = BrokerSettings(_env_file=None)  # type: ignore[call-arg]

    assert settings.rabbitmq_url.get_secret_value() == URL


def test_url_is_not_shown_in_repr_or_str(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RABBITMQ_URL", URL)

    settings = BrokerSettings(_env_file=None)  # type: ignore[call-arg]

    for text in (repr(settings), str(settings), repr(settings.rabbitmq_url)):
        assert "s3cret-pass" not in text


def test_url_is_required() -> None:
    with pytest.raises(ValidationError, match="rabbitmq_url"):
        BrokerSettings(_env_file=None)  # type: ignore[call-arg]


def test_empty_url_is_treated_as_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RABBITMQ_URL", "")

    with pytest.raises(ValidationError, match="rabbitmq_url"):
        BrokerSettings(_env_file=None)  # type: ignore[call-arg]
