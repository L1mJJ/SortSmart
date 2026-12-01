from fastapi import FastAPI

from .routes.classify import router as classification_router


app = FastAPI(
    title="SortSmart API",
    description="Backend API for waste identification and recycling guidance.",
    version="0.1.0",
)
app.include_router(classification_router)


@app.get("/")
def root() -> dict[str, str]:
    return {"message": "Welcome to SortSmart API"}


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "SortSmart API"}
