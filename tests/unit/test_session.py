import asyncio

import pytest

from els_server.session import SessionConflict, SessionRegistry


async def test_mailbox_serializes_same_account() -> None:
    registry = SessionRegistry()
    session = await registry.attach("alice", session_id="1")
    order: list[tuple[str, int]] = []

    async def job(number: int) -> int:
        order.append(("start", number))
        await asyncio.sleep(0)
        order.append(("end", number))
        return number

    results = await asyncio.gather(*(session.dispatch(lambda number=number: job(number)) for number in range(5)))
    assert results == [0, 1, 2, 3, 4]
    assert order == [item for number in range(5) for item in (("start", number), ("end", number))]
    await registry.close()


async def test_mailbox_propagates_errors() -> None:
    registry = SessionRegistry()
    session = await registry.attach("bob", session_id="2")

    async def fail() -> None:
        raise ValueError("boom")

    with pytest.raises(ValueError, match="boom"):
        await session.dispatch(fail)
    await registry.close()


async def test_registry_rejects_duplicate_account() -> None:
    registry = SessionRegistry()
    await registry.attach("carol", session_id="3")
    with pytest.raises(SessionConflict):
        await registry.attach("carol", session_id="4")
    await registry.close()
