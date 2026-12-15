import logging

import pytest

from app.domain.event import LeadCreated
from app.infrastructure.event_bus import EventBus
from tests.helpers import make_lead_created


class Recorder:
    def __init__(self) -> None:
        self.received: list[LeadCreated] = []

    async def handle(self, event: LeadCreated) -> None:
        self.received.append(event)


async def broken_handler(event: LeadCreated) -> None:
    raise RuntimeError("handler is down")


async def test_handler_receives_the_event() -> None:
    bus = EventBus()
    recorder = Recorder()
    bus.subscribe(LeadCreated, recorder.handle)
    event = make_lead_created()

    await bus.publish(event)

    assert recorder.received == [event]


async def test_event_without_subscribers_does_nothing() -> None:
    await EventBus().publish(make_lead_created())  # must not raise


async def test_every_subscriber_gets_the_event() -> None:
    bus = EventBus()
    first, second = Recorder(), Recorder()
    bus.subscribe(LeadCreated, first.handle)
    bus.subscribe(LeadCreated, second.handle)

    await bus.publish(make_lead_created())

    assert len(first.received) == 1
    assert len(second.received) == 1


async def test_failing_handler_does_not_stop_the_next_one() -> None:
    bus = EventBus()
    recorder = Recorder()
    bus.subscribe(LeadCreated, broken_handler)
    bus.subscribe(LeadCreated, recorder.handle)

    await bus.publish(make_lead_created())  # must not raise

    assert len(recorder.received) == 1


async def test_failure_is_logged_without_personal_data(
    caplog: pytest.LogCaptureFixture,
) -> None:
    bus = EventBus()
    bus.subscribe(LeadCreated, broken_handler)

    with caplog.at_level(logging.ERROR):
        await bus.publish(make_lead_created(name="Secret Name", phone="+996555000111"))

    assert "broken_handler" in caplog.text
    assert "LeadCreated" in caplog.text
    assert "Secret Name" not in caplog.text
    assert "+996555000111" not in caplog.text
