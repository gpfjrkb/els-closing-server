import pytest

from els_server.protocol import (
    Event,
    FrameReader,
    Keys,
    ProtocolError,
    decode_event,
    decode_frame,
    encode_event,
    encode_frame,
    read_welcome,
    welcome_event,
)

KEYS = Keys(b"12345678", b"abcdefgh")
IV = b"ABCDEFGH"


def test_frame_roundtrip() -> None:
    wire = encode_frame(b"hello", KEYS, iv=IV, sequence=7)
    frame = decode_frame(wire, KEYS)
    assert frame.sequence == 7
    assert frame.plaintext == b"hello"


def test_frame_rejects_tampering() -> None:
    wire = bytearray(encode_frame(b"hello", KEYS, iv=IV, sequence=7))
    wire[12] ^= 0xFF
    with pytest.raises(ProtocolError):
        decode_frame(bytes(wire), KEYS)


def test_frame_rejects_bad_length() -> None:
    with pytest.raises(ProtocolError):
        decode_frame(b"short", KEYS)


def test_event_roundtrip() -> None:
    event = Event(
        event_id=0x202,
        performers=(1, 2),
        uid=3,
        target_uid=4,
        kind=0x1234,
        payload=b"abc",
        payload_mode=1,
    )
    assert decode_event(encode_event(event)) == event


def test_frame_reader_handles_split_chunks() -> None:
    wire = encode_frame(b"a" * 100, KEYS, iv=IV, sequence=1)
    reader = FrameReader()
    frames: list[bytes] = []
    for index in range(0, len(wire), 7):
        frames.extend(reader.feed(wire[index : index + 7]))
    assert frames == [wire]


def test_welcome_roundtrip() -> None:
    event = welcome_event(KEYS, 0x1234)
    spi, keys = read_welcome(event)
    assert spi == 0x1234
    assert keys == KEYS
