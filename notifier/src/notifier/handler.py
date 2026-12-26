import logging

from notifier.events import EventEnvelope
from notifier.infrastructure.persistence.repositories.sent_notification_repo import (
    SentNotificationRepository,
)
from notifier.notification.errors import DeliveryFailedError, NotificationError
from notifier.notification.port import Channel

logger = logging.getLogger(__name__)


class NotifyLeadCreated:
    def __init__(self, channels: list[Channel], repository: SentNotificationRepository) -> None:
        self._channels = channels
        self._repo = repository

    async def handle(self, event: EventEnvelope) -> None:
        sent_channels = await self._repo.sent_channels(event.id)
        pending_channels = [ch for ch in self._channels if ch.name not in sent_channels]

        if not pending_channels:
            logger.info("duplicate, skipped: %s", event.id)
            return

        failed_channels: list[str] = []
        for channel in pending_channels:
            try:
                await channel.notify(event.data)
            except NotificationError as error:
                logger.warning("event %s: %s", event.id, error)  # the adapters made this text safe
                failed_channels.append(channel.name)
            except Exception as error:
                # an unexpected error: its text is not under our control, so log only the type
                logger.warning(
                    "event %s: channel %s failed (%s)", event.id, channel.name, type(error).__name__
                )
                failed_channels.append(channel.name)
            else:
                # at once, so that a failure of the next channel cannot make us forget this one
                await self._repo.mark_sent(event.id, channel.name)

        if failed_channels:
            raise DeliveryFailedError(
                f"event {event.id}: failed channels: {', '.join(failed_channels)}"
            )
