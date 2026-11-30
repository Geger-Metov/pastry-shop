from typing import Protocol

from app.domain.locale import Locale
from app.domain.product import LocalizedProduct


class ProductRepository(Protocol):
    """Storefront product access contract. Implemented in infrastructure/persistence/repositories.

    The storefront sees only active products in an active category that have a translation
    (in the requested or the default locale) and at least one active variant (without it
    there is no price). Variants, images and allergens are already loaded in the result.
    """

    async def list_active(self, locale: Locale) -> list[LocalizedProduct]:
        """All storefront products ordered by sort_order, then id."""
        ...

    async def list_active_by_category(
        self, category_slug: str, locale: Locale
    ) -> list[LocalizedProduct]:
        """Products of one category. Unknown or inactive category returns an empty list."""
        ...

    async def get_active_by_slug(self, slug: str, locale: Locale) -> LocalizedProduct | None:
        """A single product, or None if it does not exist (or is not visible on the storefront)."""
        ...
