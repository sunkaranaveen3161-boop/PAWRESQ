from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi

from app.api.v1 import api_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.jobs.scheduler import start_scheduler


@asynccontextmanager
async def lifespan(_: FastAPI):
    scheduler = start_scheduler()
    yield
    if scheduler:
        scheduler.stop()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        version="1.0.0",
        description="PAWRESQ – AI-driven animal emergency response and rescue platform.",
        lifespan=lifespan,
    )

    if settings.cors_origins_list:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins_list,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    register_exception_handlers(app)
    app.include_router(api_router, prefix="/api/v1")

    @app.get("/health", tags=["Health"])
    def health():
        return {"status": "ok"}

    app.openapi = lambda: _openapi(app)
    return app


_ERROR = {"type": "object", "required": ["detail", "code"], "properties": {
    "detail": {"type": "string", "example": "Report not found"},
    "code": {"type": "string", "example": "not_found", "description": "Stable machine-readable error code"},
}}
_VALIDATION_ERROR = {"type": "object", "required": ["detail", "code", "errors"], "properties": {
    "detail": {"type": "string", "example": "Request validation failed"},
    "code": {"type": "string", "example": "validation_error"},
    "errors": {"type": "array", "items": {"type": "object"},
               "description": "Pydantic errors: loc (where), msg (why), type"},
}}


def _openapi(app: FastAPI) -> dict:
    """The generated schema, with the real error bodies ({detail, code}) instead of FastAPI's defaults."""
    if app.openapi_schema:
        return app.openapi_schema
    schema = get_openapi(title=app.title, version=app.version, description=app.description, routes=app.routes)
    components = schema.setdefault("components", {}).setdefault("schemas", {})
    for name in ("HTTPValidationError", "ValidationError"):
        components.pop(name, None)
    components["ErrorResponse"] = _ERROR
    components["ValidationErrorResponse"] = _VALIDATION_ERROR

    def ref(name: str, description: str) -> dict:
        return {"description": description,
                "content": {"application/json": {"schema": {"$ref": f"#/components/schemas/{name}"}}}}

    for path_item in schema.get("paths", {}).values():
        for op in path_item.values():
            responses = op.setdefault("responses", {})
            if "422" in responses:
                responses["422"] = ref("ValidationErrorResponse", "Invalid request data")
            if op.get("security"):
                responses.setdefault("401", ref("ErrorResponse", "Missing, invalid or expired access token"))
            responses.setdefault("4XX", ref("ErrorResponse", "Other errors: see `code` (e.g. forbidden, not_found, "
                                                             "conflict codes, too_many_*)"))
    app.openapi_schema = schema
    return schema


app = create_app()
