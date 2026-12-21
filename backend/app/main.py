"""App FastAPI do nota-fiscal-ia."""
from pathlib import Path

from fastapi import FastAPI


def create_app(db_path: Path | None = None) -> FastAPI:
    app = FastAPI(title="nota-fiscal-ia", version="0.1.0")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
