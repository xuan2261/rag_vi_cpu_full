"""
Standard API Response Models and Error Handling

Provides consistent response format across all API endpoints.
"""

from datetime import datetime
from typing import Any, Generic, Optional, TypeVar

from fastapi import HTTPException, status
from pydantic import BaseModel, Field

T = TypeVar("T")


class ErrorDetail(BaseModel):
    """Detailed error information"""

    code: str = Field(..., description="Error code for programmatic handling")
    message: str = Field(..., description="Human-readable error message")
    field: Optional[str] = Field(None, description="Field that caused the error")
    details: Optional[dict] = Field(None, description="Additional error details")


class APIResponse(BaseModel, Generic[T]):
    """Standard API response wrapper"""

    success: bool = Field(..., description="Whether the request was successful")
    data: Optional[T] = Field(None, description="Response data")
    error: Optional[ErrorDetail] = Field(None, description="Error details if failed")
    timestamp: str = Field(
        default_factory=lambda: datetime.now().isoformat(),
        description="Response timestamp",
    )
    request_id: Optional[str] = Field(None, description="Request tracking ID")


class PaginationMeta(BaseModel):
    """Pagination metadata"""

    page: int = Field(..., ge=1, description="Current page number")
    page_size: int = Field(..., ge=1, le=100, description="Items per page")
    total_items: int = Field(..., ge=0, description="Total number of items")
    total_pages: int = Field(..., ge=0, description="Total number of pages")
    has_next: bool = Field(..., description="Whether there is a next page")
    has_prev: bool = Field(..., description="Whether there is a previous page")


class PaginatedResponse(BaseModel, Generic[T]):
    """Paginated API response"""

    success: bool = True
    data: list = Field(default_factory=list, description="List of items")
    pagination: PaginationMeta
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())


# Error codes
class ErrorCode:
    """Standard error codes"""

    # Validation errors (400)
    VALIDATION_ERROR = "VALIDATION_ERROR"
    INVALID_INPUT = "INVALID_INPUT"
    MISSING_FIELD = "MISSING_FIELD"

    # Authentication errors (401)
    UNAUTHORIZED = "UNAUTHORIZED"
    INVALID_TOKEN = "INVALID_TOKEN"

    # Authorization errors (403)
    FORBIDDEN = "FORBIDDEN"
    INSUFFICIENT_PERMISSIONS = "INSUFFICIENT_PERMISSIONS"

    # Not found errors (404)
    NOT_FOUND = "NOT_FOUND"
    KB_NOT_FOUND = "KB_NOT_FOUND"
    MODEL_NOT_FOUND = "MODEL_NOT_FOUND"
    DOCUMENT_NOT_FOUND = "DOCUMENT_NOT_FOUND"

    # Conflict errors (409)
    CONFLICT = "CONFLICT"
    ALREADY_EXISTS = "ALREADY_EXISTS"

    # Server errors (500)
    INTERNAL_ERROR = "INTERNAL_ERROR"
    MODEL_LOAD_ERROR = "MODEL_LOAD_ERROR"
    INDEX_BUILD_ERROR = "INDEX_BUILD_ERROR"
    GENERATION_ERROR = "GENERATION_ERROR"

    # Service unavailable (503)
    SERVICE_UNAVAILABLE = "SERVICE_UNAVAILABLE"
    MODEL_NOT_LOADED = "MODEL_NOT_LOADED"

    # Rate limited (429)
    RATE_LIMITED = "RATE_LIMITED"


class APIError(HTTPException):
    """Custom API error with standard format"""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        field: Optional[str] = None,
        details: Optional[dict] = None,
    ):
        self.error_code = code
        self.error_message = message
        self.error_field = field
        self.error_details = details
        super().__init__(
            status_code=status_code,
            detail={
                "code": code,
                "message": message,
                "field": field,
                "details": details,
            },
        )


# Convenience error factories
def validation_error(message: str, field: Optional[str] = None) -> APIError:
    """Create a validation error response"""
    return APIError(
        status_code=status.HTTP_400_BAD_REQUEST,
        code=ErrorCode.VALIDATION_ERROR,
        message=message,
        field=field,
    )


def not_found_error(resource: str, identifier: str = "") -> APIError:
    """Create a not found error response"""
    msg = f"{resource} not found"
    if identifier:
        msg = f"{resource} '{identifier}' not found"
    return APIError(
        status_code=status.HTTP_404_NOT_FOUND,
        code=ErrorCode.NOT_FOUND,
        message=msg,
    )


def internal_error(message: str = "An internal error occurred") -> APIError:
    """Create an internal server error response"""
    return APIError(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        code=ErrorCode.INTERNAL_ERROR,
        message=message,
    )


def service_unavailable(message: str = "Service temporarily unavailable") -> APIError:
    """Create a service unavailable error response"""
    return APIError(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        code=ErrorCode.SERVICE_UNAVAILABLE,
        message=message,
    )


# Response helpers
def success_response(data: Any = None, request_id: Optional[str] = None) -> dict:
    """Create a successful response"""
    return {
        "success": True,
        "data": data,
        "error": None,
        "timestamp": datetime.now().isoformat(),
        "request_id": request_id,
    }


def error_response(
    code: str,
    message: str,
    field: Optional[str] = None,
    details: Optional[dict] = None,
    request_id: Optional[str] = None,
    status_code: Optional[int] = None,
) -> Any:
    """Create an error response. If status_code is provided, returns JSONResponse."""
    content = {
        "success": False,
        "data": None,
        "error": {
            "code": code,
            "message": message,
            "field": field,
            "details": details,
        },
        "timestamp": datetime.now().isoformat(),
        "request_id": request_id,
        # Mirror request_id so this envelope matches the exception-handler
        # envelope (core.error_handlers._envelope) key-for-key.
        "correlation_id": request_id,
    }
    if status_code is not None:
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=status_code, content=content)
    return content


def paginate(
    items: list,
    page: int = 1,
    page_size: int = 20,
    total_items: Optional[int] = None,
) -> dict:
    """Create a paginated response"""
    if total_items is None:
        total_items = len(items)

    total_pages = (total_items + page_size - 1) // page_size if total_items > 0 else 0

    # Clamp page into the valid range so an out-of-range request returns the
    # last page (or an empty first page) with self-consistent has_next/has_prev
    # flags instead of echoing a bogus page number.
    if total_pages > 0:
        page = max(1, min(page, total_pages))
    else:
        page = 1

    # Calculate slice
    start_idx = (page - 1) * page_size
    end_idx = start_idx + page_size

    return {
        "success": True,
        "data": items[start_idx:end_idx] if isinstance(items, list) else items,
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total_items": total_items,
            "total_pages": total_pages,
            "has_next": page < total_pages,
            "has_prev": page > 1,
        },
        "timestamp": datetime.now().isoformat(),
    }
