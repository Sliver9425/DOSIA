import asyncio
import logging
from collections.abc import Awaitable, Callable

logger = logging.getLogger(__name__)


async def run_periodically(
    task: Callable[[], Awaitable[object]], *, interval_seconds: float, name: str
) -> None:
    """Ejecuta `task` cada `interval_seconds` (la primera vez tras un intervalo).

    Un fallo se registra y no detiene el bucle. Se detiene cancelando la tarea.
    """
    while True:
        await asyncio.sleep(interval_seconds)
        try:
            await task()
        except Exception:
            logger.exception("Background task %s failed", name)