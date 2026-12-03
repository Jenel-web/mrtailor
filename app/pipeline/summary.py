"""Stage 3b: write the summary last, from the final page only (Gemini), then check it (code).

The summary never sees profile facts that are not on the page: the prompt is built from the final
resume content (bullets, entry headers, tech lines, skills). After the model answers, code checks:
cited facts exist and belong to entries on the page, numbers and tools (via `validate()`), every
content word appears on the page (else NOT_IN_SOURCE and rejected), no banned word, and no more
rendered lines than `content.max_summary_lines`. A rejected summary is regenerated once; if it is
still rejected the resume has no summary. Contact details never reach the prompt.
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Callable
from typing import Any

from app.config import Config
from app.llm import LLMClient, LLMError
from app.models import (
    Flag,
    ParsedJD,
    Profile,
    Reject,
    ResumeContent,
    Rewrite,
    RewriteSummary,
    SummaryResult,
    ValidationReport,
)
from app.pipeline.validate import validate
from app.profile import assert_no_contact, strip_contact

__all__ = ["check_summary", "page_facts", "write_summary"]

log = logging.getLogger(__name__)

_STAGE = "summary"

_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["text", "fact_ids"],
    "additionalProperties": False,
    "properties": {
        "text": {"type": "string"},
        "fact_ids": {"type": "array", "items": {"type": "string"}},
    },
}

_PROMPT = """You write the summary line of a resume, using ONLY what is already on the finished page.

HARD RULES
- The PAGE below is the whole resume. Every claim in the summary must be supported by something
  on the PAGE: a bullet, a project, an experience entry, the education or the skills. Reuse the
  PAGE's own words for skills, tools and fields. Do not mention any skill, tool, technology,
  domain, platform or number that the PAGE does not show.
- At most {max_lines} lines: at most {max_chars} characters. One or two short sentences.
- Never use the words expertise, expert, proven or passionate, and no filler adjectives such as
  motivated or results-driven. Say "experience" or "capability" instead.
- No first person (I, my, we). Do not copy sentences from the job description.
- Cite in fact_ids the ids listed under "cite" for the PAGE entries your claims come from, and no
  other ids.
{retry_note}
Return JSON only: {"text": ..., "fact_ids": [...]}.

JOB:
{jd}

PAGE:
{page}
"""

_WORD = re.compile(r"[A-Za-z][A-Za-z0-9+#]*")


def _forms(word: str) -> set[str]:
    """The word and its plain inflections (tested/tests/test; database/databases;
    engineer/engineering). Matching needs a shared form, so unrelated words that merely start the
    same (leaderboard, leadership) do not match."""
    w = word.lower()
    forms = {w}
    for ending, minimum in (("ing", 3), ("ed", 3), ("es", 3), ("s", 3), ("d", 3), ("ly", 3)):
        if w.endswith(ending) and len(w) - len(ending) >= minimum:
            root = w[: -len(ending)]
            forms.add(root)
            if ending == "ing":
                forms.add(root + "e")  # making -> make
    return forms


def _terms(text: str) -> list[str]:
    """Words of two or more letters (one-letter words claim nothing)."""
    return [w for w in _WORD.findall(text.replace("-", " ")) if len(w) >= 2]


_TOKEN = re.compile(
    r"(?P<num>(?P<dollar>\$?)(?P<val>\d[\d,]*(?:\.\d+)?)(?P<mark>(?:%|[kKmMbB]\b|x\b)\+?|\+)?)"
    r"|(?P<word>[A-Za-z][A-Za-z0-9+#]*)"
)
_CONTEXT_WORDS = 3  # how far from a number its describing word may be


def _number_uses(text: str, generic: set[str]) -> list[tuple[str, str | None]]:
    """(number with its $ / % / k / x / + marker, the word it counts) for every number.

    The counted word is the nearest non-generic word after the number (within 3 words), else the
    nearest one before it; None if there is none, which makes the number unsupported."""
    tokens = [m for m in _TOKEN.finditer(text)]
    uses = []
    for i, m in enumerate(tokens):
        if not m.group("num"):
            continue
        key = f"{m.group('dollar')}{m.group('val').replace(',', '').rstrip('.')}{(m.group('mark') or '').lower()}"
        word = None
        after = [t.group("word") for t in tokens[i + 1 :] if t.group("word")][:_CONTEXT_WORDS]
        before = [t.group("word") for t in tokens[:i] if t.group("word")][-_CONTEXT_WORDS:]
        for cand in [*after, *reversed(before)]:
            if cand.lower() not in generic:
                word = cand
                break
        uses.append((key, word))
    return uses


def _unsupported_numbers(summary: str, page: str, generic: set[str]) -> list[str]:
    """Numbers of the summary that the page does not show the same way: some page line (bullet,
    title) has the same value and marker, and holds the word the summary counts with it
    ("85% coverage" needs "coverage" in the bullet that has 85%). A number with no counted word
    is unsupported."""
    lines = [
        ({k for k, _ in _number_uses(ln, generic)}, {f for w in _terms(ln) for f in _forms(w)})
        for ln in page.splitlines()
    ]
    bad = []
    for key, word in _number_uses(summary, generic):
        ok = word is not None and any(key in keys and _forms(word) & forms for keys, forms in lines)
        if not ok:
            bad.append(key)
    return bad


def _entry_ids(content: ResumeContent) -> list[str]:
    return [e.id for s in content.sections for e in s.entries]


def page_facts(content: ResumeContent, profile: Profile) -> set[str]:
    """Fact ids a summary may cite: the facts the page's bullets cite, plus all facts of an
    on-page entry that has no bullets (an education line), so nothing hidden can be cited."""
    allowed: set[str] = set()
    facts_of = {
        e.id: [f.id for f in e.facts]
        for group in (profile.education, profile.experience, profile.projects)
        for e in group
    }
    for s in content.sections:
        for e in s.entries:
            cited = {f for b in e.bullets for f in b.fact_ids}
            allowed |= cited if e.bullets else set(facts_of.get(e.id, []))
    return allowed


def _page_json(content: ResumeContent, profile: Profile) -> tuple[str, str]:
    """(prompt JSON, plain text of the page for the word check). Never holds contact details."""
    facts_of = {
        e.id: [f.id for f in e.facts]
        for group in (profile.education, profile.experience, profile.projects)
        for e in group
    }
    rows: list[dict[str, Any]] = []
    text: list[str] = []
    for s in content.sections:
        if s.kind == "skills":
            skills = [{"category": g.category, "items": list(g.items)} for g in s.skills]
            rows.append({"section": "skills", "skills": skills})
            text += [f"{g.category} {' '.join(g.items)}" for g in s.skills]
        elif s.entries:
            for e in s.entries:
                cite = sorted({f for b in e.bullets for f in b.fact_ids}) or facts_of.get(e.id, [])
                row = {
                    "section": s.kind,
                    "id": e.id,
                    "title": e.title,
                    "subtitle": e.subtitle,
                    "cite": cite,
                    "bullets": [b.text for b in e.bullets],
                }
                rows.append(row)
                text += [e.title, e.subtitle or ""] + [b.text for b in e.bullets]
    return json.dumps(rows, indent=1, ensure_ascii=False), "\n".join(text)


def _flag(code: str, severity: str, message: str, items: list[str]) -> Flag:
    return Flag(code=code, severity=severity, bullet_id="summary", message=message, items=items)  # type: ignore[arg-type]


def _check(
    summary: RewriteSummary,
    content: ResumeContent,
    profile: Profile,
    cfg: Config,
    page_text: str,
    measure_lines: Callable[[str], int] | None,
) -> ValidationReport:
    flags: list[Flag] = []
    rejects: list[Reject] = []

    def reject(reason: str, message: str) -> None:
        rejects.append(Reject(bullet_id="summary", reason=reason, message=message))  # type: ignore[arg-type]

    allowed = page_facts(content, profile)
    outside = next((f for f in summary.fact_ids if f not in allowed), None)
    if summary.fact_ids and outside:
        reject("unknown_fact", f"Fact '{outside}' is not on the page.")
        return ValidationReport(flags=flags, rejects=rejects)

    base = validate(Rewrite(bullets=[], summary=summary), profile, cfg)
    flags += base.flags
    rejects += base.rejects
    if base.rejects:
        return ValidationReport(flags=flags, rejects=rejects)
    if any(f.code == "NOT_IN_SOURCE" for f in base.flags):
        items = sorted({i for f in base.flags if f.code == "NOT_IN_SOURCE" for i in f.items})
        reject("not_on_page", f"Not supported by the cited facts: {', '.join(items)}.")

    v = cfg.validation
    on_page: set[str] = set()
    for w in _terms(page_text):
        on_page |= _forms(w)
    generic = {w.lower() for w in v.summary_generic_words}
    unsupported = sorted(
        {
            w.lower()
            for w in _terms(summary.text)
            if w.lower() not in generic and not _forms(w) & on_page
        }
        | set(_unsupported_numbers(summary.text, page_text, generic))
    )
    if unsupported:
        flags.append(
            _flag(
                "NOT_IN_SOURCE",
                "danger",
                f"Not shown anywhere on the page: {', '.join(unsupported)}.",
                unsupported,
            )
        )
        reject("not_on_page", f"Not shown on the page: {', '.join(unsupported)}.")

    if cfg.content.placeholder.lower() in summary.text.lower():
        reject("banned_word", f"Do not write placeholder text ({cfg.content.placeholder}).")
    low = summary.text.lower()
    banned = [w for w in v.summary_banned_words if re.search(rf"\b{re.escape(w)}\b", low)]
    if banned:
        flags.append(_flag("BAD_FORMAT", "warning", f"Banned words: {', '.join(banned)}.", banned))
        reject("banned_word", f"Do not use: {', '.join(banned)}.")

    limit = cfg.content.max_summary_lines
    if measure_lines is not None:
        lines = measure_lines(summary.text)
        if lines > limit:
            flags.append(
                _flag("TOO_LONG", "warning", f"Summary is {lines} lines (max {limit}).", [])
            )
            reject("too_many_lines", f"The summary took {lines} lines; the limit is {limit}.")
    return ValidationReport(flags=flags, rejects=rejects)


def write_summary(
    content: ResumeContent,
    jd: ParsedJD,
    profile: Profile,
    llm: LLMClient,
    cfg: Config,
    measure_lines: Callable[[str], int] | None = None,
) -> SummaryResult:
    """Write and check the summary for the final page `content`. Returns summary=None (with a
    note) if there is nothing to summarize or it is still rejected after one regeneration."""
    safe = strip_contact(profile)
    notes: list[str] = []
    if not _entry_ids(content):
        return SummaryResult(notes=["No entries on the page; no summary."])
    page, page_text = _page_json(content, safe)

    def ask(retry_note: str) -> RewriteSummary | None:
        prompt = (
            _PROMPT.replace("{max_lines}", str(cfg.content.max_summary_lines))
            .replace("{max_chars}", str(cfg.content.max_summary_chars))
            .replace("{retry_note}", retry_note)
            .replace("{jd}", json.dumps(jd.model_dump(exclude_none=True), indent=1))
            .replace("{page}", page)
        )
        assert_no_contact(prompt, profile, _STAGE)
        data = llm.generate_json(_STAGE, prompt, _SCHEMA)
        text = str(data.get("text", "")).strip()
        if not text:
            return None
        return RewriteSummary(text=text, fact_ids=[str(f) for f in data.get("fact_ids", [])])

    summary = ask("")
    if summary is None:
        return SummaryResult(notes=["The model wrote no summary."])
    report = _check(summary, content, safe, cfg, page_text, measure_lines)
    if report.rejects:
        why = "; ".join(r.message for r in report.rejects)
        notes.append(f"Summary regenerated once ({why})")
        note = (
            "\nSECOND TRY: your previous summary was rejected: "
            + why
            + " Write a new one that fixes this, using only words shown on the PAGE.\n"
        )
        try:
            again = ask(note)
        except LLMError as exc:
            notes.append(f"Summary regeneration failed ({type(exc).__name__}); no summary.")
            again = None
        if again is None:
            return SummaryResult(notes=notes)
        summary = again
        report = _check(summary, content, safe, cfg, page_text, measure_lines)
        if report.rejects:
            notes.append("The summary was still rejected after one retry; dropped it.")
            return SummaryResult(notes=notes)
    for n in notes:
        log.warning("summary: %s", n)
    return SummaryResult(summary=summary, report=report, notes=notes)


def check_summary(
    summary: RewriteSummary,
    content: ResumeContent,
    profile: Profile,
    cfg: Config,
    measure_lines: Callable[[str], int] | None = None,
) -> ValidationReport:
    """Check an already-written summary against the final page (no model call)."""
    _, page_text = _page_json(content, strip_contact(profile))
    return _check(summary, content, strip_contact(profile), cfg, page_text, measure_lines)
