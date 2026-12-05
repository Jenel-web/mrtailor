"""Stage 1: turn the pasted job description into a structured ParsedJD."""

from __future__ import annotations

from typing import Any

from app.config import Config
from app.llm import LLMClient
from app.models import ROLE_TYPES, ParsedJD

_STAGE = "parse_jd"

_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": [
        "role",
        "required_skills",
        "preferred_skills",
        "keywords",
        "responsibilities",
        "role_type",
        "requirements",
    ],
    "additionalProperties": False,
    "properties": {
        "role": {"type": "string"},
        "company": {"type": "string"},
        "seniority": {"type": "string"},
        "required_skills": {"type": "array", "items": {"type": "string"}},
        "preferred_skills": {"type": "array", "items": {"type": "string"}},
        "keywords": {"type": "array", "items": {"type": "string"}},
        "responsibilities": {"type": "array", "items": {"type": "string"}},
        "role_type": {"type": "string", "enum": list(ROLE_TYPES)},
        "requirements": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["text", "kind", "category", "weight", "related_concepts"],
                "additionalProperties": False,
                "properties": {
                    "text": {"type": "string"},
                    "kind": {"type": "string", "enum": ["required", "preferred"]},
                    "category": {"type": "string"},
                    "weight": {"type": "integer"},
                    "related_concepts": {"type": "array", "items": {"type": "string"}},
                },
            },
        },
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
- role_type: the kind of job: ai_ml (machine learning, LLM, data science research, AI engineering), software_engineering, qa (testing, quality, operations support), data (analytics, data engineering) or other. Judge by what the person will actually do.
- requirements: one item per distinct skill, concept or qualification the posting asks for, at most 20, merging duplicates. Split a sentence that lists several things into separate items ("LangGraph, RAG, tool calling" is three items; "Python and SQL" is two). Keep each text short (under 10 words). For each:
  - text: the requirement in the posting's own words.
  - kind: required or preferred.
  - category: a short field label such as ML/LLM, backend, frontend, QA, data, communication, education.
  - weight: 3 = must have or central to the job, 2 = important, 1 = nice to have.
  - related_concepts: 3 to 6 other things a recruiter would accept as real evidence of this requirement, even if the posting never uses those words. Think by meaning. Examples: "LLM guardrails" is also shown by output validation, PII scrubbing, grounding on facts, human-in-the-loop review. "Evaluation" is also shown by benchmarks, held-out test sets, test suites, success metrics. "Machine learning algorithms" is also shown by scoring, classification, anomaly detection, retrieval and ranking. "Testing" is also shown by test suites, end-to-end tests, load tests, bug reports.
  - For an LLM, AI or machine learning requirement, also think about how people control and measure models: guardrails, output validation, evaluation, benchmarking, grounding, local models, PII handling.
  - These related concepts are search hints only. They are not requirements and are never added to the candidate's resume.
- Return JSON only.

JOB DESCRIPTION:
{jd}
"""


def _clean(data: dict[str, Any]) -> dict[str, Any]:
    """Make the model's extras safe: an unknown role type becomes other, weights are clamped to
    1 to 3, blank requirements and concepts are dropped. The core fields are left as they are."""
    out = dict(data)
    if out.get("role_type") not in ROLE_TYPES:
        out["role_type"] = "other"
    reqs = []
    for raw in out.get("requirements") or []:
        text = str(raw.get("text", "")).strip()
        if not text:
            continue
        try:
            weight = min(3, max(1, int(raw.get("weight", 2))))
        except (TypeError, ValueError):
            weight = 2
        concepts = [str(c).strip() for c in raw.get("related_concepts") or [] if str(c).strip()]
        reqs.append(
            {
                "text": text,
                "kind": "preferred" if raw.get("kind") == "preferred" else "required",
                "category": str(raw.get("category") or "general").strip() or "general",
                "weight": weight,
                "related_concepts": list(dict.fromkeys(concepts)),
            }
        )
    out["requirements"] = reqs
    return out


def parse_jd(text: str, llm: LLMClient, cfg: Config) -> ParsedJD:
    """Parse the pasted JD. Raises LLMError subclasses (which carry the JD) on failure."""
    if not text or not text.strip():
        raise ValueError("The job description is empty.")
    data = llm.generate_json(_STAGE, _PROMPT.replace("{jd}", text.strip()), _SCHEMA)
    return ParsedJD.model_validate(_clean(data))
