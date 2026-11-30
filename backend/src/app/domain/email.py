import re
from typing import Final

# The raw string (not just the compiled pattern) is also used by the DB CHECK: one shared rule.
EMAIL_REGEX: Final = r"^[^@\s]+@[^@\s]+$"
_EMAIL: Final = re.compile(EMAIL_REGEX)


def is_valid_email(value: str) -> bool:
    """Rough "something@something" format check: real verification is sending an email to it."""
    return _EMAIL.fullmatch(value) is not None
