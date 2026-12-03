"""Stage 1: turn the pasted job description into a structured ParsedJD."""

from __future__ import annotations

from typing import Any

from app.config import Config
from app.llm import LLMClient
from app.models import ParsedJD

_STAGE = "parse_jd"

_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["role", "required_skills", "preferred_skills", "keywords", "responsibilities"],
    "additionalProperties": False,
    "properties": {
        "role": {"type": "string"},
        "company": {"type": "string"},
        "seniority": {"type": "string"},
        "required_skills": {"type": "array", "items": {"type": "string"}},
        "preferred_skills": {"type": "array", "items": {"type": "string"}},
        "keywords": {"type": "array", "items": {"type": "string"}},
        "responsibilities": {"type": "array", "items": {"type": "string"}},
    },
}

_PROMPT = """You read a job description and extract structured facts from it.

Rules:
- Use only what the job description says. Never add skills, tools, or requirements it does not mention.
- required_skills: skills, tools or qualifications the posting says are required or must-have.
- preferred_skills: those it calls preferred, a plus, nice to have or bonus.
- keywords: important terms a recruiter would search for (tools, methods, domain words), copied as written.
- responsibilities: short phrases for what the person will do.
- role: the job title. company and seniority: include only if the text states them, otherwise leave them out.
- Return JSON only.

JOB DESCRIPTION:
{jd}
"""


def parse_jd(text: str, llm: LLMClient, cfg: Config) -> ParsedJD:
    """Parse the pasted JD. Raises LLMError subclasses (which carry the JD) on failure."""
    if not text or not text.strip():
        raise ValueError("The job description is empty.")
    data = llm.generate_json(_STAGE, _PROMPT.replace("{jd}", text.strip()), _SCHEMA)
    return ParsedJD.model_validate(data)
