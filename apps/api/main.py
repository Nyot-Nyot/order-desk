"""FastAPI application factory, middleware, and exception handlers."""

import time
from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends, FastAPI, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session
from starlette.middleware.base import BaseHTTPMiddleware

from apps.api.routes import api_v1_router
from shared.config import Settings, get_settings
from shared.database.session import (
    create_db_engine,
    create_session_factory,
    get_db,
    get_session_factory,
)
from shared.exceptions.errors import AppError, ExternalServiceError
from shared.logging import (
    bind_request_id,
    configure_logging,
    get_logger,
    new_request_id,
    reset_request_id,
)
from shared.preflight import blocking_issues, format_issues
from shared.schemas.api import ApiResponse, fail, ok

logger = get_logger("orderdesk.api")


async def request_context_middleware(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    """Attach a correlation id to every request and log the outcome.

    Unhandled failures are converted into the standard error envelope here so that
    clients still receive CORS headers and a machine-readable error code.
    """
    request_id = request.headers.get("X-Request-ID") or new_request_id()
    token = bind_request_id(request_id)
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        logger.exception(
            "request_failed",
            extra={
                "method": request.method,
                "path": request.url.path,
                "duration_ms": duration_ms,
                "request_id": request_id,
            },
        )
        body = fail(
            code="INTERNAL_SERVER_ERROR",
            message="Unexpected server error",
        )
        error_response = JSONResponse(status_code=500, content=body.model_dump())
        error_response.headers["X-Request-ID"] = request_id
        return error_response
    finally:
        reset_request_id(token)
    duration_ms = round((time.perf_counter() - started) * 1000, 2)
    logger.info(
        "request_completed",
        extra={
            "method": request.method,
            "path": request.url.path,
            "status_code": response.status_code,
            "duration_ms": duration_ms,
            "request_id": request_id,
        },
    )
    response.headers["X-Request-ID"] = request_id
    return response


def run_preflight(cfg: Settings) -> None:
    """Abort startup when the configuration is unsafe for the target environment."""
    issues = blocking_issues(cfg)
    if not issues:
        return
    report = format_issues(issues)
    raise RuntimeError(
        "OrderDesk configuration preflight failed:\n"
        f"{report}\n"
        "Fix the environment variables above or run "
        "`uv run python -m scripts.preflight` for details."
    )


def _bootstrap_demo_database(cfg: Settings) -> None:
    """Create schema and seed demo records when auto_seed_demo is enabled."""
    from modules.users.infrastructure.repositories import UserRepository
    from scripts.seed_demo import seed_demo_data
    from shared.database.schema import create_all_tables

    engine = create_db_engine(cfg.database_url)
    if cfg.database_url.startswith("sqlite"):
        create_all_tables(engine)
    factory = create_session_factory(engine)
    with factory() as db:
        if UserRepository(db).get_by_email("owner@orderdesk.demo") is None:
            seed_demo_data(db)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application."""
    cfg = settings or get_settings()
    configure_logging(
        level="DEBUG" if cfg.app_debug else "INFO",
        json_output=not cfg.app_debug,
    )
    run_preflight(cfg)
    get_session_factory(cfg)
    if cfg.auto_seed_demo and cfg.app_env != "production":
        _bootstrap_demo_database(cfg)
    app = FastAPI(
        title=cfg.app_name,
        version="0.1.0",
        debug=cfg.app_debug,
    )

    # Registered first so the CORS middleware ends up outermost and can decorate
    # every response, including error responses produced by the logging middleware.
    app.add_middleware(BaseHTTPMiddleware, dispatch=request_context_middleware)
    if cfg.cors_origins_list or cfg.cors_origin_regex.strip():
        app.add_middleware(
            CORSMiddleware,
            allow_origins=cfg.cors_origins_list,
            allow_origin_regex=cfg.cors_origin_regex.strip() or None,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        body = fail(code=exc.code, message=exc.message, details=exc.details)
        return JSONResponse(status_code=exc.status_code, content=body.model_dump())

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        body = fail(
            code="VALIDATION_ERROR",
            message="Request validation failed",
            details=[dict(err) for err in exc.errors()],
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=body.model_dump(),
        )

    @app.get("/health", response_model=ApiResponse[dict[str, str]], tags=["health"])
    def healthcheck() -> ApiResponse[dict[str, str]]:
        return ok({"status": "ok", "service": cfg.app_name})

    @app.get("/health/ready", response_model=ApiResponse[dict[str, object]], tags=["health"])
    def readiness(db: Annotated[Session, Depends(get_db)]) -> ApiResponse[dict[str, object]]:
        """Verify that the service can reach its database before accepting traffic."""
        try:
            db.execute(text("SELECT 1"))
        except Exception as exc:  # pragma: no cover - defensive, depends on live DB
            logger.error("readiness_database_unavailable", extra={"error": str(exc)})
            raise ExternalServiceError(
                code="DATABASE_UNAVAILABLE",
                message="Database is not reachable",
                status_code=503,
            ) from exc
        return ok(
            {
                "status": "ready",
                "service": cfg.app_name,
                "database": "ok",
            }
        )

    app.include_router(api_v1_router, prefix=cfg.api_v1_prefix)

    return app


app = create_app()
