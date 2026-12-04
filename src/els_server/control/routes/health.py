"""Health and readiness endpoints."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


@router.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/readyz")
async def readyz(request: Request) -> JSONResponse:
    database = request.app.state.database
    try:
        async with database.session() as session:
            await session.execute(text("SELECT 1"))
    except Exception as error:
        logger.warning("readiness_failed", exc_info=True)
        return JSONResponse(status_code=503, content={"status": "unavailable", "error": type(error).__name__})
    return JSONResponse(status_code=200, content={"status": "ready"})
