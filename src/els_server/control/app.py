"""FastAPI control plane.

This process is separate from the game gateway: HTTP/JSON for operators and
future player self-service, sharing the same SQLAlchemy database.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI

from .. import __version__
from ..config import ConfigError, ServerConfig
from ..observability import Metrics, configure_logging
from ..storage import Database
from .routes import health, status


def create_app(*, database_url: str, api_key: str = "") -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        yield
        await app.state.database.close()

    app = FastAPI(title="els-control", version=__version__, lifespan=lifespan)
    app.state.database = Database(database_url)
    app.state.metrics = Metrics()
    app.state.api_key = api_key
    app.state.started_at = time.monotonic()
    app.include_router(health.router)
    app.include_router(status.router)
    return app


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="els-control")
    parser.add_argument("--config", type=Path, default=Path("config/server.toml"))
    parser.add_argument("--host", default=os.environ.get("ELS_CONTROL_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("ELS_CONTROL_PORT", "18765")))
    parser.add_argument("--api-key", default=os.environ.get("ELS_CONTROL_API_KEY", ""))
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = _parse_args(argv)
    try:
        config = ServerConfig.load(args.config)
    except ConfigError as error:
        print(f"配置错误: {error}", file=sys.stderr)
        return 2
    configure_logging(config.log_level, json_output=config.log_json)
    application = create_app(database_url=config.database_url, api_key=args.api_key)
    uvicorn.run(application, host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
