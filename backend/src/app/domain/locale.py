from typing import Final, Literal

Locale = Literal["ru", "en", "fr"]

SUPPORTED_LOCALES: Final[tuple[Locale, ...]] = ("ru", "en", "fr")
DEFAULT_LOCALE: Final[Locale] = "ru"


def parse_locale(value: str) -> Locale:
    """String from the database or request -> Locale. ValueError if the locale is not supported."""

    for locale in SUPPORTED_LOCALES:
        if locale == value:
            return locale
    raise ValueError(f"Unsupported locale: {value!r}")
