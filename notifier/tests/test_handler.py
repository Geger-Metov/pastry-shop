"""NotifyLeadCreated: which channels are called, what is remembered, what is raised.

No broker and no database: the channels and the repository are fakes (tests/fakes.py).
"""

import logging

import pytest

from notifier.handler import NotifyLeadCreated
from notifier.notification.errors import DeliveryFailedError, NotificationError
from tests.fakes import InMemorySentNotifications, RecordingChannel
from tests.helpers import EXAMPLE_EVENT_ID, make_envelope


def make_handler(
    *channels: RecordingChannel, repository: InMemorySentNotifications | None = None
) -> tuple[NotifyLeadCreated, InMemorySentNotifications]:
    repository = repository or InMemorySentNotifications()
    return NotifyLeadCreated(list(channels), repository), repository


async def test_every_channel_is_called_and_remembered() -> None:
    telegram, email = RecordingChannel("telegram"), RecordingChannel("email")
    handler, repository = make_handler(telegram, email)

    await handler.handle(make_envelope())

    assert [lead.lead_id for lead in telegram.leads] == [7]
    assert [lead.lead_id for lead in email.leads] == [7]
    assert repository.rows == {(EXAMPLE_EVENT_ID, "telegram"), (EXAMPLE_EVENT_ID, "email")}


async def test_a_duplicate_event_sends_nothing() -> None:
    telegram = RecordingChannel("telegram")
    handler, _ = make_handler(telegram)

    await handler.handle(make_envelope())
    await handler.handle(make_envelope())  # the same event id again

    assert len(telegram.leads) == 1


async def test_a_different_event_is_not_taken_for_a_duplicate() -> None:
    telegram = RecordingChannel("telegram")
    handler, _ = make_handler(telegram)

    await handler.handle(make_envelope())
    await handler.handle(make_envelope(id="11111111-2222-4333-8444-555555555555"))

    assert len(telegram.leads) == 2


async def test_a_failed_channel_raises_and_the_good_channel_is_remembered() -> None:
    telegram = RecordingChannel("telegram")
    email = RecordingChannel("email", error=NotificationError("email: boom"))
    handler, repository = make_handler(telegram, email)

    with pytest.raises(DeliveryFailedError):
        await handler.handle(make_envelope())

    assert repository.rows == {(EXAMPLE_EVENT_ID, "telegram")}  # only what really worked


async def test_a_failed_channel_does_not_stop_the_next_one() -> None:
    telegram = RecordingChannel("telegram", error=NotificationError("telegram: HTTP 500"))
    email = RecordingChannel("email")
    handler, repository = make_handler(telegram, email)

    with pytest.raises(DeliveryFailedError):
        await handler.handle(make_envelope())

    assert len(email.leads) == 1
    assert repository.rows == {(EXAMPLE_EVENT_ID, "email")}


async def test_the_retry_calls_only_the_channel_that_failed() -> None:
    telegram = RecordingChannel("telegram")
    email = RecordingChannel("email", error=NotificationError("email: boom"))
    handler, repository = make_handler(telegram, email)
    with pytest.raises(DeliveryFailedError):
        await handler.handle(make_envelope())

    email.error = None  # the mail server is back
    await handler.handle(make_envelope())  # the broker delivers the same event again

    assert len(telegram.leads) == 1  # NOT sent a second time
    assert len(email.leads) == 2
    assert repository.rows == {(EXAMPLE_EVENT_ID, "telegram"), (EXAMPLE_EVENT_ID, "email")}


async def test_the_error_names_the_event_and_the_channels_but_no_personal_data() -> None:
    telegram = RecordingChannel("telegram", error=NotificationError("telegram: HTTP 500"))
    email = RecordingChannel("email", error=RuntimeError("email: boom"))
    handler, _ = make_handler(telegram, email)

    with pytest.raises(DeliveryFailedError) as error:
        await handler.handle(make_envelope())

    text = str(error.value)
    assert str(EXAMPLE_EVENT_ID) in text
    assert "telegram" in text
    assert "email" in text
    assert "Анна" not in text
    assert "+996555123456" not in text


async def test_an_unexpected_error_text_is_not_logged(caplog: pytest.LogCaptureFixture) -> None:
    # the text of an unknown error can contain a URL with a token: only its type may be logged
    channel = RecordingChannel(
        "telegram", error=RuntimeError("https://api.telegram.org/bot123:SECRET")
    )
    handler, _ = make_handler(channel)

    with caplog.at_level(logging.INFO), pytest.raises(DeliveryFailedError) as error:
        await handler.handle(make_envelope())

    assert "RuntimeError" in caplog.text
    assert "SECRET" not in caplog.text
    assert "SECRET" not in str(error.value)


async def test_the_text_of_a_notification_error_is_logged(
    caplog: pytest.LogCaptureFixture,
) -> None:
    # the adapters promise that this text is safe, and it is what helps to find the problem
    channel = RecordingChannel("telegram", error=NotificationError("telegram: HTTP 401"))
    handler, _ = make_handler(channel)

    with caplog.at_level(logging.INFO), pytest.raises(DeliveryFailedError):
        await handler.handle(make_envelope())

    assert "telegram: HTTP 401" in caplog.text


async def test_a_database_error_is_not_hidden() -> None:
    # the message was sent but not remembered: raise, so that the event is not silently lost
    repository = InMemorySentNotifications()
    repository.error = ConnectionError("database is down")
    handler, _ = make_handler(RecordingChannel("telegram"), repository=repository)

    with pytest.raises(ConnectionError):
        await handler.handle(make_envelope())
