from typing import Protocol


class PasswordHasher(Protocol):
    def hash(self, password: str) -> str: ...

    def verify(self, password: str) -> bool: ...

    """in future we needed to add registry for customers, but how we can use that method for both
    models Customers and StaffUser? Make parent class User? Or pass arguments like id, name,
    password_hash instead of dataclass"""
