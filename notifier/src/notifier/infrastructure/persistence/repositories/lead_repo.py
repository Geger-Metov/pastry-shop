from typing import Protocol
from uuid import UUID


class LeadRepository(Protocol):
    def is_processed(self, event_id: UUID) -> bool: ...

    def mark_processed(self, event_id: UUID, event_type: str) -> None: ...


class SqlLeadRepository:
    def is_processed(self, event_type: UUID) -> bool:
        return True  # temp placeholder

    def mark_processed(self, event_id: UUID, event_type: str) -> None: ...
