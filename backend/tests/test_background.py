import asyncio
import logging

import pytest

from app.infrastructure.background import in_background


async def test_caller_does_not_wait() -> None:
    gate = asyncio.Event()
    done: list[int] = []

    async def slow(event: int) -> None:
        await gate.wait()  # blocked until the test opens the gate
        done.append(event)

    await in_background(slow)(1)  # returns at once, although slow() is still blocked

    assert done == []
    gate.set()
    await asyncio.sleep(0)  # let the loop run the task
    await asyncio.sleep(0)
    assert done == [1]


async def test_error_is_logged_and_not_raised(caplog: pytest.LogCaptureFixture) -> None:
    async def broken(event: str) -> None:
        raise RuntimeError("down")

    with caplog.at_level(logging.ERROR):
        await in_background(broken)("secret-phone")  # must not raise
        await asyncio.sleep(0)
        await asyncio.sleep(0)

    assert "broken" in caplog.text
    assert "secret-phone" not in caplog.text
