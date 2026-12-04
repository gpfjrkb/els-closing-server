from pathlib import Path

from els_server.storage import Database, SqlAlchemyRepository, WriteBehind


def sqlite_url(tmp_path: Path) -> str:
    return f"sqlite+aiosqlite:///{(tmp_path / 'db.sqlite3').as_posix()}"


async def test_repository_roundtrip(tmp_path: Path) -> None:
    database = Database(sqlite_url(tmp_path))
    await database.create_schema()
    repository = SqlAlchemyRepository(database)
    await repository.put_many([("a", b"1"), ("b", b"2")])
    assert await repository.get("a") == b"1"
    assert await repository.get("b") == b"2"
    assert await repository.get("missing") is None
    await repository.close()


async def test_write_behind_flushes_on_close(tmp_path: Path) -> None:
    database = Database(sqlite_url(tmp_path))
    await database.create_schema()
    repository = SqlAlchemyRepository(database)
    write_behind = WriteBehind(repository)
    await write_behind.start()
    await write_behind.submit("a", b"1")
    await write_behind.submit("b", b"2")
    await write_behind.flush()
    assert await repository.get("a") == b"1"
    await write_behind.submit("c", b"3")
    await write_behind.close()

    reopened = Database(sqlite_url(tmp_path))
    reopened_repository = SqlAlchemyRepository(reopened)
    assert await reopened_repository.get("c") == b"3"
    await reopened_repository.close()
