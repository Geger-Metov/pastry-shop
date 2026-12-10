from typing import Protocol


class TokenService(Protocol):
    def issue(self) -> None: ...

    def read(self) -> None: ...
