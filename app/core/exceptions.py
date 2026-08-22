# ==========================================================================
# EXCEPTIONS — Centralised HTTP exception hierarchy
# ==========================================================================
from __future__ import annotations
from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError


class AppError(HTTPException):
    def __init__(self, code: str, message: str, status_code: int = 400):
        super().__init__(status_code=status_code, detail={"code": code, "message": message})
        self.app_code = code
        self.app_message = message


# ── Concrete error classes ────────────────────────────────────────────────
class NotFoundError(AppError):
    def __init__(self, resource: str = "Resource"):
        super().__init__("NOT_FOUND", f"{resource} not found.", status.HTTP_404_NOT_FOUND)

class UnauthorizedError(AppError):
    def __init__(self, msg: str = "Authentication required."):
        super().__init__("UNAUTHORIZED", msg, status.HTTP_401_UNAUTHORIZED)

class ForbiddenError(AppError):
    def __init__(self, msg: str = "Access denied."):
        super().__init__("FORBIDDEN", msg, status.HTTP_403_FORBIDDEN)

class ConflictError(AppError):
    def __init__(self, msg: str = "Resource already exists."):
        super().__init__("CONFLICT", msg, status.HTTP_409_CONFLICT)

class ValidationError(AppError):
    def __init__(self, msg: str = "Validation failed."):
        super().__init__("VALIDATION_ERROR", msg, status.HTTP_422_UNPROCESSABLE_ENTITY)

class PaymentError(AppError):
    def __init__(self, msg: str = "Payment operation failed."):
        super().__init__("PAYMENT_ERROR", msg, status.HTTP_402_PAYMENT_REQUIRED)

class ExternalServiceError(AppError):
    def __init__(self, service: str = "External service"):
        super().__init__("EXTERNAL_ERROR", f"{service} is unavailable. Try again later.", status.HTTP_502_BAD_GATEWAY)


# ── Exception handlers ────────────────────────────────────────────────────
def _error_body(code: str, message: str) -> dict:
    return {"success": False, "error": {"code": code, "message": message}}

async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content=_error_body(exc.app_code, exc.app_message),
    )

async def http_error_handler(request: Request, exc: HTTPException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content=_error_body("HTTP_ERROR", str(exc.detail)),
    )

async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = exc.errors()
    first = errors[0] if errors else {}
    msg = first.get("msg", "Invalid input.").replace("Value error, ", "")
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=_error_body("VALIDATION_ERROR", msg),
    )

async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    import logging, traceback
    logging.getLogger("app").error("Unhandled exception: %s\n%s", exc, traceback.format_exc())
    return JSONResponse(
        status_code=500,
        content=_error_body("SERVER_ERROR", "An unexpected error occurred. Please try again."),
    )
