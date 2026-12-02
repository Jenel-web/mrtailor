"""Stage 3: rewrite selected content in the strict format (implemented in T08)."""

from __future__ import annotations

from app.config import Config
from app.llm import LLMClient
from app.models import ParsedJD, Profile, Rewrite, Selection


def rewrite(
    selection: Selection, jd: ParsedJD, profile: Profile, llm: LLMClient, cfg: Config
) -> Rewrite:
    raise NotImplementedError("T08")
