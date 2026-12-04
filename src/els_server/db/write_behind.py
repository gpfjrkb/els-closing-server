"""Bounded write-behind queue above a repository."""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from typing import Protocol


class Repository(Protocol):
    async def get(self, key: str) -> bytes | None: ...

    async def put_many(self, items: Sequence[tuple[str, bytes]]) -> None: ...

    async def close(self) -> None: ...


class WriteBehind:
    """Batch whatever is ready and commit it as one transaction."""

    def __init__(self, repository: Repository, *, max_batch: int = 64, capacity: int = 1024) -> None:
        if max_batch < 1 or capacity < 1:
            raise ValueError("max_batch 与 capacity 必须为正数")
        self._repository = repository
        self._max_batch = max_batch
        self._queue: asyncio.Queue[tuple[str, bytes] | None] = asyncio.Queue(maxsize=capacity)
        self._task: asyncio.Task[None] | None = None
        self._closed = False
        self._failure: BaseException | None = None

    async def start(self) -> None:
        if self._task is not None:
            raise RuntimeError("write-behind 已启动")
        self._task = asyncio.create_task(self._run(), name="write-behind")

    async def submit(self, key: str, value: bytes) -> None:
        if self._closed:
            raise RuntimeError("write-behind 已关闭")
        if self._failure is not None:
            raise self._failure
        await self._queue.put((key, value))

    async def flush(self) -> None:
        await self._queue.join()
        if self._failure is not None:
            raise self._failure

    async def _run(self) -> None:
        try:
            while True:
                first = await self._queue.get()
                if first is None:
                    self._queue.task_done()
                    return
                batch = [first]
                stop = False
                while len(batch) < self._max_batch:
                    try:
                        item = self._queue.get_nowait()
                    except asyncio.QueueEmpty:
                        break
                    if item is None:
                        self._queue.task_done()
                        stop = True
                        break
                    batch.append(item)
                await self._write(batch)
                if stop:
                    return
        except BaseException as error:
            self._failure = error
            self._drain()
            raise

    async def _write(self, batch: list[tuple[str, bytes]]) -> None:
        try:
            await self._repository.put_many(batch)
        finally:
            for _ in batch:
                self._queue.task_done()

    def _drain(self) -> None:
        while True:
            try:
                self._queue.get_nowait()
            except asyncio.QueueEmpty:
                return
            else:
                self._queue.task_done()

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            if self._task is not None:
                await self._queue.put(None)
                await self._task
        finally:
            await self._repository.close()
        if self._failure is not None:
            raise self._failure
