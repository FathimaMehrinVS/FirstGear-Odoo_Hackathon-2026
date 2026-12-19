from importlib import import_module
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.core.db import get_db
from app.core.errors import AppError, register_handlers
from app.core.logging import log_request
from app.core.login_limits import LoginLimits


def create_app():
    production = settings.app_env.strip().lower() in {"production", "prod"}
    app = FastAPI(title="FirstGear", openapi_url=None if production else "/openapi.json")
    app.add_middleware(LoginLimits)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[origin.strip() for origin in settings.cors_origins.split(",")],
        allow_methods=["*"], allow_headers=["*"], expose_headers=["X-Request-ID"],
    )
    app.middleware("http")(log_request)
    register_handlers(app)

    @app.get("/health")
    def health(db=Depends(get_db)):
        try:
            db.execute(text("SELECT 1"))
        except SQLAlchemyError:
            raise AppError(503, "DB_UNAVAILABLE", "Database unavailable") from None
        return {"status": "ok"}

    for path in sorted(Path(__file__).with_name("modules").glob("*/router.py")):
        module = import_module(f"app.modules.{path.parent.name}.router")
        app.include_router(module.router, prefix="/v1")
    return app


app = create_app()
