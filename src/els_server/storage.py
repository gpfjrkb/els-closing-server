"""Persistence on SQLAlchemy 2.0 async.

``database_url`` selects the backend:

- SQLite:   ``sqlite+aiosqlite:///state/server.sqlite3``
- Postgres: ``postgresql+asyncpg://user:pass@host/db``
- MySQL:    ``mysql+aiomysql://user:pass@host/db``

Install the matching driver extra (``postgres`` / ``mysql``) for the latter two.
The write-behind queue stays above the repository so batches are one transaction.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from .models import Base, KVEntry


class Repository(Protocol):
    async def get(self, key: str) -> bytes | None: ...

    async def put_many(self, items: Sequence[tuple[str, bytes]]) -> None: ...

    async def close(self) -> None: ...


class Database:
    """Async engine and session factory for one logical database."""

    def __init__(self, url: str, *, echo: bool = False) -> None:
        parsed = make_url(url)
        if parsed.get_backend_name() == "sqlite" and parsed.database and parsed.database != ":memory:":
            Path(parsed.database).parent.mkdir(parents=True, exist_ok=True)
        self.engine: AsyncEngine = create_async_engine(url, echo=echo, pool_pre_ping=True)
        self._session_factory = async_sessionmaker(self.engine, expire_on_commit=False)

    @asynccontextmanager
    async def session(self) -> AsyncIterator[AsyncSession]:
        async with self._session_factory() as session:
            yield session

    async def create_schema(self) -> None:
        """Development helper; production schema changes go through Alembic."""
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    async def close(self) -> None:
        await self.engine.dispose()


class SqlAlchemyRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def get(self, key: str) -> bytes | None:
        async with self._database.session() as session:
            entry = await session.get(KVEntry, key)
            return entry.value if entry is not None else None

    async def put_many(self, items: Sequence[tuple[str, bytes]]) -> None:
        if not items:
            return
        now = datetime.now(UTC)
        async with self._database.session() as session, session.begin():
            for key, value in items:
                await session.merge(KVEntry(key=key, value=value, updated_at=now))

    async def close(self) -> None:
        await self._database.close()


class WriteBehind:
    """Bounded queue that commits whatever is ready as one transaction."""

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
