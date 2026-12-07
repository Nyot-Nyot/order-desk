"""Standardized API response envelope schemas (TDD Section 11.10)."""

from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    """Error payload inside standardized API responses."""

    code: str
    message: str
    details: dict[str, object] | list[object] | None = None


class ApiResponse[T](BaseModel):
    """Consistent response wrapper for all OrderDesk REST endpoints."""

    success: bool = True
    data: T | None = None
    error: ErrorDetail | None = None


class PaginatedMeta(BaseModel):
    """Pagination metadata for list endpoints."""

    total: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)


class PaginatedData[T](BaseModel):
    """Paginated list payload."""

    items: list[T]
    meta: PaginatedMeta


def ok[T](data: T) -> ApiResponse[T]:
    """Create a successful ApiResponse."""
    return ApiResponse(success=True, data=data, error=None)


def fail(
    code: str,
    message: str,
    details: dict[str, object] | list[object] | None = None,
) -> ApiResponse[None]:
    """Create an error ApiResponse."""
    return ApiResponse(
        success=False,
        data=None,
        error=ErrorDetail(code=code, message=message, details=details),
    )
