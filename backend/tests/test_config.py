import pytest

from app.core.config import DatabaseSettings, Settings

DATABASE_URL = "postgresql+asyncpg://user:pass@db:5432/shop"


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (
        "DATABASE_URL",
        "SHOP_CURRENCY",
        "PHONE_DEFAULT_COUNTRY_CODE",
        "SMTP_USER",
        "JWT_SECRET",
    ):
        monkeypatch.delenv(name, raising=False)


def test_database_settings_need_only_database_url(monkeypatch: pytest.MonkeyPatch) -> None:
    # this is the environment the migrate container sees: no currency there
    monkeypatch.setenv("DATABASE_URL", DATABASE_URL)

    settings = DatabaseSettings(_env_file=None)  # type: ignore[call-arg]

    assert settings.database_url == DATABASE_URL


def test_full_settings_still_require_shop_currency(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", DATABASE_URL)

    with pytest.raises(ValueError, match="shop_currency"):
        Settings(_env_file=None)  # type: ignore[call-arg]


def test_empty_jwt_secret_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", DATABASE_URL)
    monkeypatch.setenv("SHOP_CURRENCY", "RUB")
    monkeypatch.setenv("JWT_SECRET", "")

    with pytest.raises(ValueError, match="jwt_secret"):
        Settings(_env_file=None)  # type: ignore[call-arg]


def test_empty_variables_are_treated_as_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    # compose passes empty strings for optional variables: `FOO: ${FOO:-}`
    monkeypatch.setenv("DATABASE_URL", DATABASE_URL)
    monkeypatch.setenv("SHOP_CURRENCY", "RUB")
    monkeypatch.setenv("PHONE_DEFAULT_COUNTRY_CODE", "")
    monkeypatch.setenv("SMTP_USER", "")
    monkeypatch.setenv("JWT_SECRET", "x" * 32)

    settings = Settings(_env_file=None)  # type: ignore[call-arg]

    assert settings.phone_default_country_code is None
    assert settings.smtp_user is None
