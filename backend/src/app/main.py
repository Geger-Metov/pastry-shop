import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.errors import register_exception_handlers
from app.api.middleware import correlation_id_middleware
from app.api.router import api_router
from app.core.config import Settings, get_settings
from app.domain.event import LeadCreated
from app.infrastructure.background import in_background
from app.infrastructure.database.session import create_engine, create_sessionmaker
from app.infrastructure.event_bus import EventBus
from app.infrastructure.notification.factory import build_notifier
from app.use_cases.notify_lead_created import NotifyLeadCreated


def create_app(settings: Settings | None = None) -> FastAPI:
    """Application factory. Run with: `uvicorn app.main:create_app --factory`.

    Settings can be passed explicitly (tests); otherwise they are read from the environment.
    """
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        # the engine belongs to the app and is built from ITS settings, not global ones
        engine = create_engine(settings.database_url)
        app.state.sessionmaker = create_sessionmaker(engine)
        yield
        await engine.dispose()

    app = FastAPI(title="Pastry shop API", lifespan=lifespan)
    app.state.settings = settings
    notifier = build_notifier(settings)
    handler = NotifyLeadCreated(notifier)
    bus = EventBus()
    bus.subscribe(LeadCreated, in_background(handler.handle))
    app.state.bus = bus
    # httpx logs every request URL at INFO, and the Telegram bot token is part of the URL
    logging.getLogger("httpx").setLevel(logging.WARNING)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET"],
        allow_headers=["*"],
    )
    app.middleware("http")(correlation_id_middleware)

    app.include_router(api_router)
    register_exception_handlers(app)
    return app
