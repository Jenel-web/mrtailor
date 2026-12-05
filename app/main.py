"""FastAPI app factory. Run with: uvicorn app.main:create_app --factory"""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.config import Config, load_config
from app.profile import ProfileError, load_profile
from app.web import routes_review, routes_run, routes_ui


def create_app(cfg: Config | None = None, check_profile: bool = True) -> FastAPI:
    """Build the app. With check_profile, exit with a clear message if the profile is bad."""
    cfg = cfg if cfg is not None else load_config()
    app = FastAPI(title="Mr. Tailor")
    app.state.config = cfg
    if check_profile:
        try:
            app.state.profile = load_profile(cfg.paths.profile, cfg)
        except ProfileError as exc:
            print(f"\nProfile error: {exc}\n", file=sys.stderr)
            raise SystemExit(1) from None
    app.include_router(routes_run.router)
    app.include_router(routes_review.router)
    app.include_router(routes_ui.router)
    app.mount("/static", StaticFiles(directory=Path(__file__).resolve().parent / "static"), name="static")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app
