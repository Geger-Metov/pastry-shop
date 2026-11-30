from sqlalchemy import Select, and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.domain.category import Category, LocalizedCategory
from app.domain.locale import DEFAULT_LOCALE, Locale, parse_locale
from app.infrastructure.persistence.model.category import CategoryModel, CategoryTranslationModel


def _to_category(model: CategoryModel) -> Category:
    return Category(
        id=model.id,
        parent_id=model.parent_id,
        slug=model.slug,
        sort_order=model.sort_order,
        is_active=model.is_active,
    )


def _to_localized(
    category: CategoryModel,
    requested: CategoryTranslationModel | None,
    fallback: CategoryTranslationModel | None,
) -> LocalizedCategory:
    # the requested locale takes precedence; otherwise fall back to the default locale
    translation = requested or fallback

    if translation is None:  # already filtered in SQL; guards against future query changes
        raise LookupError(f"Category {category.id} has no usable translation")
    return LocalizedCategory(
        category=_to_category(category),
        locale=parse_locale(translation.locale),
        name=translation.name,
        description=translation.description,
    )


def _active_localized_select(
    locale: Locale,
) -> Select[CategoryModel, CategoryTranslationModel, CategoryTranslationModel]:
    """Categories + requested-locale translation + default-locale translation (both LEFT JOIN).

    A single query, no N+1: the locale is chosen in Python (see _to_localized).
    """
    requested = aliased(CategoryTranslationModel)
    fallback = aliased(CategoryTranslationModel)
    return (
        select(CategoryModel, requested, fallback)
        .outerjoin(
            requested,
            and_(requested.category_id == CategoryModel.id, requested.locale == locale),
        )
        .outerjoin(
            fallback,
            and_(fallback.category_id == CategoryModel.id, fallback.locale == DEFAULT_LOCALE),
        )
        .where(
            CategoryModel.is_active,
            # at least one translation must exist
            or_(requested.category_id.is_not(None), fallback.category_id.is_not(None)),
        )
    )


class SqlCategoryRepository:
    """SQLAlchemy implementation of CategoryRepository (domain/repository/category.py).

    Receives the session from outside and does NOT commit.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_active(self, locale: Locale) -> list[LocalizedCategory]:
        stmt = _active_localized_select(locale).order_by(CategoryModel.sort_order, CategoryModel.id)
        result = await self._session.execute(stmt)
        return [
            _to_localized(category, requested, fallback) for category, requested, fallback in result
        ]

    async def get_active_by_slug(self, slug: str, locale: Locale) -> LocalizedCategory | None:
        stmt = _active_localized_select(locale).where(CategoryModel.slug == slug)
        row = (await self._session.execute(stmt)).first()
        if row is None:
            return None
        category, requested, fallback = row
        return _to_localized(category, requested, fallback)
