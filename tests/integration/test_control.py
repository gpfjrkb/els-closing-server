from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI

from els_server.control import create_app


@pytest.fixture
async def app(tmp_path: Path) -> AsyncIterator[FastAPI]:
    application = create_app(
        database_url=f"sqlite+aiosqlite:///{(tmp_path / 'db.sqlite3').as_posix()}",
        api_key="secret",
    )
    yield application
    await application.state.database.close()


async def get(app: FastAPI, path: str, headers: dict[str, str] | None = None) -> httpx.Response:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        return await client.get(path, headers=headers)


async def test_healthz(app: FastAPI) -> None:
    response = await get(app, "/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_readyz(app: FastAPI) -> None:
    response = await get(app, "/readyz")
    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


async def test_status(app: FastAPI) -> None:
    response = await get(app, "/api/v1/status")
    assert response.status_code == 200
    body = response.json()
    assert body["version"]
    assert "uptime_seconds" in body


async def test_admin_requires_api_key(app: FastAPI) -> None:
    assert (await get(app, "/api/v1/admin/ping")).status_code == 401
    response = await get(app, "/api/v1/admin/ping", headers={"X-API-Key": "secret"})
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
