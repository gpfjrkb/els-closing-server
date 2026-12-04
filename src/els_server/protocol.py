"""Wire protocol: secure frames, events and the welcome exchange.

The client build fixes this format. DES-CBC and truncated HMAC-MD5 are legacy
but required for compatibility; a native codec can replace this module later
without changing the wire bytes.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import secrets
import struct
from dataclasses import dataclass

from Crypto.Cipher import DES

MIN_FRAME = 40
MAX_FRAME = 1024 * 1024


class ProtocolError(ValueError):
    """Raised for malformed or unauthenticated wire data."""


@dataclass(frozen=True, slots=True)
class Keys:
    mac: bytes
    encryption: bytes

    def __post_init__(self) -> None:
        if len(self.mac) != 8 or len(self.encryption) != 8:
            raise ProtocolError("协议密钥必须为 8 字节")


# Little-endian immediates at RVA 0x3a0cc90 in the client build.
BOOTSTRAP_KEYS = Keys(bytes.fromhex("c0d3bdc3b7ceb8b8"), bytes.fromhex("c7d8c4bfb5e9c0fd"))


@dataclass(frozen=True, slots=True)
class SecureFrame:
    sequence: int
    spi: int
    secure_sequence: int
    iv: bytes
    plaintext: bytes


@dataclass(frozen=True, slots=True)
class Event:
    event_id: int = 0
    performers: tuple[int, ...] = ()
    uid: int = 0xFFFFFFFFFFFFFFFF
    target_uid: int = 0xFFFFFFFFFFFFFFFF
    kind: int = 0
    payload: bytes = b""
    payload_mode: int = 0

    def __post_init__(self) -> None:
        if not 0 <= self.event_id <= 0xFFFFFFFF:
            raise ProtocolError("event_id 必须为 32 位")
        if not 0 <= self.kind <= 0xFFFF:
            raise ProtocolError("kind 必须为 16 位")


def unpad(data: bytes) -> bytes:
    if not data:
        raise ProtocolError("空 padding")
    count = data[-1]
    if count + 1 > len(data) or data[-count - 1 : -1] != bytes(range(1, count + 1)):
        raise ProtocolError("非法 padding")
    return data[: -count - 1]


def encode_frame(
    plaintext: bytes,
    keys: Keys,
    *,
    spi: int = 0,
    sequence: int = 1,
    secure_sequence: int | None = None,
    iv: bytes | None = None,
) -> bytes:
    iv = secrets.token_bytes(8) if iv is None else iv
    if len(iv) != 8:
        raise ProtocolError("IV 必须为 8 字节")
    padding = (7 - len(plaintext)) % 8
    padded = plaintext + bytes(range(1, padding + 1)) + bytes([padding])
    body = struct.pack("<HI", spi, sequence if secure_sequence is None else secure_sequence) + iv
    body += DES.new(keys.encryption, DES.MODE_CBC, iv).encrypt(padded)
    body += hmac.new(keys.mac, body, hashlib.md5).digest()[:10]
    return struct.pack("<II", len(body) + 8, sequence) + body


def decode_frame(wire: bytes, keys: Keys, *, expected_sequence: int | None = None) -> SecureFrame:
    if len(wire) < MIN_FRAME:
        raise ProtocolError("截断的安全帧")
    length, sequence = struct.unpack_from("<II", wire)
    if length != len(wire) or length > MAX_FRAME:
        raise ProtocolError("非法帧长度")
    if expected_sequence is not None and sequence != expected_sequence:
        raise ProtocolError("外层序列不匹配")
    body = wire[8:]
    expected_tag = hmac.new(keys.mac, body[:-10], hashlib.md5).digest()[:10]
    if not hmac.compare_digest(expected_tag, body[-10:]):
        raise ProtocolError("认证标签不匹配")
    spi, secure_sequence = struct.unpack_from("<HI", body)
    iv, ciphertext = body[6:14], body[14:-10]
    if not ciphertext or len(ciphertext) % 8:
        raise ProtocolError("非法 DES 密文长度")
    plaintext = unpad(DES.new(keys.encryption, DES.MODE_CBC, iv).decrypt(ciphertext))
    return SecureFrame(sequence, spi, secure_sequence, iv, plaintext)


class FrameReader:
    """Accumulate TCP chunks; chunk boundaries are not frame boundaries."""

    def __init__(self) -> None:
        self.buffer = bytearray()

    def feed(self, chunk: bytes) -> list[bytes]:
        self.buffer.extend(chunk)
        frames: list[bytes] = []
        while len(self.buffer) >= 8:
            length = struct.unpack_from("<I", self.buffer)[0]
            if not MIN_FRAME <= length <= MAX_FRAME:
                raise ProtocolError("非法缓冲帧长度")
            if len(self.buffer) < length:
                break
            frames.append(bytes(self.buffer[:length]))
            del self.buffer[:length]
        return frames


def encode_event(event: Event) -> bytes:
    data = struct.pack(">II", event.event_id, len(event.performers))
    data += b"".join(struct.pack(">Q", performer) for performer in event.performers)
    data += struct.pack(">QQHI", event.uid, event.target_uid, event.kind, len(event.payload))
    return data + (bytes([event.payload_mode]) + event.payload if event.payload else b"")


def decode_event(data: bytes) -> Event:
    if len(data) < 30:
        raise ProtocolError("截断的事件")
    event_id, count = struct.unpack_from(">II", data)
    offset = 8 + count * 8
    if offset + 22 > len(data):
        raise ProtocolError("截断的 performer 列表")
    performers = tuple(struct.unpack_from(">Q", data, 8 + index * 8)[0] for index in range(count))
    uid, target_uid, kind, size = struct.unpack_from(">QQHI", data, offset)
    offset += 22
    if len(data) != offset + size + (1 if size else 0):
        raise ProtocolError("非法事件长度")
    mode = data[offset] if size else 0
    return Event(event_id, performers, uid, target_uid, kind, data[offset + 1 :] if size else b"", mode)


def welcome_event(keys: Keys, spi: int) -> Event:
    payload = struct.pack(">HI", spi, 8) + keys.mac
    payload += struct.pack(">I", 8) + keys.encryption + struct.pack(">III", 1, 0, 0)
    return Event(0, kind=1, payload=payload)


def read_welcome(event: Event) -> tuple[int, Keys]:
    if event.event_id != 0 or event.kind != 1 or event.payload_mode != 0 or len(event.payload) != 38:
        raise ProtocolError("不支持的 welcome 事件")
    payload = event.payload
    if (
        struct.unpack_from(">I", payload, 2)[0] != 8
        or struct.unpack_from(">I", payload, 14)[0] != 8
        or payload[26:] != struct.pack(">III", 1, 0, 0)
    ):
        raise ProtocolError("不支持的 welcome 算法或密钥长度")
    return struct.unpack_from(">H", payload)[0], Keys(payload[6:14], payload[18:26])


class FrameStream:
    """Async frame/event stream over one connection."""

    def __init__(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        keys: Keys,
        *,
        spi: int = 0,
        out_sequence: int = 1,
        in_sequence: int = 1,
        idle_timeout: float = 300.0,
        frame_timeout: float = 15.0,
    ) -> None:
        self._reader = reader
        self._writer = writer
        self._keys = keys
        self._spi = spi
        self._out_sequence = out_sequence
        self._in_sequence = in_sequence
        self._idle_timeout = idle_timeout
        self._frame_timeout = frame_timeout
        self.last_sequence = 0

    def switch(self, keys: Keys, *, spi: int, out_sequence: int = 2, in_sequence: int = 1) -> None:
        """Rotate to the session keys after the welcome frame."""
        self._keys = keys
        self._spi = spi
        self._out_sequence = out_sequence
        self._in_sequence = in_sequence

    async def read_event(self) -> Event:
        header = await asyncio.wait_for(self._reader.readexactly(8), self._idle_timeout)
        length = struct.unpack_from("<I", header)[0]
        if not MIN_FRAME <= length <= MAX_FRAME:
            raise ProtocolError("非法帧长度")
        body = await asyncio.wait_for(self._reader.readexactly(length - 8), self._frame_timeout)
        frame = decode_frame(header + body, self._keys, expected_sequence=self._in_sequence)
        self._in_sequence += 1
        self.last_sequence = frame.sequence
        return decode_event(frame.plaintext)

    async def write_event(self, event: Event) -> None:
        wire = encode_frame(
            encode_event(event),
            self._keys,
            spi=self._spi,
            sequence=self._out_sequence,
        )
        self._out_sequence += 1
        self._writer.write(wire)
        await self._writer.drain()

    async def write_welcome(self, keys: Keys, spi: int, *, timeout: float) -> None:
        """The welcome frame is encrypted with the pre-negotiation keys."""
        wire = encode_frame(encode_event(welcome_event(keys, spi)), self._keys)
        self._writer.write(wire)
        await asyncio.wait_for(self._writer.drain(), timeout)
