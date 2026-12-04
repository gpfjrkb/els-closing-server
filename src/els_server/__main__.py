"""python -m els_server --config config/server.toml"""

from __future__ import annotations

import argparse
import asyncio
import logging
import signal
import sys
from collections.abc import Sequence
from pathlib import Path

from .app import Application
from .config import ConfigError, ServerConfig
from .observability import configure_logging

logger = logging.getLogger("els_server")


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
    logger.info("listening", extra={"fields": {"host": host, "port": port, "dev_mode": config.dev_mode}})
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
    args = parser.parse_args(argv)
    try:
        config = ServerConfig.load(args.config)
    except ConfigError as error:
        print(f"配置错误: {error}", file=sys.stderr)
        return 2
    if args.check:
        print(config.describe())
        return 0
    try:
        asyncio.run(serve(config))
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
