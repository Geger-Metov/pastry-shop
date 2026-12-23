import asyncio
import logging

from notifier.app import create_app
from notifier.core.config import get_settings
from notifier.notification.factory import build_notifier


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    settings = get_settings()
    # Built BEFORE the connection: with no channel it raises, and no letter is ever read
    notifier = build_notifier(settings)
    app = create_app(settings, notifier)
    asyncio.run(app.run())  # stops cleanly on SIGTERM and SIGINT


if __name__ == "__main__":
    main()
