from dataclasses import dataclass

from app.domain.locale import Locale


@dataclass(frozen=True, slots=True)
class Category:
    id: int
    parent_id: int | None
    slug: str
    sort_order: int
    is_active: bool


@dataclass(frozen=True, slots=True)
class CategoryTranslation:
    category_id: int
    locale: Locale
    name: str
    description: str | None


@dataclass(frozen=True, slots=True)
class LocalizedCategory:
    """Category with its name in one locale: read model for the storefront API.

    `locale` is the locale name and description were ACTUALLY returned in. It may differ
    from the requested one: if there is no translation, the default locale is used.
    """

    category: Category
    locale: Locale
    name: str
    description: str | None
