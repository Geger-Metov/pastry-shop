from notifier.core.config import NotifierSettings
from notifier.notification.composite import CompositeLeadNotifier
from notifier.notification.errors import NoChannelConfiguredError
from notifier.notification.port import LeadNotifier
from notifier.notification.smtp import SmtpNotifier
from notifier.notification.telegram import TelegramNotifier


def split_addresses(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def build_notifier(settings: NotifierSettings) -> LeadNotifier:
    """Channels are enabled by settings. With no channel the notifier must not start."""
    notifiers: list[LeadNotifier] = []

    if settings.telegram_bot_token and settings.telegram_chat_id:
        notifiers.append(
            TelegramNotifier(
                settings.telegram_bot_token.get_secret_value(), settings.telegram_chat_id
            )
        )

    if settings.smtp_user and settings.smtp_password:
        notifiers.append(
            SmtpNotifier(
                host=settings.smtp_host,
                port=settings.smtp_port,
                user=settings.smtp_user,
                password=settings.smtp_password.get_secret_value(),
                sender=settings.mail_from or settings.smtp_user,
                recipients=split_addresses(settings.mail_to or settings.smtp_user),
            )
        )

    if not notifiers:
        raise NoChannelConfiguredError(
            "no notification channel is configured: set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID, "
            "or SMTP_USER and SMTP_PASSWORD"
        )
    if len(notifiers) == 1:
        return notifiers[0]
    return CompositeLeadNotifier(notifiers)
