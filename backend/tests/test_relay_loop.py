"""The loop around relay_once (no database: relay_once is replaced by a fake)."""

import asyncio
from typing import Any

import pytest

from app.outbox.publisher import LoggingPublisher
from app.outbox.relay import run

NO_SESSIONMAKER: Any = None  # the fake relay_once never uses it


async def test_loop_stops_at_once_even_with_a_long_poll_interval(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def nothing_to_do(*args: object, **kwargs: object) -> int:
        return 0

    monkeypatch.setattr("app.outbox.relay.relay_once", nothing_to_do)
    stop = asyncio.Event()
    task = asyncio.create_task(run(NO_SESSIONMAKER, LoggingPublisher(), stop, poll_interval=60))
    await asyncio.sleep(0.05)  # the loop is now sleeping inside wait_for

    stop.set()

    await asyncio.wait_for(task, timeout=1)  # it must not wait for the 60 seconds


async def test_loop_does_not_run_after_stop_is_set(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = 0

    async def counting(*args: object, **kwargs: object) -> int:
        nonlocal calls
        calls += 1
        return 0

    monkeypatch.setattr("app.outbox.relay.relay_once", counting)
    stop = asyncio.Event()
    stop.set()

    await run(NO_SESSIONMAKER, LoggingPublisher(), stop)

    assert calls == 0


async def test_loop_survives_an_error_and_tries_again(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    stop = asyncio.Event()
    calls = 0

    async def database_is_down_once(*args: object, **kwargs: object) -> int:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("database is down")
        stop.set()
        return 0

    monkeypatch.setattr("app.outbox.relay.relay_once", database_is_down_once)

    await asyncio.wait_for(
        run(NO_SESSIONMAKER, LoggingPublisher(), stop, poll_interval=0.01), timeout=2
    )

    assert calls == 2  # the first error did not stop the loop
    assert "relay iteration failed" in caplog.text


async def test_loop_does_not_sleep_after_a_full_batch(monkeypatch: pytest.MonkeyPatch) -> None:
    stop = asyncio.Event()
    batches = [5, 5, 0]  # two full batches, then an empty one

    async def full_batches(*args: object, **kwargs: object) -> int:
        processed = batches.pop(0)
        if not batches:
            stop.set()
        return processed

    monkeypatch.setattr("app.outbox.relay.relay_once", full_batches)

    # with a 60-second poll interval this finishes in time only if full batches skip the sleep
    await asyncio.wait_for(
        run(NO_SESSIONMAKER, LoggingPublisher(), stop, batch_size=5, poll_interval=60),
        timeout=2,
    )

    assert batches == []
