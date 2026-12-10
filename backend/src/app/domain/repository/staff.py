from typing import Protocol

from app.domain.staff import StaffUser


class StaffRepository(Protocol):
    def get_by_login(self, email: str) -> StaffUser | None: ...

    def get_by_id(self, id: int) -> StaffUser | None: ...

    def add(self, id: int, email: str) -> StaffUser: ...

    # i don't understand, why we need this?
    # def touch_last_login()
