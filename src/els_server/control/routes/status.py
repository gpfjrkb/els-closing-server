"""Status and protected admin endpoints."""

from __future__ import annotations

import time

from fastapi import APIRouter, Depends, Request

from ... import __version__
from ..deps import require_api_key

router = APIRouter(prefix="/api/v1", tags=["status"])


@router.get("/status")
async def status(request: Request) -> dict[str, object]:
    return {
        "version": __version__,
        "uptime_seconds": round(time.monotonic() - request.app.state.started_at, 3),
        "metrics": request.app.state.metrics.snapshot(),
    }


@router.get("/admin/ping", dependencies=[Depends(require_api_key)])
async def admin_ping() -> dict[str, str]:
    return {"status": "ok"}
