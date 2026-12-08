from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_allowed_origins
from .routes.classify import router as classification_router


def create_app() -> FastAPI:
    app = FastAPI(
        title="SortSmart API",
        description="Backend API for waste identification and recycling guidance.",
        version="0.1.0",
    )
    allowed_origins = get_allowed_origins()
    if allowed_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=allowed_origins,
            allow_methods=["GET", "POST"],
            allow_headers=["Content-Type"],
            expose_headers=["X-SortSmart-Classifier"],
            allow_credentials=False,
        )
    app.include_router(classification_router)
    app.add_api_route("/", root, methods=["GET"])
    app.add_api_route("/api/health", health, methods=["GET"])
    return app


def root() -> dict[str, str]:
    return {"message": "Welcome to SortSmart API"}


def health() -> dict[str, str]:
    return {"status": "ok", "service": "SortSmart API"}


app = create_app()
