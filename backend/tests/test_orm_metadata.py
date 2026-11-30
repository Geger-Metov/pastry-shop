"""ORM metadata checks without a database connection: catch classic model mistakes."""

from enum import StrEnum

import pytest
from sqlalchemy import BigInteger, CheckConstraint, DateTime, Enum, Table

import app.infrastructure.persistence.model  # noqa: F401  (registers the models)
from app.infrastructure.database.base import Base

TABLES = sorted(Base.metadata.tables.values(), key=lambda t: t.name)


def test_all_tables_registered() -> None:
    assert len(TABLES) == 21


@pytest.mark.parametrize("table", TABLES, ids=lambda t: t.name)
def test_table_has_primary_key(table: Table) -> None:
    assert table.primary_key.columns


@pytest.mark.parametrize("table", TABLES, ids=lambda t: t.name)
def test_foreign_key_type_matches_referenced_column(table: Table) -> None:
    """An integer foreign key to a bigint primary key is a typical Mapped[int] mistake."""
    for fk in table.foreign_keys:
        assert type(fk.parent.type) is type(fk.column.type), f"{table.name}.{fk.parent.name}"
        if isinstance(fk.column.type, BigInteger):
            assert isinstance(fk.parent.type, BigInteger)


@pytest.mark.parametrize("table", TABLES, ids=lambda t: t.name)
def test_datetime_columns_are_timestamptz(table: Table) -> None:
    for column in table.columns:
        if isinstance(column.type, DateTime):
            assert column.type.timezone, f"{table.name}.{column.name}"


@pytest.mark.parametrize("table", TABLES, ids=lambda t: t.name)
def test_column_names_are_snake_case(table: Table) -> None:
    for column in table.columns:
        assert column.name == column.name.lower(), f"{table.name}.{column.name}"


@pytest.mark.parametrize("table", TABLES, ids=lambda t: t.name)
def test_enum_columns_store_values_not_names(table: Table) -> None:
    """By default SQLAlchemy stores enum member names (NEW), but the CHECK expects values (new)."""
    for column in table.columns:
        if not isinstance(column.type, Enum):
            continue
        enum_cls = column.type.enum_class
        assert enum_cls is not None
        assert issubclass(enum_cls, StrEnum)
        assert column.type.enums == [member.value for member in enum_cls], (
            f"{table.name}.{column.name}"
        )


@pytest.mark.parametrize("table", TABLES, ids=lambda t: t.name)
def test_enum_columns_have_exactly_one_explicit_check(table: Table) -> None:
    """Enum must not create its own CHECK: Alembic renders it twice."""
    check_names = [c.name for c in table.constraints if isinstance(c, CheckConstraint)]
    assert len(check_names) == len(set(check_names)), f"duplicate CHECK names in {table.name}"
    for column in table.columns:
        if isinstance(column.type, Enum):
            assert column.type.create_constraint is False, f"{table.name}.{column.name}"
            # the naming convention has already turned "status" into "ck_<table>_status"
            expected = f"ck_{table.name}_{column.name}"
            assert check_names.count(expected) == 1, f"{table.name}.{column.name}"
