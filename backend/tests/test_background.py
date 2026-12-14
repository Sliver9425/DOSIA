import asyncio
from contextlib import suppress

import pytest


async def test_periodic_task_runs_repeatedly_and_can_be_cancelled() -> None:
    from app.core.background import run_periodically

    calls = 0
    reached_two = asyncio.Event()

    async def task() -> None:
        nonlocal calls
        calls += 1
        if calls >= 2:
            reached_two.set()

    runner = asyncio.create_task(run_periodically(task, interval_seconds=0.01, name="test"))
    await asyncio.wait_for(reached_two.wait(), timeout=2)
    runner.cancel()
    with suppress(asyncio.CancelledError):
        await runner
    assert calls >= 2


async def test_a_failing_task_does_not_stop_the_loop() -> None:
    from app.core.background import run_periodically

    calls = 0
    recovered = asyncio.Event()

    async def task() -> None:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("temporary failure")
        recovered.set()

    runner = asyncio.create_task(run_periodically(task, interval_seconds=0.01, name="test"))
    await asyncio.wait_for(recovered.wait(), timeout=2)
    runner.cancel()
    with pytest.raises(asyncio.CancelledError):
        await runner
    assert calls >= 2