"""Stage 2: rank profile content against the JD, then select (implemented in T07)."""

from __future__ import annotations

from app.config import Config
from app.llm import LLMClient
from app.models import ParsedJD, Profile, Ranking, Selection


def rank(jd: ParsedJD, profile: Profile, llm: LLMClient, cfg: Config) -> Ranking:
    raise NotImplementedError("T07")


def select(ranking: Ranking, profile: Profile, cfg: Config) -> Selection:
    raise NotImplementedError("T07")
