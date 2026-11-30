from typing import Protocol

from app.domain.category import LocalizedCategory
from app.domain.locale import Locale


class CategoryRepository(Protocol):
    """Contract for accessing categories. Implemented in infrastructure/persistence/repositories."""

    async def list_active(self, locale: Locale) -> list[LocalizedCategory]:
        """Active categories by sort_order, skipping any without a translation (even default)."""
        ...

    async def get_active_by_slug(self, slug: str, locale: Locale) -> LocalizedCategory | None:
        """A single active category, or None if it does not exist (or is inactive)."""
        ...
