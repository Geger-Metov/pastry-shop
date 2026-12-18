from typing import TYPE_CHECKING, cast
from uuid import uuid4

import pytest

from app.domain.event import LeadCreated
from app.infrastructure.event_bus import EventBus
from app.infrastructure.persistence.model.outbox import OutboxEventModel
from app.infrastructure.persistence.repositories.unit_of_work_repo import SqlUnitOfWork
from tests.helpers import make_lead_created

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession


class FakeSession:
    """Only what SqlUnitOfWork uses: add() and commit()."""

    def __init__(self, log: list[str], *, fail: bool = False) -> None:
        self._log = log
        self._fail = fail
        self.added: list[object] = []

    def add(self, row: object) -> None:
        self._log.append("add")
        self.added.append(row)

    async def commit(self) -> None:
        self._log.append("commit")
        if self._fail:
            raise RuntimeError("database is down")


def make_uow(
    log: list[str], *, commit_fails: bool = False
) -> tuple[SqlUnitOfWork, list[LeadCreated]]:
    uow, published, _ = make_uow_with_session(log, commit_fails=commit_fails)
    return uow, published


def make_uow_with_session(
    log: list[str], *, commit_fails: bool = False
) -> tuple[SqlUnitOfWork, list[LeadCreated], FakeSession]:
    published: list[LeadCreated] = []

    async def record(event: LeadCreated) -> None:
        log.append("publish")
        published.append(event)

    bus = EventBus()
    bus.subscribe(LeadCreated, record)
    session = FakeSession(log, fail=commit_fails)
    return SqlUnitOfWork(cast("AsyncSession", session), bus), published, session


async def test_events_are_published_after_the_commit() -> None:
    log: list[str] = []
    uow, published = make_uow(log)
    event = make_lead_created()

    uow.add_event(event)
    assert published == []  # add_event only records

    await uow.commit()

    assert log == ["add", "commit", "publish"]  # the outbox row is saved with the commit
    assert published == [event]


async def test_outbox_row_is_added_for_the_event() -> None:
    uow, _, session = make_uow_with_session([])
    uow.add_event(make_lead_created(lead_id=42))

    await uow.commit()

    (row,) = session.added
    assert isinstance(row, OutboxEventModel)
    assert row.type == "lead.created"
    assert row.version == 1
    assert row.payload["lead_id"] == 42


async def test_outbox_row_gets_the_correlation_id() -> None:
    correlation_id = uuid4()
    session = FakeSession([])
    uow = SqlUnitOfWork(cast("AsyncSession", session), EventBus(), correlation_id)
    uow.add_event(make_lead_created())

    await uow.commit()

    (row,) = session.added
    assert isinstance(row, OutboxEventModel)
    assert row.correlation_id == correlation_id


async def test_outbox_row_without_a_correlation_id_has_none() -> None:
    uow, _, session = make_uow_with_session([])
    uow.add_event(make_lead_created())

    await uow.commit()

    (row,) = session.added
    assert isinstance(row, OutboxEventModel)
    assert row.correlation_id is None


async def test_nothing_is_published_if_the_commit_fails() -> None:
    log: list[str] = []
    uow, published = make_uow(log, commit_fails=True)
    uow.add_event(make_lead_created())

    with pytest.raises(RuntimeError):
        await uow.commit()

    assert published == []
    assert log == ["add", "commit"]


async def test_events_are_not_published_twice() -> None:
    uow, published = make_uow([])
    uow.add_event(make_lead_created())

    await uow.commit()
    await uow.commit()

    assert len(published) == 1


async def test_failing_subscriber_does_not_break_the_commit() -> None:
    async def broken(event: LeadCreated) -> None:
        raise RuntimeError("subscriber is down")

    bus = EventBus()
    bus.subscribe(LeadCreated, broken)
    uow = SqlUnitOfWork(cast("AsyncSession", FakeSession([])), bus)
    uow.add_event(make_lead_created())

    await uow.commit()  # the lead is saved, the error is only logged
