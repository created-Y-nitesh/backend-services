# ==========================================================================
# MAIN — FastAPI application factory
# Vercel serverless compatible: no persistent background workers.
# ==========================================================================
from __future__ import annotations
import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings
from app.core.database import connect_db, disconnect_db
from app.core.exceptions import (
    AppError, app_error_handler, http_error_handler,
    validation_error_handler, unhandled_error_handler,
)
from app.api.v1.router import api_router

logging.basicConfig(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger("app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting %s [%s]", settings.APP_NAME, settings.APP_ENV)
    await connect_db()
    yield
    await disconnect_db()
    logger.info("Shutdown complete.")


class RequestTimingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        duration = (time.perf_counter() - start) * 1000
        response.headers["X-Process-Time-Ms"] = f"{duration:.1f}"
        logger.debug("%s %s — %.1fms — %d", request.method, request.url.path, duration, response.status_code)
        return response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        # Allow embedding from own origins only
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        return response


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        # Disable docs in production
        docs_url="/api/docs" if settings.APP_ENV != "production" else None,
        redoc_url="/api/redoc" if settings.APP_ENV != "production" else None,
        openapi_url="/api/openapi.json" if settings.APP_ENV != "production" else None,
        lifespan=lifespan,
    )

    # ── CORS: explicit origins, credentials=True — NO wildcard ────────────
    # Cross-site credentials (credentials: "include") require exact origins.
    # The backend (Vercel) and frontends (InfinityFree) are on different
    # domains so we must list each explicitly.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-Requested-With"],
        expose_headers=["X-Process-Time-Ms"],
    )

    app.add_middleware(RequestTimingMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)

    # Exception handlers
    app.add_exception_handler(AppError, app_error_handler)
    from fastapi import HTTPException
    app.add_exception_handler(HTTPException, http_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(Exception, unhandled_error_handler)

    # Routers
    app.include_router(api_router)

    @app.get("/health", tags=["health"])
    async def health():
        from app.core.database import get_client
        try:
            await get_client().admin.command("ping")
            db_status = "ok"
        except Exception:
            db_status = "error"
        return {
            "status": "ok",
            "env": settings.APP_ENV,
            "version": settings.APP_VERSION,
            "db": db_status,
            "backend": "backend-services-eosin.vercel.app",
        }

    return app


app = create_app()
