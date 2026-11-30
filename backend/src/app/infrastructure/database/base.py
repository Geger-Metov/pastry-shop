from datetime import datetime
from decimal import Decimal
from typing import Annotated

from sqlalchemy import BigInteger, DateTime, Identity, MetaData, Numeric, func, text
from sqlalchemy.orm import DeclarativeBase, mapped_column

# Constraint and index names are generated from templates, so migrations are
# deterministic. column_0_N means ALL columns of the constraint (matters for composite ones).
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_N_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_N_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

# --- Reusable column types -----------------------------------------------------
# Nullability comes from the annotation: Mapped[X] -> NOT NULL, Mapped[X | None] -> NULL.

# primary key: bigint GENERATED ALWAYS AS IDENTITY
BigIntPk = Annotated[int, mapped_column(BigInteger, Identity(always=True), primary_key=True)]
# foreign keys to BigIntPk must be bigint, not integer
BigInt = Annotated[int, mapped_column(BigInteger)]

# money: numeric(10, 2); Python type is Decimal
Amount = Annotated[Decimal, mapped_column(Numeric(10, 2))]

CreatedAt = Annotated[datetime, mapped_column(server_default=func.now())]
UpdatedAt = Annotated[datetime, mapped_column(server_default=func.now(), onupdate=func.now())]

SortOrder = Annotated[int, mapped_column(server_default=text("0"))]
IsActive = Annotated[bool, mapped_column(server_default=text("true"))]


class Base(DeclarativeBase):
    """Shared declarative base for all SQLAlchemy models in the project."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)

    # any Mapped[datetime] is timestamptz (the schema uses timestamptz everywhere)
    type_annotation_map = {datetime: DateTime(timezone=True)}  # noqa: RUF012

    # after INSERT/UPDATE, values set by the database (created_at, updated_at)
    # are returned via RETURNING, not lazily - otherwise async raises MissingGreenlet
    __mapper_args__ = {"eager_defaults": True}  # noqa: RUF012
