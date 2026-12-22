"""Nexora modular-monolith FastAPI entry point (M1 skeleton)."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import health
from app.api.v1.router import api_v1_router
from app.config.logging import configure_logging
from app.config.settings import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.middleware import RequestContextMiddleware


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Modular-monolith backend for Nexora, an AI-powered SME business "
            "operating system prototype (synthetic data only)."
        ),
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(RequestContextMiddleware)
    register_exception_handlers(app)

    # Expose both /health (root liveness for container probes / ROADMAP)
    # and /api/v1/health (under the API base path in API_CONTRACTS.md).
    app.include_router(health.router)
    app.include_router(api_v1_router)

    return app


app = create_app()
