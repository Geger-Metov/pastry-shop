from app.core.config import Settings
from app.domain.repository.lead_notifier import LeadNotifier
from app.infrastructure.notification.composite import CompositeLeadNotifier, NullLeadNotifier
from app.infrastructure.notification.smtp import SmtpNotifier
from app.infrastructure.notification.telegram import TelegramNotifier


def split_addresses(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def build_notifier(settings: Settings) -> LeadNotifier:
    """Channels are enabled by settings. No settings: NullLeadNotifier (tests, local runs)."""
    notifiers: list[LeadNotifier] = []

    if settings.telegram_bot_token and settings.telegram_chat_id:
        notifiers.append(TelegramNotifier(settings.telegram_bot_token, settings.telegram_chat_id))

    if settings.smtp_user and settings.smtp_password:
        notifiers.append(
            SmtpNotifier(
                host=settings.smtp_host,
                port=settings.smtp_port,
                user=settings.smtp_user,
                password=settings.smtp_password,
                sender=settings.mail_from or settings.smtp_user,
                recipients=split_addresses(settings.mail_to or settings.smtp_user),
            )
        )

    if not notifiers:
        return NullLeadNotifier()
    if len(notifiers) == 1:
        return notifiers[0]
    return CompositeLeadNotifier(notifiers)
