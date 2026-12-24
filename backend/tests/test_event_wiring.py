"""create_app wires POST /leads through the bus, and sends no notifications itself.

The notifications belong to the notifier service (it reads the events from the broker), so the
core must not subscribe to LeadCreated: the owner would get two messages. No database needed.
"""

from typing import TYPE_CHECKING

import httpx
import pytest
from pydantic import SecretStr

from app.api.dependencies import get_lead_repository, get_unit_of_work
from app.core.config import Settings
from app.domain.repository.unit_of_work import UnitOfWork
from app.main import create_app
from tests.test_create_lead import FakeLeadRepository, FakeUnitOfWork

if TYPE_CHECKING:
    from app.infrastructure.event_bus import EventBus


async def test_post_leads(monkeypatch: pytest.MonkeyPatch) -> None:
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


def test_the_core_does_not_subscribe_to_lead_created() -> None:
    settings = Settings(
        database_url="postgresql+asyncpg://unused/unused_test",
        shop_currency="RUB",
        phone_default_country_code="996",
        jwt_secret=SecretStr("x" * 32),
    )

    bus: EventBus = create_app(settings).state.bus

    # no handler at all: the only consumer of the event is the notifier service
    assert bus._handlers == {}
