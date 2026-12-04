import asyncio
from pathlib import Path

from els_server.app import Application
from els_server.config import ServerConfig
from els_server.domain import PING_KIND
from els_server.protocol import Event, FrameReader, Keys, decode_event, decode_frame, encode_event, encode_frame


async def test_ping_roundtrip(tmp_path: Path) -> None:
    config = ServerConfig(
        host="127.0.0.1",
        port=0,
        database_url=f"sqlite+aiosqlite:///{(tmp_path / 'db.sqlite3').as_posix()}",
        auto_create_schema=True,
        dev_mode=True,
        log_level="WARNING",
        log_json=False,
    )
    application = Application(config)
    host, port = await application.start()
    keys = Keys(config.mac_key, config.encryption_key)
    writer = None
    try:
        reader, writer = await asyncio.open_connection(host, port)
        writer.write(encode_frame(encode_event(Event(kind=PING_KIND, payload=b"ping")), keys, sequence=1))
        await writer.drain()

        frame_reader = FrameReader()
        reply = None
        while reply is None:
            chunk = await asyncio.wait_for(reader.read(4096), timeout=2.0)
            assert chunk
            frames = frame_reader.feed(chunk)
            if frames:
                reply = frames[0]
        event = decode_event(decode_frame(reply, keys).plaintext)
        assert event.kind == PING_KIND
        assert event.payload == b"ping"
    finally:
        if writer is not None:
            writer.close()
            await writer.wait_closed()
        await application.stop()
