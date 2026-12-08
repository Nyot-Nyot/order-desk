"""FastAPI application factory and exception handlers."""

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from apps.api.routes import api_v1_router
from shared.config import Settings, get_settings
from shared.exceptions.errors import AppError
from shared.schemas.api import ApiResponse, fail, ok


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application."""
    cfg = settings or get_settings()
    app = FastAPI(
        title=cfg.app_name,
        version="0.1.0",
        debug=cfg.app_debug,
    )

    if cfg.cors_origins_list:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=cfg.cors_origins_list,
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

    app.include_router(api_v1_router, prefix=cfg.api_v1_prefix)

    return app


app = create_app()
