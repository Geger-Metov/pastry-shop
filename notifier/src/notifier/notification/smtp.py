import asyncio
import logging
import smtplib
import ssl
from email.message import EmailMessage

from notifier.events import LeadCreatedData
from notifier.notification.formatting import format_text

logger = logging.getLogger(__name__)

SMTP_SSL_PORT = 465  # implicit TLS; other ports (587) use STARTTLS
TIMEOUT_SECONDS = 10


class SmtpNotifier:
    name = "email"

    def __init__(
        self,
        host: str,
        port: int,
        user: str,
        password: str,
        sender: str,
        recipients: list[str],
    ) -> None:
        self._host = host
        self._port = port
        self._user = user
        self._password = password
        self._sender = sender
        self._recipients = recipients

    async def notify(self, lead: LeadCreatedData) -> None:
        message = self._build_message(lead)
        # smtplib is blocking: in a thread, so the event loop keeps serving other requests
        await asyncio.to_thread(self._send, message)
        logger.info("lead %s: email sent", lead.lead_id)  # only the id, never personal data

    def _build_message(self, lead: LeadCreatedData) -> EmailMessage:
        message = EmailMessage()
        # only the id goes into headers: user input in headers is a header-injection risk
        message["Subject"] = f"New Lead #{lead.lead_id}"
        message["From"] = self._sender
        message["To"] = ", ".join(self._recipients)
        message.set_content(format_text(lead))
        return message

    def _send(self, message: EmailMessage) -> None:
        context = ssl.create_default_context()  # verifies the server certificate
        if self._port == SMTP_SSL_PORT:
            with smtplib.SMTP_SSL(
                self._host, self._port, timeout=TIMEOUT_SECONDS, context=context
            ) as smtp:
                smtp.login(self._user, self._password)
                smtp.send_message(message)
        else:
            with smtplib.SMTP(self._host, self._port, timeout=TIMEOUT_SECONDS) as smtp:
                smtp.starttls(context=context)  # encrypt BEFORE sending the password
                smtp.login(self._user, self._password)
                smtp.send_message(message)
