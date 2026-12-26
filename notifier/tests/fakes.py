"""Test doubles for the handler: channels that record their calls, and a repository in memory."""

from uuid import UUID

from notifier.events import LeadCreatedData


class RecordingChannel:
    """A channel that remembers the leads it was given, and can be told to fail."""

    def __init__(self, name: str = "test", error: Exception | None = None) -> None:
        self.name = name
        self.error = error
        self.leads: list[LeadCreatedData] = []

    async def notify(self, lead: LeadCreatedData) -> None:
        self.leads.append(lead)
        if self.error is not None:
            raise self.error


class InMemorySentNotifications:
    """Keeps (event id, channel name) pairs in a set, like the table `sent_notification`."""

    def __init__(self) -> None:
        self.rows: set[tuple[UUID, str]] = set()
        self.error: Exception | None = None  # set it to make the database "fail"

    async def sent_channels(self, event_id: UUID) -> set[str]:
        return {channel for event, channel in self.rows if event == event_id}

    async def mark_sent(self, event_id: UUID, channel: str) -> None:
        if self.error is not None:
            raise self.error
        self.rows.add((event_id, channel))
