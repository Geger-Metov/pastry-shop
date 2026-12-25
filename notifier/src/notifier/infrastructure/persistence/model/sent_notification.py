from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, Text
from sqlalchemy.orm import Mapped, mapped_column

from notifier.infrastructure.database.base import Base


class SentNotification(Base):
    __tablename__ = "sent_notification"

    event_id: Mapped[UUID] = mapped_column(primary_key=True)
    channel: Mapped[str] = mapped_column(Text, primary_key=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
