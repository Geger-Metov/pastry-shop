import json
import logging
from datetime import UTC, date, datetime
from decimal import Decimal
from email.message import EmailMessage

import httpx
import pytest

from notifier.core.config import NotifierSettings
from notifier.events import LeadCreatedData
from notifier.notification.composite import CompositeLeadNotifier
from notifier.notification.errors import NoChannelConfiguredError, NotificationError
from notifier.notification.factory import build_notifier, split_addresses
from notifier.notification.formatting import format_message
from notifier.notification.smtp import SmtpNotifier
from notifier.notification.telegram import (
    MAX_MESSAGE_LENGTH,
    TelegramNotifier,
    truncate,
)
from tests.helpers import make_lead_created

NOW = datetime(2026, 11, 7, 12, 30, tzinfo=UTC)


# --- formatting -------------------------------------------------------------------------------


def test_format_required_fields_only() -> None:
    assert format_message(make_lead_created()) == [
        "New lead #7",
        "Name: Анна",
        "Phone: +996555123456",
    ]


def test_format_all_fields() -> None:
    lead = make_lead_created(
        email="anna@example.com",
        comment="Без орехов",
        desired_date=date(2099, 1, 1),
        servings=12,
        budget=Decimal("7500.50"),
        decor="Ягоды",
        design_description="Двухъярусный торт",
    )

    assert format_message(lead)[3:] == [
        "Email: anna@example.com",
        "Comment: Без орехов",
        "Desired date: 2099-01-01",
        "Servings: 12",
        "Budget: 7500.50",
        "Decor: Ягоды",
        "Design description: Двухъярусный торт",
    ]


def test_format_shows_zero_budget() -> None:
    lines = format_message(make_lead_created(budget=Decimal(0)))

    assert "Budget: 0" in lines  # 0 is falsy, but it is a real value


# --- SMTP -------------------------------------------------------------------------------------


def make_smtp(**overrides: object) -> SmtpNotifier:
    args: dict[str, object] = {
        "host": "smtp.example.com",
        "port": 587,
        "user": "shop@example.com",
        "password": "secret",
        "sender": "shop@example.com",
        "recipients": ["a@example.com", "b@example.com"],
    }
    return SmtpNotifier(**(args | overrides))  # type: ignore[arg-type]


def test_smtp_message_headers_and_body() -> None:
    message = make_smtp()._build_message(make_lead_created())

    assert message["Subject"] == "New Lead #7"
    assert message["From"] == "shop@example.com"
    assert message["To"] == "a@example.com, b@example.com"
    assert "Phone: +996555123456" in message.get_content()


async def test_smtp_notify_sends_once() -> None:
    sent: list[EmailMessage] = []

    class Recorded(SmtpNotifier):
        def _send(self, message: EmailMessage) -> None:
            sent.append(message)

    notifier = Recorded("h", 587, "u", "p", "u", ["a@example.com"])

    await notifier.notify(make_lead_created())

    assert len(sent) == 1


class FakeSmtp:
    """Replaces smtplib.SMTP and records the order of calls."""

    calls: list[str]

    def __init__(self, host: str, port: int, timeout: float) -> None:
        FakeSmtp.calls = [f"connect {host}:{port} timeout={timeout}"]

    def __enter__(self) -> "FakeSmtp":
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def starttls(self, context: object) -> None:
        FakeSmtp.calls.append("starttls")

    def login(self, user: str, password: str) -> None:
        FakeSmtp.calls.append("login")

    def send_message(self, message: EmailMessage) -> None:
        FakeSmtp.calls.append("send")


def test_smtp_encrypts_before_login(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("notifier.notification.smtp.smtplib.SMTP", FakeSmtp)
    notifier = make_smtp()

    notifier._send(notifier._build_message(make_lead_created()))

    assert FakeSmtp.calls == [
        "connect smtp.example.com:587 timeout=10",
        "starttls",
        "login",
        "send",
    ]


# --- Telegram ---------------------------------------------------------------------------------


def make_telegram(handler: httpx.MockTransport) -> TelegramNotifier:
    return TelegramNotifier("123:TOKEN", "-100500", transport=handler)


async def test_telegram_posts_plain_text() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"ok": True})

    await make_telegram(httpx.MockTransport(handler)).notify(make_lead_created())

    (request,) = requests
    assert str(request.url) == "https://api.telegram.org/bot123:TOKEN/sendMessage"
    body = json.loads(request.content)
    assert body["chat_id"] == "-100500"
    assert "Name: Анна" in body["text"]
    assert "parse_mode" not in body  # plain text on purpose


async def test_telegram_truncates_long_text() -> None:
    sent: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content)["text"])
        return httpx.Response(200)

    lead = make_lead_created(design_description="x" * 6000)

    await make_telegram(httpx.MockTransport(handler)).notify(lead)

    assert len(sent[0]) == MAX_MESSAGE_LENGTH
    assert sent[0].endswith("…")


def test_truncate_keeps_short_text() -> None:
    assert truncate("short") == "short"


async def test_telegram_http_error_does_not_leak_the_token() -> None:
    notifier = make_telegram(httpx.MockTransport(lambda request: httpx.Response(401)))

    with pytest.raises(NotificationError) as error:
        await notifier.notify(make_lead_created())

    assert "401" in str(error.value)
    assert "TOKEN" not in str(error.value)


async def test_telegram_network_error_does_not_leak_the_token() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom", request=request)

    with pytest.raises(NotificationError) as error:
        await make_telegram(httpx.MockTransport(handler)).notify(make_lead_created())

    assert "TOKEN" not in str(error.value)
    assert error.value.__cause__ is None
    assert error.value.__suppress_context__


# --- composite --------------------------------------------------------------------------------


class RecordingNotifier:
    def __init__(self, *, fail: bool = False) -> None:
        self.calls = 0
        self._fail = fail

    async def notify(self, lead: LeadCreatedData) -> None:
        self.calls += 1
        if self._fail:
            raise RuntimeError("down")


async def test_composite_calls_every_channel_even_if_one_fails(
    caplog: pytest.LogCaptureFixture,
) -> None:
    broken, healthy = RecordingNotifier(fail=True), RecordingNotifier()

    with caplog.at_level(logging.ERROR):
        await CompositeLeadNotifier([broken, healthy]).notify(make_lead_created())

    assert (broken.calls, healthy.calls) == (1, 1)
    assert "lead 7" in caplog.text  # the failure is logged, not swallowed silently


# --- build_notifier ---------------------------------------------------------------------------


def make_settings(**overrides: object) -> NotifierSettings:
    values: dict[str, object] = {
        "rabbitmq_url": "amqp://user:password@broker:5672/",
        "database_url": "postgresql+asyncpg://user:password@db:5432/notifier",
        "telegram_bot_token": None,
        "telegram_chat_id": None,
        "smtp_user": None,
        "smtp_password": None,
        "mail_from": None,
        "mail_to": None,
    }
    return NotifierSettings(_env_file=None, **(values | overrides))  # type: ignore[call-arg,arg-type]


def test_split_addresses() -> None:
    assert split_addresses(" a@x.com, ,b@x.com ,") == ["a@x.com", "b@x.com"]


def test_nothing_configured_is_an_error() -> None:
    with pytest.raises(NoChannelConfiguredError, match="TELEGRAM_BOT_TOKEN"):
        build_notifier(make_settings())


def test_only_telegram() -> None:
    notifier = build_notifier(make_settings(telegram_bot_token="t", telegram_chat_id="1"))

    assert isinstance(notifier, TelegramNotifier)


def test_telegram_needs_both_token_and_chat_id() -> None:
    with pytest.raises(NoChannelConfiguredError):
        build_notifier(make_settings(telegram_bot_token="t"))
    with pytest.raises(NoChannelConfiguredError):
        build_notifier(make_settings(telegram_chat_id="1"))


def test_email_needs_both_user_and_password() -> None:
    with pytest.raises(NoChannelConfiguredError):
        build_notifier(make_settings(smtp_user="me@x.com"))
    with pytest.raises(NoChannelConfiguredError):
        build_notifier(make_settings(smtp_password="p"))


def test_error_for_a_half_configured_channel_does_not_show_the_secret() -> None:
    with pytest.raises(NoChannelConfiguredError) as error:
        build_notifier(make_settings(telegram_bot_token="123:secret-token"))

    assert "secret-token" not in str(error.value)


def test_email_defaults_sender_and_recipient_to_smtp_user() -> None:
    notifier = build_notifier(make_settings(smtp_user="me@x.com", smtp_password="p"))

    assert isinstance(notifier, SmtpNotifier)
    message = notifier._build_message(make_lead_created())
    assert message["From"] == "me@x.com"
    assert message["To"] == "me@x.com"


def test_both_channels_give_composite() -> None:
    notifier = build_notifier(
        make_settings(
            telegram_bot_token="t", telegram_chat_id="1", smtp_user="me@x.com", smtp_password="p"
        )
    )

    assert isinstance(notifier, CompositeLeadNotifier)
