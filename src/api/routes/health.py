"""Health check endpoints."""

from datetime import datetime, timezone
from typing import Any, Dict
from fastapi import APIRouter, Depends
from src.core.config import Settings, get_settings

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=Dict[str, Any])
async def health_check(settings: Settings = Depends(get_settings)) -> Dict[str, Any]:
    """Basic health check endpoint."""
    return {
        "status": "healthy",
        "app": settings.app.name,
        "version": settings.app.version,
        "environment": settings.app.env,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/api/v1/health", response_model=Dict[str, Any])
async def v1_health_check(settings: Settings = Depends(get_settings)) -> Dict[str, Any]:
    """API v1 versioned health check endpoint."""
    return {
        "status": "healthy",
        "app": settings.app.name,
        "version": settings.app.version,
        "environment": settings.app.env,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
