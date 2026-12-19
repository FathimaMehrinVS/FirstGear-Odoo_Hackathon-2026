from datetime import datetime, timezone

from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException


class AppError(Exception):
    def __init__(self, status, code, message, details=None):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message
        self.details = details


class NotFound(AppError):
    def __init__(self, message="Record not found"):
        super().__init__(404, "NOT_FOUND", message)


class Conflict(AppError):
    def __init__(self, code, message):
        super().__init__(409, code, message)


class RuleViolation(AppError):
    def __init__(self, code, message):
        super().__init__(422, code, message)


def require(condition, code, message, status=422):
    if not condition:
        raise AppError(status, code, message)


def register_handlers(app):
    @app.exception_handler(AppError)
    async def respond(request, exc):
        return JSONResponse(
            {"status": exc.status, "code": exc.code, "message": exc.message,
             "timestamp": datetime.now(timezone.utc).isoformat(),
             **({"details": exc.details} if exc.details is not None else {})},
            status_code=exc.status,
            headers={"WWW-Authenticate": "Bearer"} if exc.status == 401 else None,
        )

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return await respond(request, RuleViolation("VALIDATION_ERROR", "Invalid request"))

    @app.exception_handler(HTTPException)
    async def http_error(request, exc):
        code = {401: "UNAUTHORIZED", 403: "FORBIDDEN", 404: "NOT_FOUND"}.get(exc.status_code, "HTTP_ERROR")
        return await respond(request, AppError(exc.status_code, code, str(exc.detail)))

    @app.exception_handler(IntegrityError)
    async def integrity(request, exc):
        name = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
        codes = {f"ex_{r}_overlap": f"{r.upper()}_BUSY" for r in ("vehicle", "instructor", "learner")}
        return await respond(request, Conflict(codes.get(name, "CONFLICT"), "Conflicting record"))

    @app.exception_handler(Exception)
    async def unexpected(request, exc):
        return await respond(request, AppError(500, "INTERNAL_ERROR", "Unexpected server error"))
