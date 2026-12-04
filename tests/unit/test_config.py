from pathlib import Path

import pytest
from sqlalchemy.engine import make_url

from els_server.config import ConfigError, ServerConfig


def write_config(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "server.toml"
    path.write_text(body, encoding="utf-8")
    return path


def test_load_resolves_relative_sqlite_url(tmp_path: Path) -> None:
    path = write_config(
        tmp_path,
        '[server]\ndatabase_url = "sqlite+aiosqlite:///../state/db.sqlite3"\n',
    )
    config = ServerConfig.load(path)
    url = make_url(config.database_url)
    assert Path(url.database) == (tmp_path.parent / "state" / "db.sqlite3").resolve()


def test_load_parses_hex_keys(tmp_path: Path) -> None:
    path = write_config(
        tmp_path,
        '[server]\nmac_key = "0011223344556677"\nencryption_key = "8899aabbccddeeff"\n',
    )
    config = ServerConfig.load(path)
    assert config.mac_key == bytes.fromhex("0011223344556677")
    assert config.encryption_key == bytes.fromhex("8899aabbccddeeff")


def test_rejects_unknown_key(tmp_path: Path) -> None:
    path = write_config(tmp_path, "[server]\nunknown = 1\n")
    with pytest.raises(ConfigError):
        ServerConfig.load(path)


def test_rejects_invalid_host() -> None:
    with pytest.raises(ConfigError):
        ServerConfig(host="not-an-ip")


def test_rejects_partial_tls() -> None:
    with pytest.raises(ConfigError):
        ServerConfig(tls_cert=Path("cert.pem"))


def test_allows_ephemeral_port() -> None:
    assert ServerConfig(port=0).port == 0


def test_rejects_bad_probe_port() -> None:
    with pytest.raises(ConfigError):
        ServerConfig(probe_port=0)


def test_rejects_bad_registration_capacity() -> None:
    with pytest.raises(ConfigError):
        ServerConfig(max_registered_accounts=1)


def test_rejects_sync_driver() -> None:
    with pytest.raises(ConfigError):
        ServerConfig(database_url="sqlite:///state/db.sqlite3")


def test_describe_redacts_password() -> None:
    config = ServerConfig(database_url="postgresql+asyncpg://user:secret@localhost/db")
    assert "secret" not in repr(config)
    assert "secret" not in str(config.describe())
