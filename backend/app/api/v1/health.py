"""Public health endpoint (M1-3, AC-PLT-12).

Reports API liveness and performs an honest PostgreSQL SELECT 1 check.
No authentication required; returns no secrets or connection strings.
"""

from datetime import UTC, datetime

from fastapi import APIRouter

from app.config.database import check_database_connection
from app.config.settings import get_settings
from app.schemas.health import DatabaseCheck, HealthResponse

router = APIRouter(tags=["platform"])


def build_health_response() -> HealthResponse:
    """Build the health payload shared by /health and /api/v1/health."""
    settings = get_settings()
    db_check = check_database_connection()
    return HealthResponse(
        status="ok",
        service="nexora-backend",
        version=settings.app_version,
        environment=settings.environment,
        milestone="M1",
        currency=settings.default_currency,
        timezone=settings.default_timezone,
        timestamp=datetime.now(UTC).isoformat(),
        database=DatabaseCheck(**db_check),
    )


@router.get("/health", response_model=HealthResponse, summary="Service liveness check")
def get_health() -> HealthResponse:
    """Return service liveness and honest database connectivity status."""
    return build_health_response()
