"""Composition root and lifecycle."""

from __future__ import annotations

from .accounts import AccountRegistry
from .config import ServerConfig
from .db import Database, KVRepository, WriteBehind
from .domain import PING_KIND, Context, HandlerRegistry, ping
from .gateway import Gateway, build_ssl_context
from .observability import Metrics
from .session import SessionRegistry
from .world import Scheduler, World


class Application:
    def __init__(self, config: ServerConfig) -> None:
        self.config = config
        self.metrics = Metrics()
        self.database = Database(config.database_url)
        self.repository = KVRepository(self.database)
        self.storage = WriteBehind(self.repository)
        self.accounts = AccountRegistry(
            self.database,
            registration_enabled=config.registration_enabled,
            max_accounts=config.max_registered_accounts,
        )
        self.world = World()
        self.scheduler = Scheduler()
        self.sessions = SessionRegistry()
        self.handlers = HandlerRegistry()
        self.handlers.register(PING_KIND, ping)
        self.context = Context(world=self.world, storage=self.storage, metrics=self.metrics)
        self.gateway = Gateway(
            config,
            accounts=self.accounts,
            sessions=self.sessions,
            handlers=self.handlers,
            context=self.context,
            ssl_context=build_ssl_context(config),
        )

    async def start(self) -> tuple[str, int]:
        if self.config.auto_create_schema:
            await self.database.create_schema()
        await self.storage.start()
        return await self.gateway.start()

    async def stop(self) -> None:
        await self.gateway.stop()
        await self.sessions.close()
        await self.scheduler.close()
        await self.world.close()
        await self.storage.close()
