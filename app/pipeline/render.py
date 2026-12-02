"""Stage 5: render to HTML/PDF and fit to one page (implemented in T03 and T04)."""

from __future__ import annotations

from app.config import Config
from app.models import FitResult, Rendered, ResumeContent


def render(content: ResumeContent, cfg: Config) -> Rendered:
    raise NotImplementedError("T03")


def fit(content: ResumeContent, pool: object, cfg: Config) -> FitResult:
    raise NotImplementedError("T04")
