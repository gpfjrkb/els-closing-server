import asyncio
import struct
from pathlib import Path

from els_server.app import Application
from els_server.config import ServerConfig
from els_server.domain import PING_KIND
from els_server.friends_wire import read_json, write_json
from els_server.protocol import (
    BOOTSTRAP_KEYS,
    Event,
    decode_event,
    decode_frame,
    encode_event,
    encode_frame,
    read_welcome,
)


def sqlite_url(tmp_path: Path) -> str:
    return f"sqlite+aiosqlite:///{(tmp_path / 'db.sqlite3').as_posix()}"


async def read_frame(reader: asyncio.StreamReader) -> bytes:
    header = await asyncio.wait_for(reader.readexactly(8), timeout=2.0)
    length = struct.unpack_from("<I", header)[0]
    body = await asyncio.wait_for(reader.readexactly(length - 8), timeout=2.0)
    return header + body


async def json_exchange(host: str, port: int, document: dict[str, object]) -> dict[str, object]:
    reader, writer = await asyncio.open_connection(host, port)
    try:
        await write_json(writer, document, timeout=2.0)
        return await read_json(reader, timeout=2.0)
    finally:
        writer.close()
        await writer.wait_closed()


async def test_handshake_welcome_and_ping(tmp_path: Path) -> None:
    config = ServerConfig(
        host="127.0.0.1",
        port=0,
        database_url=sqlite_url(tmp_path),
        auto_create_schema=True,
        log_level="WARNING",
        log_json=False,
    )
    application = Application(config)
    host, port = await application.start()
    account = await application.accounts.create("tester")
    writer = None
    try:
        reader, writer = await asyncio.open_connection(host, port)
        await write_json(writer, {"name": "tester", "token": account["token"]}, timeout=2.0)
        reply = await read_json(reader, timeout=2.0)
        assert reply["ok"] is True
        assert reply["account_id"] == account["id"]
        assert reply["probe_port"] == config.probe_port

        welcome_frame = decode_frame(await read_frame(reader), BOOTSTRAP_KEYS)
        spi, session_keys = read_welcome(decode_event(welcome_frame.plaintext))

        writer.write(
            encode_frame(
                encode_event(Event(kind=PING_KIND, payload=b"ping")),
                session_keys,
                spi=spi,
                sequence=1,
            )
        )
        await writer.drain()

        response_frame = decode_frame(await read_frame(reader), session_keys, expected_sequence=2)
        event = decode_event(response_frame.plaintext)
        assert event.kind == PING_KIND
        assert event.payload == b"ping"
    finally:
        if writer is not None:
            writer.close()
            await writer.wait_closed()
        await application.stop()


async def test_bad_token_is_rejected(tmp_path: Path) -> None:
    config = ServerConfig(
        host="127.0.0.1",
        port=0,
        database_url=sqlite_url(tmp_path),
        auto_create_schema=True,
        log_level="WARNING",
        log_json=False,
    )
    application = Application(config)
    host, port = await application.start()
    try:
        await application.accounts.create("tester")
        reply = await json_exchange(host, port, {"name": "tester", "token": "x" * 32})
        assert reply == {"ok": False}
    finally:
        await application.stop()


async def test_account_api_status_register_login_resume(tmp_path: Path) -> None:
    config = ServerConfig(
        host="127.0.0.1",
        port=0,
        database_url=sqlite_url(tmp_path),
        auto_create_schema=True,
        registration_enabled=True,
        log_level="WARNING",
        log_json=False,
    )
    application = Application(config)
    host, port = await application.start()
    try:
        status = await json_exchange(host, port, {"op": "status"})
        assert status == {"ok": True, "api_version": 1, "registration_enabled": True}

        registered = await json_exchange(
            host,
            port,
            {"op": "register", "name": "alice", "password": "password123"},
        )
        assert registered["ok"] is True
        assert registered["name"] == "alice"
        assert registered["token"]

        logged_in = await json_exchange(
            host,
            port,
            {"op": "login", "name": "alice", "password": "password123"},
        )
        assert logged_in["ok"] is True
        assert logged_in["token"]

        resumed = await json_exchange(
            host,
            port,
            {"op": "resume", "name": "alice", "token": registered["token"]},
        )
        assert resumed == {"ok": True, "account_id": registered["account_id"], "name": "alice"}
    finally:
        await application.stop()


async def test_unported_role_is_rejected(tmp_path: Path) -> None:
    config = ServerConfig(
        host="127.0.0.1",
        port=0,
        database_url=sqlite_url(tmp_path),
        auto_create_schema=True,
        log_level="WARNING",
        log_json=False,
    )
    application = Application(config)
    host, port = await application.start()
    account = await application.accounts.create("tester")
    try:
        reply = await json_exchange(
            host,
            port,
            {
                "name": "tester",
                "token": account["token"],
                "role": "relay",
                "relay_control_version": 1,
            },
        )
        assert reply == {"ok": False, "error": "unsupported_role"}
    finally:
        await application.stop()
