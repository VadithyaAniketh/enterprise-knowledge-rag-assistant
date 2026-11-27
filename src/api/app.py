"""FastAPI application factory and lifecycle management."""

from contextlib import asynccontextmanager
from typing import AsyncGenerator
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.api.routes.documents import router as documents_router
from src.api.routes.health import router as health_router
from src.api.routes.query import router as query_router
from src.api.routes.status import router as status_router
from src.core.config import Settings, get_settings
from src.core.exceptions import AppError
from src.core.logging import setup_logging
from src.api.dependencies import (
    get_qdrant_adapter, get_sqlite_store, get_bm25_retriever, clear_service_caches,
)
from src.indexing.recovery import restore_bm25


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Manage application startup and shutdown events."""
    settings = get_settings()
    logger = setup_logging(log_level=settings.app.log_level)
    logger.info(
        "Starting %s v%s (Environment: %s)",
        settings.app.name,
        settings.app.version,
        settings.app.env,
    )
    adapter = None
    try:
        # Resolve the same singleton dependencies used by request handlers.
        def resolve(factory):
            return app.dependency_overrides.get(factory, factory)()
        adapter = resolve(get_qdrant_adapter)
        store = resolve(get_sqlite_store)
        bm25 = resolve(get_bm25_retriever)
        app.state.restored_chunks = restore_bm25(store, adapter, bm25)
        yield
    finally:
        try:
            if adapter is not None:
                adapter.close()
        finally:
            clear_service_caches()
            logger.info("Shutting down %s", settings.app.name)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    app_settings = settings or get_settings()

    app = FastAPI(
        title=app_settings.app.name,
        version=app_settings.app.version,
        description="Production-oriented Enterprise Knowledge RAG Assistant REST API.",
        debug=app_settings.app.debug,
        lifespan=lifespan,
    )

    # Middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Global Exception Handlers
    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "type": exc.__class__.__name__,
                    "message": exc.message,
                    "details": exc.details,
                }
            },
        )

    @app.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": {
                    "type": "InternalServerError",
                    "message": "An unexpected server error occurred.",
                    "details": str(exc) if app_settings.app.debug else {},
                }
            },
        )

    # Register Routers
    app.include_router(health_router)
    app.include_router(documents_router)
    app.include_router(query_router)
    app.include_router(status_router)

    return app


app = create_app()
