import re
from typing import Final

E164_REGEX: Final = r"^\+[1-9][0-9]{7,14}$"
_E164: Final = re.compile(E164_REGEX)


def is_valid_phone(value: str) -> bool:
    """Phone in E.164 format, as required by the DB CHECK: +996555123456."""
    return _E164.fullmatch(value) is not None


# National trunk prefix dialed before the number within the country.
# Defaults to "0" (Kyrgyzstan, France...). Russia and Kazakhstan (code 7) use "8".
_TRUNK_PREFIXES: Final = {"7": "8"}

# Length of the national part of the number (without country code and trunk prefix) for known
# countries. Needed to tell "7771234567" (a Kazakh number without code) from "7" + number.
_NATIONAL_LENGTH: Final = {"7": 10, "996": 9, "33": 9}


def _has_country_code(digits: str, country_code: str) -> bool:
    if not digits.startswith(country_code):
        return False
    national = _NATIONAL_LENGTH.get(country_code)
    if national is not None:
        return len(digits) == len(country_code) + national
    return len(digits) > len(country_code) + 7  # unknown country: rough estimate


def normalize_phone(raw: str, default_country_code: str | None = None) -> str:
    """Normalizes user input to E.164.

    A number starting with "+" or "00" is treated as international and taken as is. National
    input requires default_country_code (digits without "+", e.g. "996" or "33"; the value
    comes from shop settings): the trunk prefix ("0", or "8" for code 7) is dropped
    and the country code is added. Raises ValueError if the number cannot be parsed.

    This is a heuristic without a per-country number length table. To support many countries
    and verify that a number exists, use the `phonenumbers` library.
    """
    stripped = raw.strip()
    digits = re.sub(r"\D", "", raw)
    if stripped.startswith("+"):
        candidate = f"+{digits}"
    elif stripped.startswith("00"):
        candidate = f"+{digits.removeprefix('00')}"
    elif default_country_code is None:
        raise ValueError(f"Number has no country code, specify it with '+': {raw!r}")
    else:
        trunk = _TRUNK_PREFIXES.get(default_country_code, "0")
        if digits.startswith(trunk):
            candidate = f"+{default_country_code}{digits.removeprefix(trunk)}"
        elif _has_country_code(digits, default_country_code):
            candidate = f"+{digits}"  # "996555123456" - country code already present
        else:
            candidate = f"+{default_country_code}{digits}"

    if not is_valid_phone(candidate):
        raise ValueError(f"Invalid phone number: {raw!r}")
    return candidate
