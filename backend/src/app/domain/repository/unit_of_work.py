from typing import Protocol


class UnitOfWork(Protocol):
    """Transaction boundary. Repositories do not commit: the use case decides when the action
    is complete and calls commit() exactly once.

    There is no explicit rollback: if an error occurs before commit(), the session closes without
    committing and everything unsaved is rolled back automatically.
    """

    async def commit(self) -> None: ...

    def add_event(self, event) -> None: ...
