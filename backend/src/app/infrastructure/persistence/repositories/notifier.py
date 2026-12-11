# import smtplib
from email.message import EmailMessage

from app.domain.lead import Lead

# TODO: add logging


def format_message(lead: Lead) -> list[str]:
    lines = [
        f"Name: {lead.name}",
        f"Phone: {lead.phone}",
    ]
    # нужна ли дата создания?

    # вот тут не понимаю, нужна ли проерка is not None? Если в заявке будет передан пробел это
    # будет считаться заполненной строкой? А при создании новой заявки нужно ли использовать strip
    # и используем ли мы его, если надо?
    if lead.email is not None:
        lines.append(f"Email: {lead.email}")
    if lead.comment is not None:
        lines.append(f"Comment: {lead.comment}")
    if lead.desired_date is not None:
        lines.append(f"Desired date: {lead.desired_date}")
    if lead.servings is not None:
        lines.append(f"Servings: {lead.servings}")
    if lead.budget is not None:
        lines.append(f"Budget: {lead.budget}")
    if lead.decor is not None:
        lines.append(f"Decor: {lead.decor}")
    if lead.design_description is not None:
        lines.append(f"Design description: {lead.design_description}")
    # нужно ли знать язык интерфейса оставившего заявку?
    return lines


class SmtpNotifier:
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

    async def notify(self, lead: Lead) -> None: ...

    def _build_message(self, lead: Lead) -> EmailMessage:
        message = EmailMessage()

        message["Subject"] = f"New Lead #{lead.id}"
        message["From"] = self._sender
        message["To"] = ", ".join(self._recipients)
        message.set_content("\n".join(format_message(lead)))

        return message

    def _send(self, message: EmailMessage) -> None: ...
