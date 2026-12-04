"""Bounded JSON handshake sent before the encrypted frame layer.

Wire format: ``ELS-FRIENDS/1\\n`` + big-endian uint16 length + JSON object.
"""

from __future__ import annotations

import asyncio
import json
import struct

MAGIC = b"ELS-FRIENDS/1\n"
MAX_AUTH_BYTES = 2048


async def read_json(reader: asyncio.StreamReader, *, timeout: float) -> dict[str, object]:
    async with asyncio.timeout(timeout):
        if await reader.readexactly(len(MAGIC)) != MAGIC:
            raise ValueError("Invalid friends tunnel protocol")
        size = struct.unpack(">H", await reader.readexactly(2))[0]
        if not 1 <= size <= MAX_AUTH_BYTES:
            raise ValueError("Invalid friends authentication size")
        document = json.loads((await reader.readexactly(size)).decode("utf8"))
    if type(document) is not dict:
        raise ValueError("Invalid friends authentication document")
    return document


async def write_json(writer: asyncio.StreamWriter, document: dict[str, object], *, timeout: float) -> None:
    body = json.dumps(document, separators=(",", ":")).encode("utf8")
    if not 1 <= len(body) <= MAX_AUTH_BYTES:
        raise ValueError("Friends authentication response too large")
    writer.write(MAGIC + struct.pack(">H", len(body)) + body)
    await asyncio.wait_for(writer.drain(), timeout)
