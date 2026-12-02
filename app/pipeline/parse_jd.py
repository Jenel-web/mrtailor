"""Stage 1: parse the pasted job description (implemented in T06)."""

from __future__ import annotations

from app.config import Config
from app.llm import LLMClient
from app.models import ParsedJD


def parse_jd(text: str, llm: LLMClient, cfg: Config) -> ParsedJD:
    raise NotImplementedError("T06")
