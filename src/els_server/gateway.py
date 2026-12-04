"""Connection gateway: TLS, frame loop, session attachment and dispatch."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import socket
import ssl
from typing import Protocol

from .config import ServerConfig
from .domain import Command, Context, HandlerRegistry
from .protocol import Event, FrameStream, Keys, ProtocolError, welcome_event
from .session import Session, SessionRegistry

logger = logging.getLogger(__name__)


class Authenticator(Protocol):
    """Resolve the first event of a connection to an account name."""

    async def authenticate(self, connection_id: str, event: Event) -> str | None: ...


class DevAuthenticator:
    """Local-only placeholder: one account per connection."""

    async def authenticate(self, connection_id: str, event: Event) -> str | None:
        return connection_id


class RejectAllAuthenticator:
    """Safe default until the real handshake is ported."""

    async def authenticate(self, connection_id: str, event: Event) -> str | None:
        return None


def build_ssl_context(config: ServerConfig) -> ssl.SSLContext | None:
    if config.tls_cert is None:
        return None
    if config.tls_key is None:
        raise ValueError("tls_key 缺失")
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(certfile=config.tls_cert, keyfile=config.tls_key)
    return context


class Gateway:
    def __init__(
        self,
        config: ServerConfig,
        *,
        sessions: SessionRegistry,
        handlers: HandlerRegistry,
        context: Context,
        authenticator: Authenticator,
        ssl_context: ssl.SSLContext | None = None,
        send_welcome: bool = False,
    ) -> None:
        self._config = config
        self._sessions = sessions
        self._handlers = handlers
        self._context = context
        self._authenticator = authenticator
        self._ssl_context = ssl_context
        self._send_welcome = send_welcome
        self._keys = Keys(config.mac_key, config.encryption_key)
        self._server: asyncio.AbstractServer | None = None
        self._connections: set[asyncio.Task[None]] = set()
        self._next_id = 0
        self._closing = False

    async def start(self) -> tuple[str, int]:
        options: dict[str, object] = {"limit": 65536, "backlog": self._config.max_connections}
        if self._ssl_context is not None:
            options["ssl"] = self._ssl_context
            options["ssl_handshake_timeout"] = self._config.frame_timeout
        self._server = await asyncio.start_server(
            self._accept,
            self._config.host,
            self._config.port,
            **options,
        )
        address = self._server.sockets[0].getsockname()
        return str(address[0]), int(address[1])

    async def stop(self) -> None:
        self._closing = True
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None
        tasks = list(self._connections)
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def _accept(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        if self._closing or len(self._connections) >= self._config.max_connections:
            writer.close()
            return
        self._next_id += 1
        connection_id = self._next_id
        task = asyncio.create_task(self._handle(reader, writer, connection_id), name=f"connection-{connection_id}")
        self._connections.add(task)
        task.add_done_callback(self._connections.discard)

    async def _handle(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        connection_id: int,
    ) -> None:
        session: Session | None = None
        stream = FrameStream(
            reader,
            writer,
            self._keys,
            idle_timeout=self._config.idle_timeout,
            frame_timeout=self._config.frame_timeout,
        )
        try:
            sock = writer.get_extra_info("socket")
            if sock is not None:
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            if self._send_welcome:
                await stream.write_event(welcome_event(self._keys, 0))
            while True:
                event = await stream.read_event()
                if session is None:
                    account = await self._authenticator.authenticate(str(connection_id), event)
                    if account is None:
                        logger.warning("authentication_rejected", extra={"fields": {"connection": connection_id}})
                        return
                    session = await self._sessions.attach(account, session_id=f"conn-{connection_id}")
                command = Command(
                    kind=event.kind,
                    payload=event.payload,
                    account=session.account,
                    session_id=session.id,
                    sequence=stream.last_sequence,
                )
                replies = await session.dispatch(
                    lambda command=command: self._handlers.dispatch(command, self._context)
                )
                for reply in replies:
                    await stream.write_event(Event(kind=reply.kind, payload=reply.payload, payload_mode=reply.mode))
        except asyncio.IncompleteReadError, ConnectionError, TimeoutError:
            return
        except ProtocolError as error:
            logger.warning(
                "protocol_error",
                extra={"fields": {"connection": connection_id, "error": str(error)}},
            )
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("connection_error", extra={"fields": {"connection": connection_id}})
        finally:
            try:
                if session is not None:
                    await self._sessions.detach(session)
            finally:
                writer.close()
                with contextlib.suppress(OSError):
                    await writer.wait_closed()
