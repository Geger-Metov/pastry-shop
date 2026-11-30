from dataclasses import dataclass
from datetime import datetime

from app.domain.allergen import Allergen
from app.domain.locale import Locale
from app.domain.money import Money


@dataclass(frozen=True, slots=True)
class Product:
    id: int
    category_id: int
    slug: str
    sort_order: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class ProductTranslation:
    product_id: int
    locale: Locale
    name: str
    description: str | None


@dataclass(frozen=True, slots=True)
class ProductVariant:
    """Product size/set. The price lives here, not in Product."""

    id: int
    product_id: int
    weight_g: int | None
    pieces: int | None
    price: Money
    sort_order: int
    is_active: bool

    def __post_init__(self) -> None:
        if self.price < 0:
            raise ValueError("price cannot be negative")
        if self.weight_g is not None and self.weight_g <= 0:
            raise ValueError("weight_g must be > 0")
        if self.pieces is not None and self.pieces <= 0:
            raise ValueError("pieces must be > 0")


@dataclass(frozen=True, slots=True)
class ProductImage:
    id: int
    product_id: int
    path: str
    sort_order: int


@dataclass(frozen=True, slots=True)
class LocalizedProduct:
    """Storefront product: name in one locale + variants, images and allergens.

    `locale` is the locale name and description were ACTUALLY returned in (may be the default
    locale if the requested one has no translation). Collections are tuples (frozen dataclass).
    """

    product: Product
    locale: Locale
    name: str
    description: str | None
    variants: tuple[ProductVariant, ...]
    images: tuple[ProductImage, ...]
    allergens: tuple[Allergen, ...]
