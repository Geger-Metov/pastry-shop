from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, Index, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database.base import Base, CreatedAt
from app.infrastructure.database.types import JsonValue


class OutboxEventModel(Base):
    """An event written in the SAME transaction as the business change (outbox pattern).

    A separate relay process reads the unsent rows and publishes them to the broker.
    """

    __tablename__ = "outbox_event"

    __table_args__ = (
        CheckConstraint("version > 0", name="version_positive"),
        CheckConstraint("attempts >= 0", name="attempts_non_negative"),
        # the relay only looks at unsent rows, oldest first: a partial index stays small
        Index(
            "ix_outbox_event_unpublished",
            "occurred_at",
            postgresql_where=text("published_at IS NULL"),
        ),
    )

    # the id is created by the application: the same value goes into the message envelope
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    # what happened, "<entity>.<fact>" in the past tense: "lead.created"
    type: Mapped[str] = mapped_column(String(100))
    # the version of the payload shape for this type
    version: Mapped[int]
    # JSON-serializable data (Decimal and date must be converted to strings first)
    payload: Mapped[dict[str, JsonValue]] = mapped_column(JSONB)
    occurred_at: Mapped[CreatedAt]
    # id of the HTTP request that caused the event; NULL if there was no request
    correlation_id: Mapped[UUID | None]
    # NULL until the relay has sent the event to the broker
    published_at: Mapped[datetime | None]
    # how many times the relay tried to publish this row
    attempts: Mapped[int] = mapped_column(server_default=text("0"))
