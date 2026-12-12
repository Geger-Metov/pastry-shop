class NotificationError(Exception):
    """A notification could not be delivered.

    The message must never contain secrets (bot token, password) or personal data of the lead.
    """
