"""Aggregated /api/v1 router. Module routers are added milestone by milestone."""

from fastapi import APIRouter

from app.api.v1 import ai, documents, finance, forecasts, health, inventory, neurobiz

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(health.router)
api_v1_router.include_router(finance.router)
api_v1_router.include_router(inventory.router)
api_v1_router.include_router(neurobiz.router)
api_v1_router.include_router(forecasts.router)
api_v1_router.include_router(ai.router)
api_v1_router.include_router(documents.router)
