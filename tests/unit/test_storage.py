from pathlib import Path

from els_server.storage import SqliteRepository, WriteBehind


async def test_repository_roundtrip(tmp_path: Path) -> None:
    repository = SqliteRepository(tmp_path / "db.sqlite3")
    await repository.put_many([("a", b"1"), ("b", b"2")])
    assert await repository.get("a") == b"1"
    assert await repository.get("b") == b"2"
    assert await repository.get("missing") is None
    await repository.close()


async def test_write_behind_flushes_on_close(tmp_path: Path) -> None:
    path = tmp_path / "db.sqlite3"
    repository = SqliteRepository(path)
    write_behind = WriteBehind(repository)
    await write_behind.start()
    await write_behind.submit("a", b"1")
    await write_behind.submit("b", b"2")
    await write_behind.flush()
    assert await repository.get("a") == b"1"
    await write_behind.submit("c", b"3")
    await write_behind.close()

    reopened = SqliteRepository(path)
    assert await reopened.get("c") == b"3"
    await reopened.close()
