from notifier.events import EventEnvelope
from notifier.infrastructure.persistence.repositories.sent_notification_repo import (
    SentNotificationRepository,
)
from notifier.notification.port import Channel


class NotifyLeadCreated:
    def __init__(self, channels: list[Channel], repository: SentNotificationRepository) -> None:
        self._channels = channels
        self._repo = repository

    async def handle(self, event: EventEnvelope) -> None:
        ...
        # sent_channels = self._repo.sent_channels(event.id)
