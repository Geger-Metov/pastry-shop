from app.domain.lead import Lead


class SmtpNotifier:
    def __init__(self) -> None:
        pass

    async def notify(self, lead: Lead) -> None: ...
