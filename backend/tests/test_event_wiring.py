"""create_app connects POST /leads to the notifier through the bus (no database needed)."""

import asyncio
from typing import TYPE_CHECKING

import httpx
import pytest
from pydantic import SecretStr

from app.api.dependencies import get_lead_repository, get_unit_of_work
from app.core.config import Settings
from app.domain.event import LeadCreated
from app.domain.repository.unit_of_work import UnitOfWork
from app.main import create_app
from tests.test_create_lead import FakeLeadRepository, FakeUnitOfWork

if TYPE_CHECKING:
    from app.infrastructure.event_bus import EventBus


class FakeNotifier:
    def __init__(self) -> None:
        self.notified: list[LeadCreated] = []
        self.arrived = asyncio.Event()

    async def notify(self, lead: LeadCreated) -> None:
        self.notified.append(lead)
        self.arrived.set()


async def test_post_leads_reaches_the_notifier(monkeypatch: pytest.MonkeyPatch) -> None:
    notifier = FakeNotifier()
    monkeypatch.setattr("app.main.build_notifier", lambda settings: notifier)
    settings = Settings(
        database_url="postgresql+asyncpg://unused/unused_test",
        shop_currency="RUB",
        phone_default_country_code="996",
        jwt_secret=SecretStr("x" * 32),
    )
    app = create_app(settings)
    bus: EventBus = app.state.bus

    class PublishingUnitOfWork(FakeUnitOfWork):
        """Fake that publishes like the real one does: after commit."""

        def __init__(self) -> None:
            super().__init__([])

        async def commit(self) -> None:
            await super().commit()
            for event in self.added_events:
                await bus.publish(event)

    def get_uow() -> UnitOfWork:
        return PublishingUnitOfWork()

    app.dependency_overrides[get_lead_repository] = lambda: FakeLeadRepository([])
    app.dependency_overrides[get_unit_of_work] = get_uow
    transport = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/leads", json={"name": "Анна", "phone": "+996555123456"})

    assert response.status_code == 201
    await asyncio.wait_for(notifier.arrived.wait(), timeout=1)  # runs in a background task
    assert [event.lead_id for event in notifier.notified] == [response.json()["id"]]
