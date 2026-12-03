from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    """Response payload for service health checks."""

    status: str
    service: str
    disclaimer: str


@router.get("/healthz", response_model=HealthResponse)
def healthcheck() -> HealthResponse:
    """Return service liveness status."""
    return HealthResponse(
        status="ok",
        service="land-record-api",
        disclaimer="Decision support only — not legal advice.",
    )
