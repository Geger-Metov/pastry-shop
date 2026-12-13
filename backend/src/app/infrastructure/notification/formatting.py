from app.domain.event import LeadCreated


def format_message(lead: LeadCreated) -> list[str]:
    """Text lines of a lead notification. One format for every channel (Telegram, email).

    Optional fields are checked with `is not None`: the API already strips text and turns blank
    values into None, and `0` is a valid budget, so a truthiness check would hide it.
    """
    lines = [
        f"New lead #{lead.lead_id}",
        # f"Date: {lead.created_at:%Y-%m-%d %H:%M} UTC",
        f"Name: {lead.name}",
        f"Phone: {lead.phone}",
    ]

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

    return lines


def format_text(lead: LeadCreated) -> str:
    return "\n".join(format_message(lead))
