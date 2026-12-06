"""View model for the read-only review screen (T15): turns a `ReviewState` into what the template
shows. No business logic: wording of flag chips and a word-level diff only."""

import difflib
import re
from dataclasses import dataclass

from app.models import Flag, ReviewBullet, ReviewState

FLAG_LABELS = {
    "NO_METRIC": "No metric",
    "UNCONFIRMED_NUMBER": "Unconfirmed number",
    "NOT_IN_SOURCE": "Not in source",
    "TOO_LONG": "Too long",
    "BAD_FORMAT": "Bad format",
    "DUPLICATE_VERB": "Repeated verb",
    "WEAK_COVERAGE": "Weak coverage",
}
WARNING_LABELS = {
    "WEAK_COVERAGE": "Weak coverage",
    "UNDER_FILLED": "Page is not full",
    "OVER_FULL": "Page is too full",
    "UNCOVERED": "Requirements not covered",
}
SECTION_TITLES = {"education": "EDUCATION", "experience": "EXPERIENCE", "projects": "PROJECTS"}
_WORD = re.compile(r"\S+")


@dataclass
class DiffPart:
    kind: str  # "same", "add" or "del"
    text: str


def word_diff(original: str, rewrite: str) -> list[DiffPart]:
    """Word-level diff of the source fact text against the rewrite. Words are compared as written."""
    a, b = _WORD.findall(original), _WORD.findall(rewrite)
    parts: list[DiffPart] = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if tag == "equal":
            parts.append(DiffPart("same", " ".join(b[j1:j2])))
            continue
        if i2 > i1:
            parts.append(DiffPart("del", " ".join(a[i1:i2])))
        if j2 > j1:
            parts.append(DiffPart("add", " ".join(b[j1:j2])))
    return parts


def flag_chip(flag: Flag) -> dict:
    danger = flag.severity == "danger"
    return {
        "kind": "danger" if danger else "warning",
        "icon": "⊘" if danger else "⚠",
        "label": FLAG_LABELS.get(flag.code, flag.code),
        "message": flag.message,
        "code": flag.code,
    }


def bullet_row(bullet: ReviewBullet, entry_title: str) -> dict:
    flags = [flag_chip(f) for f in bullet.flags]
    severity = "danger" if any(f["kind"] == "danger" for f in flags) else (
        "warn" if flags else ""
    )
    source = " ".join(f.text for f in bullet.source_facts)
    return {
        "id": bullet.id,
        "text": bullet.text,
        "status": bullet.status,
        "accepted": bullet.status != "unreviewed",
        "severity": severity,
        "flagged": bool(flags),
        "flags": flags,
        "entry_title": entry_title,
        "sources": [{"id": f.id, "text": f.text} for f in bullet.source_facts],
        "diff": word_diff(source, bullet.text) if source else [],
        "has_source": bool(bullet.source_facts),
    }


def _count(counts, key: str) -> int:
    return counts[key] if isinstance(counts, dict) else getattr(counts, key)


def _all_flagged(counts) -> bool:
    n = _count(counts, "bullets")
    return n > 0 and _count(counts, "flagged") >= n


def warning_item(text: str) -> dict:
    """A run-level warning as `{label, text}`. Warnings arrive as 'CODE: sentence'."""
    code, sep, rest = text.partition(":")
    if sep and code in WARNING_LABELS:
        return {"code": code, "label": WARNING_LABELS[code], "text": rest.strip()}
    return {"code": "", "label": "Note", "text": text}


def review_view(state: ReviewState) -> dict:
    sections = []
    for sec in state.sections:
        entries = [
            {"id": e.id, "title": e.title, "bullets": [bullet_row(b, e.title) for b in e.bullets]}
            for e in sec.entries
        ]
        sections.append(
            {"kind": sec.kind, "title": SECTION_TITLES[sec.kind], "reason": sec.reason, "entries": entries}
        )
    return {
        "sections": sections,
        "counts": state.counts,
        "summary": state.summary,
        "suggestions": state.suggestions,
        "warnings": state.warnings,
        "warning_items": [warning_item(w) for w in state.warnings],
        "no_bullets": _count(state.counts, "bullets") == 0,
        "all_flagged": _all_flagged(state.counts),
        "overflows": state.overflows,
        "can_undo": state.can_undo,
        "pages": state.pages,
        "fill_pct": None if state.fill is None else round(state.fill * 100),
    }
