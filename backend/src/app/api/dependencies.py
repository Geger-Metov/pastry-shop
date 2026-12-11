"""FastAPI dependencies: contracts are wired to implementations here (and only here)."""

from typing import Annotated

from fastapi import Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.domain.locale import DEFAULT_LOCALE, Locale, parse_locale
from app.domain.repository.category import CategoryRepository
from app.domain.repository.lead import LeadRepository
from app.domain.repository.lead_notifier import LeadNotifier
from app.domain.repository.product import ProductRepository
from app.domain.repository.unit_of_work import UnitOfWork
from app.infrastructure.database.session import get_session
from app.infrastructure.notification.notifier import CompositeLeadNotifier, SmtpNotifier
from app.infrastructure.persistence.repositories.category_repo import SqlCategoryRepository
from app.infrastructure.persistence.repositories.lead_repo import SqlLeadRepository
from app.infrastructure.persistence.repositories.product_repo import SqlProductRepository
from app.infrastructure.persistence.repositories.unit_of_work_repo import SqlUnitOfWork
from app.use_cases.leads import CreateLead

SessionDep = Annotated[AsyncSession, Depends(get_session)]


def get_locale(
    locale: Annotated[str | None, Query(description="Response language: ru, en or fr")] = None,
) -> Locale:
    """Locale from ?locale=. Missing or unsupported falls back to the default locale."""
    if locale is None:
        return DEFAULT_LOCALE
    try:
        return parse_locale(locale)
    except ValueError:
        return DEFAULT_LOCALE


def get_category_repository(session: SessionDep) -> CategoryRepository:
    return SqlCategoryRepository(session)


def get_product_repository(session: SessionDep) -> ProductRepository:
    return SqlProductRepository(session)


def get_lead_repository(session: SessionDep) -> LeadRepository:
    return SqlLeadRepository(session)


def get_unit_of_work(session: SessionDep) -> UnitOfWork:
    return SqlUnitOfWork(session)


def get_settings_from_app(request: Request) -> Settings:
    """Settings the app was created with (create_app stores them in app.state)."""
    settings: Settings = request.app.state.settings
    return settings


LocaleDep = Annotated[Locale, Depends(get_locale)]
CategoryRepositoryDep = Annotated[CategoryRepository, Depends(get_category_repository)]
ProductRepositoryDep = Annotated[ProductRepository, Depends(get_product_repository)]
LeadRepositoryDep = Annotated[LeadRepository, Depends(get_lead_repository)]
UnitOfWorkDep = Annotated[UnitOfWork, Depends(get_unit_of_work)]
SettingsDep = Annotated[Settings, Depends(get_settings_from_app)]


def get_lead_notifier(settings: SettingsDep) -> LeadNotifier:
    notifiers: list[LeadNotifier] = []

    if settings.telegram_bot_token and settings.telegram_chat_id:
        ...
    if settings.smtp_user and settings.smtp_password:
        recipients = [
            item.strip()
            for item in (settings.mail_to or settings.smtp_user).split(",")
            if item.strip()
        ]
        notifiers.append(
            SmtpNotifier(
                host=settings.smtp_host,
                port=settings.smtp_port,
                user=settings.smtp_user,
                password=settings.smtp_password,
                sender=settings.mail_from or settings.smtp_user,
                recipients=recipients,
            )
        )

    if len(notifiers) == 1:
        return notifiers[0]

    return CompositeLeadNotifier(notifiers)


LeadNotifierDep = Annotated[LeadNotifier, Depends(get_lead_notifier)]


def get_create_lead(
    leads: LeadRepositoryDep, uow: UnitOfWorkDep, settings: SettingsDep
) -> CreateLead:
    # leads and uow get the same session (FastAPI creates it once per request),
    # so add() and commit() run in the same transaction
    return CreateLead(leads, uow, default_country_code=settings.phone_default_country_code)


CreateLeadDep = Annotated[CreateLead, Depends(get_create_lead)]
