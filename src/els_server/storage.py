"""Persistence: a narrow repository and a bounded write-behind queue.

Business code submits typed mutations; one worker commits them in batches.
Reads go through the same repository but do not share the write batch.
"""

from __future__ import annotations

import asyncio
import sqlite3
import threading
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Protocol


class Repository(Protocol):
    async def get(self, key: str) -> bytes | None: ...

    async def put_many(self, items: Sequence[tuple[str, bytes]]) -> None: ...

    async def close(self) -> None: ...


class SqliteRepository:
    """Minimal durable KV store; domain tables arrive with their modules."""

    def __init__(self, path: Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA synchronous=NORMAL")
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value BLOB NOT NULL, updated_at REAL NOT NULL)"
        )
        self._db.commit()

    async def get(self, key: str) -> bytes | None:
        return await asyncio.to_thread(self._get, key)

    def _get(self, key: str) -> bytes | None:
        with self._lock:
            row = self._db.execute("SELECT value FROM kv WHERE key = ?", (key,)).fetchone()
            return row[0] if row else None

    async def put_many(self, items: Sequence[tuple[str, bytes]]) -> None:
        if not items:
            return
        await asyncio.to_thread(self._put_many, list(items))

    def _put_many(self, items: list[tuple[str, bytes]]) -> None:
        now = time.time()
        rows = [(key, value, now) for key, value in items]
        with self._lock, self._db:
            self._db.executemany(
                "INSERT INTO kv (key, value, updated_at) VALUES (?, ?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
                rows,
            )

    async def close(self) -> None:
        await asyncio.to_thread(self._close)

    def _close(self) -> None:
        with self._lock:
            self._db.close()


class WriteBehind:
    """Bounded queue that commits whatever is ready as one batch."""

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
