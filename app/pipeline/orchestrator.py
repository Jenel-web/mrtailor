"""Runs the five stages in order and writes the run log (implemented in T09)."""

from __future__ import annotations

from collections.abc import Callable

from app.config import Config
from app.llm import LLMClient
from app.models import Profile, RunResult


def run_pipeline(
    jd_text: str,
    profile: Profile,
    llm: LLMClient,
    cfg: Config,
    on_step: Callable[[str], None] | None = None,
    cancel: Callable[[], bool] | None = None,
) -> RunResult:
    raise NotImplementedError("T09")
