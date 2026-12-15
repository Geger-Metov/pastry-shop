"""Shared column types and CHECK constraints for models."""

from enum import StrEnum

from sqlalchemy import CheckConstraint, Enum

from app.domain.email import EMAIL_REGEX
from app.domain.phone import E164_REGEX

type JsonValue = str | int | float | bool | list[JsonValue] | dict[str, JsonValue] | None


def str_enum[E: StrEnum](enum_cls: type[E], length: int = 20) -> Enum:
    """A varchar column whose values come from a domain StrEnum. WITHOUT its own CHECK.

    By default SQLAlchemy stores enum member NAMES ("NEW"), not values ("new"),
    so values_callable is required.

    No CHECK is created here on purpose (create_constraint=False): Alembic autogenerate
    renders a type-bound CHECK twice, and the migration fails with "constraint already
    exists". Instead, the CHECK is declared explicitly in __table_args__ via enum_check().
    """
    return Enum(
        enum_cls,
        native_enum=False,
        length=length,
        create_constraint=False,
        validate_strings=True,
        values_callable=lambda members: [member.value for member in members],
    )


def enum_check[E: StrEnum](column: str, enum_cls: type[E]) -> CheckConstraint:
    """CHECK (<column> IN ('a', 'b', ...)) with values from a domain StrEnum."""
    values = ", ".join(f"'{member.value}'" for member in enum_cls)
    return CheckConstraint(f"{column} IN ({values})", name=column)


def phone_check(column: str = "phone") -> CheckConstraint:
    return CheckConstraint(f"{column} ~ '{E164_REGEX}'", name="phone_format")


def email_check(column: str = "email") -> CheckConstraint:
    return CheckConstraint(f"{column} ~ '{EMAIL_REGEX}'", name="email_format")
