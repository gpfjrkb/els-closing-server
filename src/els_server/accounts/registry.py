"""Async account registry matching the original token/password semantics.

- Owner-issued tokens are stored as SHA-256, never plaintext.
- Password logins use scrypt (n=16384, r=8, p=1) and issue a 30-day session.
- ``authenticate`` accepts either the account's fixed token or a live session.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import re
import secrets
import time
from collections import OrderedDict, deque
from dataclasses import dataclass

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError

from ..db.engine import Database
from .models import Account, AccountPassword, AccountSession

NAME_PATTERN = re.compile(r"[a-z][a-z0-9_]{2,23}")
TOKEN_LENGTH = range(32, 129)
SESSION_DAYS = 30
SESSION_KEEP = 8
SCRYPT = {"n": 16384, "r": 8, "p": 1, "maxmem": 64 * 1024 * 1024, "dklen": 32}


class AccountError(ValueError):
    """Business failure with a stable code for the JSON API."""


@dataclass(frozen=True, slots=True)
class Identity:
    id: int
    name: str


@dataclass(frozen=True, slots=True)
class SessionToken:
    account_id: int
    name: str
    token: str
    expires: int


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf8")).hexdigest()


class RateLimiter:
    """Per-(host, operation) sliding window, mirroring the original limits."""

    def __init__(self) -> None:
        self._windows: OrderedDict[tuple[str, str], deque[float]] = OrderedDict()

    def allow(self, host: str, operation: str) -> bool:
        now = time.monotonic()
        seconds, limit = (600, 6) if operation == "register" else (60, 12)
        key = (host, operation)
        window = self._windows.pop(key, deque())
        while window and now - window[0] >= seconds:
            window.popleft()
        self._windows[key] = window
        while len(self._windows) > 4096:
            self._windows.popitem(last=False)
        if len(window) >= limit:
            return False
        window.append(now)
        return True


class AccountRegistry:
    def __init__(self, database: Database, *, registration_enabled: bool = False, max_accounts: int = 64) -> None:
        self._database = database
        self.registration_enabled = registration_enabled
        self.max_accounts = max_accounts

    async def status(self) -> dict[str, object]:
        return {"ok": True, "api_version": 1, "registration_enabled": self.registration_enabled}

    async def create(self, name: str) -> dict[str, object]:
        self._check_name(name)
        token = secrets.token_urlsafe(32)
        try:
            async with self._database.session() as session, session.begin():
                account = Account(name=name, token_hash=_token_hash(token), enabled=True)
                session.add(account)
                await session.flush()
                account_id = account.id
        except IntegrityError as error:
            raise AccountError("name_taken") from error
        return {"id": account_id, "name": name, "token": token}

    async def authenticate(self, name: object, token: object) -> Identity:
        if not isinstance(name, str) or not isinstance(token, str) or len(token) not in TOKEN_LENGTH:
            raise AccountError("bad_credentials")
        supplied = _token_hash(token)
        now = int(time.time())
        async with self._database.session() as session:
            account = (await session.execute(select(Account).where(Account.name == name))).scalar_one_or_none()
            match = account is not None and hmac.compare_digest(supplied, account.token_hash)
            if not match:
                live = (
                    await session.execute(
                        select(AccountSession).where(
                            AccountSession.token_hash == supplied,
                            AccountSession.expires > now,
                        )
                    )
                ).scalar_one_or_none()
                match = bool(account and live and live.account_id == account.id)
        if account is None or not match or not account.enabled:
            raise AccountError("bad_credentials")
        return Identity(account.id, account.name)

    async def register(self, name: object, password: object) -> SessionToken:
        self._check_name(name)  # type: ignore[arg-type]
        raw = self._password_bytes(password)
        async with self._database.session() as session:
            exists = (await session.execute(select(Account.id).where(Account.name == name))).first()
            if exists:
                raise AccountError("name_taken")
            count = (await session.execute(select(func.count()).select_from(Account))).scalar_one()
            if count >= self.max_accounts:
                raise AccountError("registration_full")
        salt = secrets.token_bytes(16)
        digest = await asyncio.to_thread(hashlib.scrypt, raw, salt=salt, **SCRYPT)
        try:
            async with self._database.session() as session, session.begin():
                account = Account(name=name, token_hash=_token_hash(secrets.token_urlsafe(32)), enabled=True)
                session.add(account)
                await session.flush()
                session.add(AccountPassword(account_id=account.id, salt=salt, digest=digest))
                return await self._issue_session(session, account.id, name)  # type: ignore[arg-type]
        except IntegrityError as error:
            raise AccountError("name_taken") from error

    async def password_login(self, name: object, password: object) -> SessionToken:
        raw = self._password_bytes(password)
        if not isinstance(name, str) or NAME_PATTERN.fullmatch(name) is None:
            raise AccountError("bad_credentials")
        async with self._database.session() as session:
            row = (
                await session.execute(
                    select(Account.id, Account.name, Account.enabled, AccountPassword.salt, AccountPassword.digest)
                    .outerjoin(AccountPassword, AccountPassword.account_id == Account.id)
                    .where(Account.name == name)
                )
            ).first()
        salt = row[3] if row is not None and row[3] is not None else bytes(16)
        supplied = await asyncio.to_thread(hashlib.scrypt, raw, salt=salt, **SCRYPT)
        if row is None or not row[2] or row[4] is None or not hmac.compare_digest(supplied, row[4]):
            raise AccountError("bad_credentials")
        async with self._database.session() as session, session.begin():
            return await self._issue_session(session, row[0], row[1])

    async def _issue_session(self, session, account_id: int, name: str) -> SessionToken:
        token = secrets.token_urlsafe(32)
        now = int(time.time())
        expires = now + SESSION_DAYS * 86400
        await session.execute(delete(AccountSession).where(AccountSession.expires <= now))
        session.add(AccountSession(token_hash=_token_hash(token), account_id=account_id, expires=expires, created=now))
        await session.flush()
        keep = (
            select(AccountSession.token_hash)
            .where(AccountSession.account_id == account_id)
            .order_by(AccountSession.created.desc(), AccountSession.token_hash.desc())
            .limit(SESSION_KEEP)
        )
        await session.execute(
            delete(AccountSession).where(
                AccountSession.account_id == account_id,
                AccountSession.token_hash.not_in(keep),
            )
        )
        return SessionToken(account_id, name, token, expires)

    @staticmethod
    def _check_name(name: str) -> None:
        if not isinstance(name, str) or NAME_PATTERN.fullmatch(name) is None:
            raise AccountError("invalid_name")

    @staticmethod
    def _password_bytes(password: object) -> bytes:
        if (
            not isinstance(password, str)
            or not 8 <= len(password) <= 64
            or len(password.encode("utf8")) > 128
            or any(ord(char) < 32 or ord(char) == 127 for char in password)
        ):
            raise AccountError("invalid_password")
        return password.encode("utf8")
