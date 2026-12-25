import logging

import httpx

from notifier.events import LeadCreatedData
from notifier.notification.errors import NotificationError
from notifier.notification.formatting import format_text

logger = logging.getLogger(__name__)

MAX_MESSAGE_LENGTH = 4096  # Telegram limit for one message
TIMEOUT_SECONDS = 10


def truncate(text: str, limit: int = MAX_MESSAGE_LENGTH) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 1] + "…"


class TelegramNotifier:
    name = "telegram"

    def __init__(
        self,
        bot_token: str,
        chat_id: str,
        *,
        transport: httpx.AsyncBaseTransport | None = None,  # tests pass httpx.MockTransport
    ) -> None:
        self._bot_token = bot_token
        self._chat_id = chat_id
        self._transport = transport

    async def notify(self, lead: LeadCreatedData) -> None:
        url = f"https://api.telegram.org/bot{self._bot_token}/sendMessage"
        # plain text, no parse_mode: a name like "<b>" or "*" cannot break the message
        payload = {"chat_id": self._chat_id, "text": truncate(format_text(lead))}
        try:
            async with httpx.AsyncClient(
                timeout=TIMEOUT_SECONDS, transport=self._transport
            ) as client:
                response = await client.post(url, json=payload)
        except httpx.HTTPError:
            # `from None`: the original error carries the request URL, and the URL has the token
            raise NotificationError("telegram: request failed") from None
        if response.is_error:
            # not raise_for_status(): its message contains the URL (and the token)
            raise NotificationError(f"telegram: HTTP {response.status_code}")
        logger.info("lead %s: telegram message sent", lead.lead_id)
