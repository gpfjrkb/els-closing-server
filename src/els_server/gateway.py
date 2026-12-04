"""Connection gateway: JSON handshake, account auth, welcome key rotation, frames."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import secrets
import socket
import ssl

from .accounts import AccountError, AccountRegistry, Identity, RateLimiter
from .config import ServerConfig
from .domain import Command, Context, HandlerRegistry
from .friends_wire import read_json, write_json
from .protocol import Event, FrameStream, Keys, ProtocolError
from .session import Session, SessionRegistry

logger = logging.getLogger(__name__)

NATIVE_FIELDS = (
    frozenset({"name", "token"}),
    frozenset({"name", "token", "role"}),
    frozenset({"name", "token", "role", "relay_control_version"}),
)
ROLES = frozenset({"relay", "client-notices"})
OP_ERRORS = frozenset(
    {"invalid_name", "invalid_password", "name_taken", "registration_full", "bad_credentials", "rate_limited"}
)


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
        accounts: AccountRegistry,
        sessions: SessionRegistry,
        handlers: HandlerRegistry,
        context: Context,
        ssl_context: ssl.SSLContext | None = None,
    ) -> None:
        self._config = config
        self._accounts = accounts
        self._sessions = sessions
        self._handlers = handlers
        self._context = context
        self._ssl_context = ssl_context
        self._bootstrap_keys = Keys(config.mac_key, config.encryption_key)
        self._rate = RateLimiter()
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
        try:
            sock = writer.get_extra_info("socket")
            if sock is not None:
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            try:
                document = await read_json(reader, timeout=self._config.authentication_timeout)
            except asyncio.IncompleteReadError, TimeoutError, ValueError, OSError:
                return

            peer = writer.get_extra_info("peername")
            host = peer[0] if peer else ""
            if "op" in document:
                reply = await self._account_api(document, host)
                await write_json(writer, reply, timeout=self._config.write_timeout)
                return

            identity, role = await self._native_auth(document)
            if identity is None:
                await write_json(writer, {"ok": False}, timeout=self._config.write_timeout)
                return
            if role is not None:
                # relay/client-notices exist in the original but are not ported yet.
                logger.info("role_not_ported", extra={"fields": {"connection": connection_id, "role": role}})
                await write_json(
                    writer,
                    {"ok": False, "error": "unsupported_role"},
                    timeout=self._config.write_timeout,
                )
                return

            await write_json(writer, self._auth_ok(identity), timeout=self._config.write_timeout)
            session = await self._sessions.attach(identity.name, session_id=f"conn-{connection_id}")

            keys = Keys(secrets.token_bytes(8), secrets.token_bytes(8))
            spi = secrets.randbelow(65535) + 1
            stream = FrameStream(
                reader,
                writer,
                self._bootstrap_keys,
                idle_timeout=self._config.idle_timeout,
                frame_timeout=self._config.frame_timeout,
            )
            await stream.write_welcome(keys, spi, timeout=self._config.write_timeout)
            stream.switch(keys, spi=spi, out_sequence=2, in_sequence=1)

            while True:
                event = await stream.read_event()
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

    async def _native_auth(self, document: dict[str, object]) -> tuple[Identity | None, str | None]:
        if frozenset(document) not in NATIVE_FIELDS:
            return None, None
        role = document.get("role")
        if role is not None and (not isinstance(role, str) or role not in ROLES):
            return None, None
        if "relay_control_version" in document:
            version = document["relay_control_version"]
            if role != "relay" or type(version) is not int or version != 1:
                return None, None
        try:
            identity = await self._accounts.authenticate(document.get("name"), document.get("token"))
        except AccountError:
            return None, None
        return identity, role if isinstance(role, str) else None

    def _auth_ok(self, identity: Identity) -> dict[str, object]:
        return {
            "ok": True,
            "account_id": identity.id,
            "probe_port": self._config.probe_port,
            "relay_version": 1,
            "relay_control_version": 1,
            "pvp_support_version": 1,
        }

    async def _account_api(self, document: dict[str, object], host: str) -> dict[str, object]:
        op = document.get("op")
        if op == "status" and set(document) == {"op"}:
            return await self._accounts.status()
        if op == "resume" and set(document) == {"op", "name", "token"}:
            if not self._rate.allow(host, "resume"):
                return {"ok": False, "error": "rate_limited"}
            try:
                identity = await self._accounts.authenticate(document["name"], document["token"])
            except AccountError:
                return {"ok": False, "error": "bad_credentials"}
            return {"ok": True, "account_id": identity.id, "name": identity.name}
        if op in ("register", "login") and set(document) == {"op", "name", "password"}:
            if not self._rate.allow(host, str(op)):
                return {"ok": False, "error": "rate_limited"}
            if op == "register" and not self._config.registration_enabled:
                return {"ok": False, "error": "registration_closed"}
            try:
                if op == "register":
                    issued = await self._accounts.register(document["name"], document["password"])
                else:
                    issued = await self._accounts.password_login(document["name"], document["password"])
            except AccountError as error:
                code = str(error)
                if code not in OP_ERRORS:
                    code = "invalid_request"
                return {"ok": False, "error": code}
            return {
                "ok": True,
                "api_version": 1,
                "account_id": issued.account_id,
                "name": issued.name,
                "token": issued.token,
                "expires": issued.expires,
            }
        return {"ok": False, "error": "invalid_request"}
