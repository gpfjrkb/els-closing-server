"""World shards and periodic scheduling.

Each shard serializes its own state with one lock. Cross-shard coordination is
explicit; there is no global world lock.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any, TypeVar

T = TypeVar("T")
ShardJob = Callable[[dict[str, Any]], Awaitable[T]]

logger = logging.getLogger(__name__)


class Shard:
    def __init__(self, key: str) -> None:
        self.key = key
        self.state: dict[str, Any] = {}
        self._lock = asyncio.Lock()

    async def run(self, job: ShardJob[T]) -> T:
        async with self._lock:
            return await job(self.state)


class World:
    def __init__(self) -> None:
        self._shards: dict[str, Shard] = {}
        self._lock = asyncio.Lock()

    async def shard(self, key: str) -> Shard:
        async with self._lock:
            shard = self._shards.get(key)
            if shard is None:
                shard = Shard(key)
                self._shards[key] = shard
            return shard

    async def run(self, key: str, job: ShardJob[T]) -> T:
        shard = await self.shard(key)
        return await shard.run(job)

    async def close(self) -> None:
        async with self._lock:
            self._shards.clear()


class Scheduler:
    """Minimal periodic task registry."""

    def __init__(self) -> None:
        self._tasks: list[asyncio.Task[None]] = []

    def every(self, interval: float, callback: Callable[[], Awaitable[None]], *, name: str | None = None) -> None:
        if interval <= 0:
            raise ValueError("interval 必须为正数")

        async def loop() -> None:
            while True:
                await asyncio.sleep(interval)
                await callback()

        task = asyncio.create_task(loop(), name=name or "periodic")
        task.add_done_callback(self._report)
        self._tasks.append(task)

    @staticmethod
    def _report(task: asyncio.Task[None]) -> None:
        if task.cancelled():
            return
        error = task.exception()
        if error is not None:
            logger.error("周期任务失败", exc_info=error)

    async def close(self) -> None:
        for task in self._tasks:
            task.cancel()
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks.clear()
