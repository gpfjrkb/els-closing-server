"""Command/reply types and the handler registry.

Domain modules register one handler per wire ``kind``. Handlers are synchronous
from the caller's perspective and run inside the owning session mailbox.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass

from .observability import Metrics
from .storage import WriteBehind
from .world import World

PING_KIND = 0xFFFF
"""Skeleton-only system kind; remove or renumber when porting real handlers."""


@dataclass(frozen=True, slots=True)
class Command:
    kind: int
    payload: bytes
    account: str
    session_id: str
    sequence: int = 0


@dataclass(frozen=True, slots=True)
class Reply:
    kind: int
    payload: bytes = b""
    mode: int = 0


@dataclass(slots=True)
class Context:
    world: World
    storage: WriteBehind
    metrics: Metrics


Handler = Callable[[Command, Context], Awaitable[Sequence[Reply]]]


class UnknownCommand(KeyError):
    """Raised when no handler is registered for a wire kind."""


class HandlerRegistry:
    def __init__(self) -> None:
        self._handlers: dict[int, Handler] = {}

    def register(self, kind: int, handler: Handler) -> None:
        if kind in self._handlers:
            raise ValueError(f"handler 重复注册: {kind:#x}")
        self._handlers[kind] = handler

    async def dispatch(self, command: Command, context: Context) -> Sequence[Reply]:
        handler = self._handlers.get(command.kind)
        if handler is None:
            raise UnknownCommand(command.kind)
        return await handler(command, context)

    def kinds(self) -> tuple[int, ...]:
        return tuple(sorted(self._handlers))


async def ping(command: Command, context: Context) -> Sequence[Reply]:
    """Skeleton system handler: echo the payload back to the sender."""
    context.metrics.incr("domain.ping")
    return (Reply(kind=command.kind, payload=command.payload),)
