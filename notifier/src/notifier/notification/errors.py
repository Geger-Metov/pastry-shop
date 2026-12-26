class NotificationError(Exception):
    """A notification could not be delivered.

    The message must never contain secrets (bot token, password) or personal data of the lead.
    """


class NoChannelConfiguredError(Exception):
    """The notifier has no way to send anything, so it must not start.

    Without this check it would read every message, send nothing and acknowledge it:
    all notifications would be lost without any error.
    """


class DeliveryFailedError(NotificationError):
    """One or more channels failed for an event; the message is retried or goes to the DLQ."""
