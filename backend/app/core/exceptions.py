from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class AppError(Exception):
    """Business-rule error raised by services. Rendered as {"detail": ..., "code": ...}."""

    def __init__(self, status_code: int, code: str, detail: str):
        self.status_code = status_code
        self.code = code
        self.detail = detail
        super().__init__(detail)


class NotFound(AppError):
    def __init__(self, what: str = "Resource"):
        super().__init__(status.HTTP_404_NOT_FOUND, "not_found", f"{what} not found")


class Forbidden(AppError):
    def __init__(self, detail: str = "You do not have permission to perform this action"):
        super().__init__(status.HTTP_403_FORBIDDEN, "forbidden", detail)


class Unauthorized(AppError):
    def __init__(self, detail: str = "Not authenticated", code: str = "not_authenticated"):
        super().__init__(status.HTTP_401_UNAUTHORIZED, code, detail)


class Conflict(AppError):
    def __init__(self, code: str, detail: str):
        super().__init__(status.HTTP_409_CONFLICT, code, detail)


class BadRequest(AppError):
    def __init__(self, code: str, detail: str):
        super().__init__(status.HTTP_400_BAD_REQUEST, code, detail)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError):
        headers = {"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail, "code": exc.code},
            headers=headers,
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail, "code": "http_error"},
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=422,
            content={
                "detail": "Request validation failed",
                "code": "validation_error",
                "errors": jsonable_encoder(exc.errors()),
            },
        )
