"""The outbox rows are written in the same transaction as the lead."""

from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.event import DomainEvent
from app.domain.lead import NewLead
from app.infrastructure.events.serialization import SerializedEvent
from app.infrastructure.persistence.model.lead import LeadModel
from app.infrastructure.persistence.model.outbox import OutboxEventModel
from app.infrastructure.persistence.repositories.lead_repo import SqlLeadRepository
from app.infrastructure.persistence.repositories.unit_of_work_repo import SqlUnitOfWork
from tests.helpers import make_lead_created


async def count(session: AsyncSession, model: type[LeadModel] | type[OutboxEventModel]) -> int:
    return (await session.execute(select(func.count()).select_from(model))).scalar_one()


async def test_post_leads_writes_exactly_one_outbox_row(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    response = await client.post(
        "/leads", json={"name": "Анна", "phone": "+996555123456", "budget": "7500.50"}
    )

    assert response.status_code == 201
    (row,) = (await session.execute(select(OutboxEventModel))).scalars().all()
    assert row.type == "lead.created"
    assert row.version == 1
    assert row.payload["lead_id"] == response.json()["id"]
    assert row.payload["budget"] == "7500.50"
    assert row.published_at is None  # the relay has not sent it yet
    assert row.attempts == 0
    assert row.occurred_at is not None  # set by the database


async def test_invalid_lead_writes_no_outbox_row(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    response = await client.post("/leads", json={"name": "Анна"})  # no phone

    assert response.status_code == 422
    assert await count(session, OutboxEventModel) == 0


async def test_lead_is_not_saved_if_the_outbox_row_cannot_be_written(
    api_app: FastAPI, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The guarantee of the pattern: the lead and its event are saved together or not at all."""

    def broken_serialize(event: DomainEvent) -> SerializedEvent:
        raise RuntimeError("the payload cannot be built")

    monkeypatch.setattr("app.infrastructure.persistence.outbox.serialize", broken_serialize)
    uow = SqlUnitOfWork(session, api_app.state.bus)
    lead = await SqlLeadRepository(session).add(NewLead(name="Анна", phone="+996555123456"))
    uow.add_event(make_lead_created(lead_id=lead.id))

    with pytest.raises(RuntimeError):
        await uow.commit()
    await session.rollback()  # in production the request ends without a commit

    assert await count(session, LeadModel) == 0
    assert await count(session, OutboxEventModel) == 0


async def test_outbox_row_gets_the_request_id(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    request_id = uuid4()

    response = await client.post(
        "/leads",
        json={"name": "Анна", "phone": "+996555123456"},
        headers={"X-Request-ID": str(request_id)},
    )

    assert response.headers["X-Request-ID"] == str(request_id)
    (row,) = (await session.execute(select(OutboxEventModel))).scalars().all()
    assert row.correlation_id == request_id
