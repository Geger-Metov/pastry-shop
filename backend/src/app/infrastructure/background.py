import asyncio
import logging
from collections.abc import Awaitable, Callable

logger = logging.getLogger(__name__)

# The event loop keeps only weak references to tasks: without this set a running task
# can be garbage-collected before it finishes.
_tasks: set[asyncio.Task[None]] = set()


def in_background[E](handler: Callable[[E], Awaitable[None]]) -> Callable[[E], Awaitable[None]]:
    """Wrap an async handler so that it runs as a separate task and the caller does not wait."""
    name = getattr(handler, "__name__", "unknown")

    async def run(event: E) -> None:
        try:
            await handler(event)
        except Exception:
            # nobody awaits this task, so the error must be logged here (class names only)
            logger.exception("Background handler %s failed for %s", name, type(event).__name__)

    async def start(event: E) -> None:
        task = asyncio.create_task(run(event))
        _tasks.add(task)
        task.add_done_callback(_tasks.discard)

    return start
