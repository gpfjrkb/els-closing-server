"""Runtime key/value table used by the skeleton smoke path."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import DateTime, LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base
from .engine import Database


class KVEntry(Base):
    __tablename__ = "kv"

    key: Mapped[str] = mapped_column(String(255), primary_key=True)
    value: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class KVRepository:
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
