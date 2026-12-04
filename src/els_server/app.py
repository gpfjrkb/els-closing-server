"""Composition root and lifecycle."""

from __future__ import annotations

from .config import ServerConfig
from .domain import PING_KIND, Context, HandlerRegistry, ping
from .gateway import Authenticator, DevAuthenticator, Gateway, RejectAllAuthenticator, build_ssl_context
from .observability import Metrics
from .session import SessionRegistry
from .storage import Database, SqlAlchemyRepository, WriteBehind
from .world import Scheduler, World


class Application:
    def __init__(self, config: ServerConfig) -> None:
        self.config = config
        self.metrics = Metrics()
        self.database = Database(config.database_url)
        self.repository = SqlAlchemyRepository(self.database)
        self.storage = WriteBehind(self.repository)
        self.world = World()
        self.scheduler = Scheduler()
        self.sessions = SessionRegistry()
        self.handlers = HandlerRegistry()
        self.handlers.register(PING_KIND, ping)
        self.context = Context(world=self.world, storage=self.storage, metrics=self.metrics)
        authenticator: Authenticator = DevAuthenticator() if config.dev_mode else RejectAllAuthenticator()
        self.gateway = Gateway(
            config,
            sessions=self.sessions,
            handlers=self.handlers,
            context=self.context,
            authenticator=authenticator,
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
