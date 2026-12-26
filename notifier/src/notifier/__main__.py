import asyncio
import logging

from notifier.app import create_app
from notifier.core.config import get_settings
from notifier.infrastructure.database.session import create_engine, create_sessionmaker
from notifier.infrastructure.persistence.repositories.sent_notification_repo import (
    SqlSentNotificationRepository,
)
from notifier.notification.factory import build_channels


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    settings = get_settings()
    # Built BEFORE the connection: with no channel it raises, and no letter is ever read
    channels = build_channels(settings)

    engine = create_engine(settings.database_url.get_secret_value())
    sessions = create_sessionmaker(engine)
    repository = SqlSentNotificationRepository(sessions)

    app = create_app(settings, channels, repository)
    asyncio.run(app.run())  # stops cleanly on SIGTERM and SIGINT


if __name__ == "__main__":
    main()
