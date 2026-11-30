from sqlalchemy.ext.asyncio import AsyncSession


class SqlUnitOfWork:
    """UnitOfWork implementation. Receives THE SAME session as the repositories of this request."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def commit(self) -> None:
        await self._session.commit()
