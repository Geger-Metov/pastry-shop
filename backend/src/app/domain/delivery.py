from dataclasses import dataclass
from enum import StrEnum

from app.domain.money import Money
from app.domain.phone import is_valid_phone


class DeliveryType(StrEnum):
    PICKUP = "pickup"
    DELIVERY = "delivery"


@dataclass(frozen=True, slots=True)
class Delivery:
    """Delivery details. Exists only for orders with DeliveryType.DELIVERY."""

    id: int
    order_id: int
    address: str
    recipient: str
    phone: str
    cost: Money
    comment: str | None

    def __post_init__(self) -> None:
        if self.cost < 0:
            raise ValueError("cost cannot be negative")
        if not is_valid_phone(self.phone):
            raise ValueError(f"phone must be in E.164 format: {self.phone!r}")
