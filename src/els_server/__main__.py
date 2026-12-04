"""python -m els_server --config config/server.toml"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import signal
import sys
from collections.abc import Sequence
from pathlib import Path

from .accounts import AccountError, AccountRegistry
from .app import Application
from .config import ConfigError, ServerConfig
from .db import Database
from .observability import configure_logging

logger = logging.getLogger("els_server")


async def create_account(config: ServerConfig, name: str) -> int:
    database = Database(config.database_url)
    try:
        if config.auto_create_schema:
            await database.create_schema()
        registry = AccountRegistry(
            database,
            registration_enabled=config.registration_enabled,
            max_accounts=config.max_registered_accounts,
        )
        result = await registry.create(name)
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except AccountError as error:
        print(f"创建账号失败: {error}", file=sys.stderr)
        return 2
    finally:
        await database.close()


async def serve(config: ServerConfig) -> None:
    configure_logging(config.log_level, json_output=config.log_json)
    application = Application(config)
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop.set)
        except NotImplementedError, RuntimeError:
            signal.signal(sig, lambda *_: loop.call_soon_threadsafe(stop.set))

    host, port = await application.start()
    logger.info("listening", extra={"fields": {"host": host, "port": port}})
    try:
        await stop.wait()
    finally:
        try:
            await asyncio.wait_for(application.stop(), config.shutdown_timeout)
        except TimeoutError:
            logger.error("shutdown_timeout", extra={"fields": {"timeout": config.shutdown_timeout}})
        logger.info("stopped")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="els_server")
    parser.add_argument("--config", type=Path, default=Path("config/server.toml"))
    parser.add_argument("--check", action="store_true", help="只校验配置并退出")
    parser.add_argument("--create-account", metavar="NAME", help="创建账号并打印 token")
    args = parser.parse_args(argv)
    try:
        config = ServerConfig.load(args.config)
    except ConfigError as error:
        print(f"配置错误: {error}", file=sys.stderr)
        return 2
    if args.check:
        print(config.describe())
        return 0
    if args.create_account:
        return asyncio.run(create_account(config, args.create_account))
    try:
        asyncio.run(serve(config))
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
