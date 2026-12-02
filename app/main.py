"""FastAPI app factory."""

from __future__ import annotations

from fastapi import FastAPI

from app.config import Config, load_config
from app.web import routes_review, routes_run


def create_app(cfg: Config | None = None) -> FastAPI:
    app = FastAPI(title="Mr. Tailor")
    app.state.config = cfg if cfg is not None else load_config()
    app.include_router(routes_run.router)
    app.include_router(routes_review.router)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
