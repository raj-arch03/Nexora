"""Schemas for the public liveness/health endpoint."""

from pydantic import BaseModel


class DatabaseCheck(BaseModel):
    """Honest status of the PostgreSQL connection check."""

    status: str  # 'connected' | 'unreachable' | 'error'
    detail: str


class HealthResponse(BaseModel):
    """Response shape for GET /health and GET /api/v1/health."""

    status: str
    service: str
    version: str
    environment: str
    milestone: str
    currency: str
    timezone: str
    timestamp: str
    database: DatabaseCheck
