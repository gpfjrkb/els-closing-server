from pathlib import Path

import pytest

from els_server.accounts import AccountError, AccountRegistry
from els_server.db import Database


def sqlite_url(tmp_path: Path) -> str:
    return f"sqlite+aiosqlite:///{(tmp_path / 'db.sqlite3').as_posix()}"


async def make_registry(
    tmp_path: Path,
    *,
    registration: bool = True,
    max_accounts: int = 4,
) -> tuple[AccountRegistry, Database]:
    database = Database(sqlite_url(tmp_path))
    await database.create_schema()
    registry = AccountRegistry(database, registration_enabled=registration, max_accounts=max_accounts)
    return registry, database


async def test_create_and_authenticate(tmp_path: Path) -> None:
    registry, database = await make_registry(tmp_path)
    account = await registry.create("tester")
    identity = await registry.authenticate("tester", account["token"])
    assert identity.id == account["id"]
    with pytest.raises(AccountError, match="bad_credentials"):
        await registry.authenticate("tester", "x" * 32)
    await database.close()


async def test_register_issues_working_session(tmp_path: Path) -> None:
    registry, database = await make_registry(tmp_path)
    issued = await registry.register("alice", "password123")
    identity = await registry.authenticate("alice", issued.token)
    assert identity.name == "alice"
    with pytest.raises(AccountError, match="name_taken"):
        await registry.register("alice", "password123")
    await database.close()


async def test_password_login(tmp_path: Path) -> None:
    registry, database = await make_registry(tmp_path)
    await registry.register("bob", "password123")
    issued = await registry.password_login("bob", "password123")
    assert issued.token
    with pytest.raises(AccountError, match="bad_credentials"):
        await registry.password_login("bob", "wrong-password")
    await database.close()


async def test_registration_capacity(tmp_path: Path) -> None:
    registry, database = await make_registry(tmp_path, max_accounts=2)
    await registry.create("one")
    await registry.create("two")
    with pytest.raises(AccountError, match="registration_full"):
        await registry.register("three", "password123")
    await database.close()


async def test_invalid_name_and_password(tmp_path: Path) -> None:
    registry, database = await make_registry(tmp_path)
    with pytest.raises(AccountError, match="invalid_name"):
        await registry.create("Bad Name")
    with pytest.raises(AccountError, match="invalid_password"):
        await registry.register("valid", "short")
    await database.close()
