"""Strict TOML configuration for the server runtime."""

from __future__ import annotations

import ipaddress
import tomllib
from dataclasses import dataclass
from pathlib import Path


class ConfigError(ValueError):
    """Raised when a configuration file is missing or invalid."""


@dataclass(frozen=True, slots=True)
class ServerConfig:
    host: str = "127.0.0.1"
    port: int = 19400
    max_connections: int = 192
    idle_timeout: float = 300.0
    frame_timeout: float = 15.0
    shutdown_timeout: float = 15.0
    database: Path = Path("state/server.sqlite3")
    tls_cert: Path | None = None
    tls_key: Path | None = None
    log_level: str = "INFO"
    log_json: bool = True
    dev_mode: bool = False
    mac_key: bytes = bytes.fromhex("c0d3bdc3b7ceb8b8")
    encryption_key: bytes = bytes.fromhex("c7d8c4bfb5e9c0fd")

    def __post_init__(self) -> None:
        try:
            ipaddress.ip_address(self.host)
        except ValueError as error:
            raise ConfigError(f"host 不是合法 IP: {self.host}") from error
        if not 0 <= self.port <= 65535:
            raise ConfigError("port 必须在 0..65535")
        if not 1 <= self.max_connections <= 4096:
            raise ConfigError("max_connections 必须在 1..4096")
        for name in ("idle_timeout", "frame_timeout", "shutdown_timeout"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
                raise ConfigError(f"{name} 必须为正数")
        if (self.tls_cert is None) != (self.tls_key is None):
            raise ConfigError("tls_cert 与 tls_key 必须同时配置")
        if len(self.mac_key) != 8 or len(self.encryption_key) != 8:
            raise ConfigError("协议密钥必须为 8 字节")
        if self.log_level.upper() not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ConfigError(f"未知日志级别: {self.log_level}")
        if not isinstance(self.dev_mode, bool) or not isinstance(self.log_json, bool):
            raise ConfigError("dev_mode 与 log_json 必须为布尔值")

    @classmethod
    def load(cls, path: Path) -> ServerConfig:
        path = Path(path).resolve()
        try:
            document = tomllib.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError as error:
            raise ConfigError(f"配置文件不存在: {path}") from error
        except tomllib.TOMLDecodeError as error:
            raise ConfigError(f"配置文件解析失败: {error}") from error
        if set(document) != {"server"}:
            raise ConfigError("配置只能包含 [server] 表")
        values = dict(document["server"])
        unknown = set(values) - set(cls.__dataclass_fields__)
        if unknown:
            raise ConfigError("未知配置项: " + ", ".join(sorted(unknown)))
        for name in ("database", "tls_cert", "tls_key"):
            value = values.get(name)
            if value is None:
                continue
            if not isinstance(value, str) or not value.strip():
                raise ConfigError(f"{name} 必须为非空字符串")
            values[name] = (path.parent / value).resolve()
        for name in ("mac_key", "encryption_key"):
            value = values.get(name)
            if value is None:
                continue
            if not isinstance(value, str):
                raise ConfigError(f"{name} 必须为十六进制字符串")
            try:
                values[name] = bytes.fromhex(value)
            except ValueError as error:
                raise ConfigError(f"{name} 不是合法十六进制") from error
        if isinstance(values.get("log_level"), str):
            values["log_level"] = values["log_level"].upper()
        return cls(**values)
