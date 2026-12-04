import asyncio

from els_server.world import World


async def test_same_shard_serializes() -> None:
    world = World()
    order: list[int] = []

    async def job(number: int) -> int:
        order.append(number)
        await asyncio.sleep(0)
        return number

    results = await asyncio.gather(
        world.run("a", lambda state: job(1)),
        world.run("a", lambda state: job(2)),
    )
    assert results == [1, 2]
    assert order == [1, 2]


async def test_different_shards_run_concurrently() -> None:
    world = World()
    started = asyncio.Event()
    release = asyncio.Event()

    async def slow(state: dict[str, object]) -> str:
        started.set()
        await release.wait()
        return "slow"

    async def fast(state: dict[str, object]) -> str:
        return "fast"

    task = asyncio.create_task(world.run("a", slow))
    await started.wait()
    assert await asyncio.wait_for(world.run("b", fast), timeout=1.0) == "fast"
    release.set()
    assert await task == "slow"
