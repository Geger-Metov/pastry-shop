"""Starts the real program with `python -m notifier`: settings, logging and SIGTERM."""

import asyncio
import os
import signal
import sys
from pathlib import Path

import pytest

RABBITMQ_URL = os.environ.get("TEST_RABBITMQ_URL")
SOURCE = Path(__file__).resolve().parents[2] / "src"


async def start(tmp_path: Path, **environment: str) -> asyncio.subprocess.Process:
    # cwd is an empty folder, so a developer's own .env.local is never read by the test
    env = {
        name: value
        for name, value in os.environ.items()
        if not name.startswith(("RABBITMQ_", "DATABASE_"))
    }
    # the program does not connect to the database yet; it only has to be configured
    env["DATABASE_URL"] = "postgresql+asyncpg://notifier:DbSecret1@localhost:1/notifier"
    for name in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "SMTP_USER", "SMTP_PASSWORD"):
        env.pop(name, None)
    env["PYTHONPATH"] = str(SOURCE)
    return await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "notifier",
        env={**env, **environment},
        cwd=tmp_path,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
    )


async def test_without_a_channel_the_program_refuses_to_start(tmp_path: Path) -> None:
    process = await start(tmp_path, RABBITMQ_URL="amqp://user:Sup3rSecret@localhost:1/")

    output, _ = await asyncio.wait_for(process.communicate(), timeout=20)

    text = output.decode()
    assert process.returncode != 0
    assert "no notification channel is configured" in text
    assert "Sup3rSecret" not in text  # it stopped before it ever tried to connect


async def test_without_a_broker_url_the_program_refuses_to_start(tmp_path: Path) -> None:
    process = await start(tmp_path, TELEGRAM_BOT_TOKEN="123:fake-token-value", TELEGRAM_CHAT_ID="1")

    output, _ = await asyncio.wait_for(process.communicate(), timeout=20)

    text = output.decode()
    assert process.returncode != 0
    assert "rabbitmq_url" in text
    assert "fake-token-value" not in text


async def test_without_a_database_url_the_program_refuses_to_start(tmp_path: Path) -> None:
    process = await start(
        tmp_path,
        RABBITMQ_URL="amqp://user:Sup3rSecret@localhost:1/",
        TELEGRAM_BOT_TOKEN="123:fake-token-value",
        TELEGRAM_CHAT_ID="1",
        DATABASE_URL="",  # an empty value counts as missing
    )

    output, _ = await asyncio.wait_for(process.communicate(), timeout=20)

    text = output.decode()
    assert process.returncode != 0
    assert "database_url" in text
    assert "fake-token-value" not in text
    assert "Sup3rSecret" not in text


@pytest.mark.skipif(RABBITMQ_URL is None, reason="TEST_RABBITMQ_URL is not set")
async def test_program_starts_and_stops_cleanly_on_sigterm(tmp_path: Path) -> None:
    assert RABBITMQ_URL is not None
    process = await start(
        tmp_path,
        RABBITMQ_URL=RABBITMQ_URL,
        TELEGRAM_BOT_TOKEN="123:fake-token-value",
        TELEGRAM_CHAT_ID="1",
    )
    assert process.stdout is not None
    lines: list[str] = []
    try:
        async with asyncio.timeout(20):
            while "started successfully" not in (lines[-1] if lines else ""):
                line = await process.stdout.readline()
                assert line, "the program ended before it started"
                lines.append(line.decode())
        process.send_signal(signal.SIGTERM)  # what Docker sends to stop a container
        rest, _ = await asyncio.wait_for(process.communicate(), timeout=10)
    finally:
        if process.returncode is None:
            process.kill()

    text = "".join(lines) + rest.decode()
    assert process.returncode == 0  # a clean stop, not "killed by signal 15"
    assert "shut down gracefully" in text
    assert "fake-token-value" not in text
    assert RABBITMQ_URL.split("@")[0].split(":")[-1] not in text  # the broker password
