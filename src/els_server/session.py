"""Per-account serial execution.

Every account owns one mailbox. Commands for the same account run in arrival
order; different accounts run concurrently. This is the seam that replaces the
original global business worker.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, TypeVar

T = TypeVar("T")
Job = Callable[[], Awaitable[T]]


class Mailbox:
    """FIFO of coroutine factories executed by one worker task."""

    def __init__(self, name: str, *, capacity: int = 256) -> None:
        self.name = name
        self._queue: asyncio.Queue[tuple[Job[Any] | None, asyncio.Future[Any] | None]] = asyncio.Queue(maxsize=capacity)
        self._task: asyncio.Task[None] | None = None
        self._closed = False

    async def start(self) -> None:
        if self._task is not None:
            raise RuntimeError("mailbox 已启动")
        self._task = asyncio.create_task(self._run(), name=f"mailbox-{self.name}")

    async def submit(self, job: Job[T]) -> T:
        if self._closed:
            raise RuntimeError("mailbox 已关闭")
        future: asyncio.Future[T] = asyncio.get_running_loop().create_future()
        await self._queue.put((job, future))
        return await future

    async def _run(self) -> None:
        while True:
            job, future = await self._queue.get()
            if job is None:
                self._queue.task_done()
                return
            try:
                result = await job()
            except asyncio.CancelledError:
                if future is not None and not future.done():
                    future.cancel()
                raise
            except Exception as error:
                if future is not None and not future.done():
                    future.set_exception(error)
            else:
                if future is not None and not future.done():
                    future.set_result(result)
            finally:
                self._queue.task_done()

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._task is None:
            return
        await self._queue.put((None, None))
        await self._task


@dataclass(slots=True)
class Session:
    id: str
    account: str
    mailbox: Mailbox = field(default_factory=Mailbox)

    async def dispatch(self, job: Job[T]) -> T:
        return await self.mailbox.submit(job)

    async def close(self) -> None:
        await self.mailbox.close()


class SessionConflict(RuntimeError):
    """Raised when an account already has an attached session."""


class SessionRegistry:
    """At most one session per account."""

    def __init__(self) -> None:
        self._sessions: dict[str, Session] = {}
        self._lock = asyncio.Lock()

    async def attach(self, account: str, *, session_id: str) -> Session:
        async with self._lock:
            if account in self._sessions:
                raise SessionConflict(account)
            session = Session(id=session_id, account=account, mailbox=Mailbox(session_id))
            await session.mailbox.start()
            self._sessions[account] = session
            return session

    async def detach(self, session: Session) -> None:
        async with self._lock:
            if self._sessions.get(session.account) is session:
                del self._sessions[session.account]
        await session.close()

    def get(self, account: str) -> Session | None:
        return self._sessions.get(account)

    async def close(self) -> None:
        async with self._lock:
            sessions = list(self._sessions.values())
            self._sessions.clear()
        for session in sessions:
            await session.close()
