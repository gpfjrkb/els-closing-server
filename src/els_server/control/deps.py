"""FastAPI dependencies shared by control-plane routes."""

from __future__ import annotations

import secrets

from fastapi import Header, HTTPException, Request

from ..observability import Metrics
from ..storage import Database


def get_database(request: Request) -> Database:
    return request.app.state.database


def get_metrics(request: Request) -> Metrics:
    return request.app.state.metrics


def require_api_key(
    request: Request,
    x_api_key: str | None = Header(default=None),
) -> None:
    expected: str = request.app.state.api_key
    if not expected:
        return
    if not x_api_key or not secrets.compare_digest(x_api_key, expected):
        raise HTTPException(status_code=401, detail="invalid api key")
