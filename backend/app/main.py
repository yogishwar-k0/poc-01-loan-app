"""FastAPI application entry point: `uvicorn app.main:app --app-dir backend --port 8000`."""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_cors_origins
from app.database import init_db
from app.middleware.logging_middleware import RequestLoggingMiddleware
from app.routers import applicants, applications, auth, dashboard
from app.services.exceptions import (
    AuthenticationError,
    ConflictError,
    InvalidFilterError,
    InvalidTransitionError,
    NotFoundError,
    PermissionDeniedError,
    ServiceError,
)
from app.utils.logging_config import configure_logging, get_logger
from app.utils.otel_config import instrument_app

API_PREFIX = "/api/v1"

_STATUS_BY_ERROR: dict[type[ServiceError], int] = {
    NotFoundError: 404,
    ConflictError: 409,
    InvalidTransitionError: 400,
    InvalidFilterError: 400,
    PermissionDeniedError: 403,
    AuthenticationError: 401,
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    get_logger("app.main").info("database_initialized", operation="startup")
    yield


def create_app() -> FastAPI:
    configure_logging()
    app = FastAPI(
        title="Loan Application Management System API",
        version="1.0.0",
        description="POC-01 Phase 1 — loan applications, applicants, documents and dashboard.",
        lifespan=lifespan,
    )
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=get_cors_origins(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )

    @app.exception_handler(RequestValidationError)
    async def _validation_error_handler(request: Request, exc: RequestValidationError):
        # FastAPI's default body echoes each rejected value (`input`), which would send a weak password back.
        errors = [{"type": e.get("type"), "loc": list(e.get("loc", [])), "msg": e.get("msg")} for e in exc.errors()]
        return JSONResponse(status_code=422, content={"detail": errors})

    @app.exception_handler(ServiceError)
    async def _service_error_handler(request: Request, exc: ServiceError):
        status_code = _STATUS_BY_ERROR.get(type(exc), 400)
        headers = {"WWW-Authenticate": "Bearer"} if status_code == 401 else None
        return JSONResponse(status_code=status_code, content={"detail": exc.message}, headers=headers)

    for router in (auth.router, applicants.router, applications.router, dashboard.router):
        app.include_router(router, prefix=API_PREFIX)

    @app.get("/health", tags=["health"])
    def health():
        return {"status": "ok"}

    instrument_app(app)
    return app


app = create_app()
