"""Stage 3: turn the selected facts into resume bullets (Gemini), then check them (code).

The model may only reword. Every bullet must cite fact IDs, and only facts that `select()` chose
for that entry. The prompt is built from contact-stripped data and is checked for the user's phone,
email and links before it is sent. After the model answers, `validate()` runs; bullets it rejects
(uncited, unknown fact, wrong entry) are regenerated once, and any that are still rejected are
dropped. All other flags are kept and returned for the review screen.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from app.config import Config
from app.llm import LLMClient, LLMError
from app.models import (
    Bullet,
    Fact,
    ParsedJD,
    Profile,
    Reject,
    Rewrite,
    RewriteResult,
    RewriteSummary,
    Selection,
    ValidationReport,
)
from app.pipeline.validate import validate
from app.profile import assert_no_contact, read_readme, strip_contact

log = logging.getLogger(__name__)

_STAGE = "rewrite"

_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["bullets", "suggestions"],
    "additionalProperties": False,
    "properties": {
        "bullets": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["entry_id", "fact_ids", "text", "bold_phrases"],
                "additionalProperties": False,
                "properties": {
                    "entry_id": {"type": "string"},
                    "fact_ids": {"type": "array", "items": {"type": "string"}},
                    "text": {"type": "string"},
                    "bold_phrases": {"type": "array", "items": {"type": "string"}},
                },
            },
        },
        "summary": {
            "type": "object",
            "required": ["text", "fact_ids"],
            "additionalProperties": False,
            "properties": {
                "text": {"type": "string"},
                "fact_ids": {"type": "array", "items": {"type": "string"}},
            },
        },
        "suggestions": {"type": "array", "items": {"type": "string"}},
    },
}

_PROMPT = """You write resume bullets for a candidate, using ONLY the facts given below.

HARD RULES
- Use only the facts listed under each entry. Do not add skills, tools, employers, dates or numbers
  that are not in those facts. Never invent a number.
- Every bullet cites the ids of the fact(s) it comes from in fact_ids, and only facts listed under
  that same entry. A bullet may combine closely related facts of one entry.
- If the cited facts contain no number, write {placeholder} where the number would go. Never guess one.
- The README text is supporting evidence only. If it disagrees with a fact, the fact wins. Do not
  take numbers from the README.
- Use a job keyword only where it truthfully describes the cited facts. Do not copy sentences from
  the job description.
- If you want to say something you cannot source from the facts, put it in "suggestions" instead.

BULLET FORMAT
- Shape: accomplished [X], as measured by [Y], by doing [Z]. Start with a past-tense action verb
  (present tense only for a role that is still current). No first person (I, my, we).
- One or two lines: at most {max_chars} characters. End with a period.
- No two bullets of the same entry start with the same verb.
- bold_phrases: at most {max_bold}. Copy them exactly from the bullet text. Only numbers and key
  nouns, never a whole sentence.
- Write at most as many bullets for an entry as it has facts listed (fewer if you combine facts).

{summary_rules}
Return JSON only.
{retry_note}
JOB:
{jd}

ENTRIES:
{entries}
"""

_SUMMARY_ON = """SUMMARY
- Also write "summary": 2 to 3 lines, at most {max_summary} characters, from the facts above, with
  the fact ids it comes from in fact_ids. Only claims the facts support. No filler adjectives such
  as passionate, motivated or results-driven. If the facts cannot support one, leave it out.
"""
_SUMMARY_OFF = 'Do not write a summary (leave out the "summary" field).\n'


def _jd_json(jd: ParsedJD) -> str:
    return json.dumps(jd.model_dump(exclude_none=True), indent=1, ensure_ascii=False)


def _plan(selection: Selection, profile: Profile) -> list[tuple[str, Any, list[Fact]]]:
    """(section, entry, selected facts in selection order) for every selected entry."""
    entries = {
        e.id: (section, e)
        for section, items in (
            ("education", profile.education),
            ("experience", profile.experience),
            ("projects", profile.projects),
        )
        for e in items
    }
    plan = []
    for sec in selection.sections:
        for se in sec.entries:
            if se.entry_id not in entries:
                continue
            section, entry = entries[se.entry_id]
            by_id = {f.id: f for f in entry.facts}
            facts = [by_id[i] for i in se.fact_ids if i in by_id]
            if facts:
                plan.append((section, entry, facts))
    return plan


def _entries_json(
    plan: list[tuple[str, Any, list[Fact]]], cfg: Config, only: dict[str, str] | None = None
) -> str:
    rows = []
    for section, e, facts in plan:
        if only is not None and e.id not in only:
            continue
        if section == "education":
            head = {"title": e.institution, "degree": e.degree}
        elif section == "experience":
            head = {"title": e.organization, "role": e.role, "tech": e.tech}
        else:
            head = {"title": e.name, "tech": e.tech}
        row: dict[str, Any] = {"id": e.id, "section": section, **head}
        row["facts"] = [
            {"id": f.id, "did": f.did.strip(), "result": f.result.strip(), "tech": f.tech}
            for f in facts
        ]
        if section == "projects":
            readme = read_readme(e, cfg)  # trimmed, emails and links scrubbed
            if readme:
                row["readme_evidence"] = readme
        rows.append(row)
    return json.dumps(rows, indent=1, ensure_ascii=False)


def _build_prompt(
    plan: list[tuple[str, Any, list[Fact]]],
    jd: ParsedJD,
    cfg: Config,
    want_summary: bool,
    only: dict[str, str] | None = None,
    retry_note: str = "",
) -> str:
    c = cfg.content
    summary_rules = (
        _SUMMARY_ON.replace("{max_summary}", str(c.max_summary_chars))
        if want_summary
        else _SUMMARY_OFF
    )
    return (
        _PROMPT.replace("{placeholder}", c.placeholder)
        .replace("{max_chars}", str(c.max_bullet_chars))
        .replace("{max_bold}", str(c.max_bold_phrases_per_bullet))
        .replace("{summary_rules}", summary_rules)
        .replace("{retry_note}", retry_note)
        .replace("{jd}", _jd_json(jd))
        .replace("{entries}", _entries_json(plan, cfg, only))
    )


class _Draft:
    """Raw bullets from the model, before ids are assigned."""

    def __init__(self, entry_id: str, fact_ids: list[str], text: str, bold: list[str]):
        self.entry_id, self.fact_ids, self.text, self.bold = entry_id, fact_ids, text, bold


def _drafts(data: dict[str, Any], cfg: Config) -> list[_Draft]:
    out = []
    for raw in data["bullets"]:
        bold = [str(b).strip() for b in raw.get("bold_phrases", []) if str(b).strip()]
        out.append(
            _Draft(
                str(raw["entry_id"]),
                [str(f) for f in raw.get("fact_ids", [])],
                str(raw["text"]).strip(),
                bold[: cfg.content.max_bold_phrases_per_bullet],
            )
        )
    return out


def _out_of_selection(d: _Draft, allowed: dict[str, set[str]]) -> str | None:
    """A message if the draft cites an entry or fact that `select()` did not choose."""
    if d.entry_id not in allowed:
        return f"Entry '{d.entry_id}' was not selected."
    outside = next((f for f in d.fact_ids if f not in allowed[d.entry_id]), None)
    if outside:
        return f"Fact '{outside}' was not selected for '{d.entry_id}'."
    return None


def _number(drafts_by_entry: dict[str, list[_Draft]]) -> list[Bullet]:
    """Assign stable ids `<entry>-b<n>` in entry order."""
    bullets = []
    for entry_id, drafts in drafts_by_entry.items():
        for n, d in enumerate(drafts, start=1):
            bullets.append(
                Bullet(
                    id=f"{entry_id}-b{n}",
                    entry_id=entry_id,
                    fact_ids=d.fact_ids,
                    text=d.text,
                    bold_phrases=d.bold,
                )
            )
    return bullets


def _summary(data: dict[str, Any], allowed_facts: set[str], want: bool, notes: list[str]):
    raw = data.get("summary")
    if raw is None:
        return None, None
    if not want:
        notes.append("The model wrote a summary that was not asked for; dropped it.")
        return None, None
    summary = RewriteSummary(
        text=str(raw["text"]).strip(), fact_ids=[str(f) for f in raw.get("fact_ids", [])]
    )
    outside = next((f for f in summary.fact_ids if f not in allowed_facts), None)
    if outside:
        reject = Reject(
            bullet_id="summary",
            reason="unknown_fact",
            message=f"Fact '{outside}' was not selected.",
        )
        return summary, reject
    return summary, None


def rewrite(
    selection: Selection, jd: ParsedJD, profile: Profile, llm: LLMClient, cfg: Config
) -> RewriteResult:
    """Write bullets (and a summary if the selection asks for one) from the selected facts."""
    safe = strip_contact(profile)
    plan = _plan(selection, safe)
    allowed = {e.id: {f.id for f in facts} for _, e, facts in plan}
    all_facts = {f for ids in allowed.values() for f in ids}
    want_summary = selection.include_summary and bool(plan)
    notes: list[str] = []

    def ask(only: dict[str, str] | None, summary: bool, retry_note: str = "") -> dict[str, Any]:
        prompt = _build_prompt(plan, jd, cfg, summary, only, retry_note)
        assert_no_contact(prompt, profile, _STAGE)
        return llm.generate_json(_STAGE, prompt, _SCHEMA)

    if not plan:
        empty = Rewrite(bullets=[])
        return RewriteResult(rewrite=empty, report=ValidationReport(), notes=notes)

    data = ask(None, want_summary)
    suggestions = [str(s) for s in data.get("suggestions", [])]

    # ---- first pass: group by entry, set aside anything outside the selection
    kept: dict[str, list[_Draft]] = {e.id: [] for _, e, _ in plan}
    problems: dict[str, list[str]] = {}
    for d in _drafts(data, cfg):
        why = _out_of_selection(d, allowed)
        if why:
            problems.setdefault(d.entry_id if d.entry_id in kept else "", []).append(why)
            continue
        kept[d.entry_id].append(d)
    for entry_id, drafts in kept.items():
        limit = len(allowed[entry_id])
        if len(drafts) > limit:
            notes.append(
                f"Entry '{entry_id}': kept {limit} of {len(drafts)} bullets (one per fact)."
            )
            kept[entry_id] = drafts[:limit]

    summary, summary_reject = _summary(data, all_facts, want_summary, notes)
    if want_summary and summary is None:
        notes.append("A summary was selected but the model wrote none; the resume has no summary.")

    def check(summary_obj) -> ValidationReport:
        return validate(Rewrite(bullets=_number(kept), summary=summary_obj), safe, cfg)

    report = check(summary)
    rejected = {r.bullet_id: r for r in report.rejects}
    bad_summary = summary_reject is not None or "summary" in rejected
    id_to_draft = {b.id: d for b, d in zip(_number(kept), [d for ds in kept.values() for d in ds])}

    # ---- one regeneration for entries that lost a bullet (and for a rejected summary)
    redo_entries: dict[str, str] = {}
    for bullet_id, rej in rejected.items():
        if bullet_id in id_to_draft:
            entry_id = id_to_draft[bullet_id].entry_id
            redo_entries.setdefault(entry_id, rej.message)
    for entry_id, msgs in problems.items():
        if entry_id in kept:
            redo_entries.setdefault(entry_id, "; ".join(msgs))
    stray = problems.get("", [])
    for msg in stray:
        notes.append(f"Dropped a bullet citing something outside the selection: {msg}")

    if redo_entries or bad_summary:
        for entry_id, msg in redo_entries.items():
            notes.append(f"Entry '{entry_id}': regenerated once ({msg})")
        if bad_summary:
            notes.append("Summary: regenerated once (it cited facts that are not allowed).")
        gone = {bid for bid in rejected if bid in id_to_draft}
        survivors = {
            entry_id: [d for d in drafts if not _is_rejected(d, id_to_draft, gone)]
            for entry_id, drafts in kept.items()
        }
        note = (
            "\nSECOND TRY: your previous answer broke the rules for the entries and summary below. "
            "Write only the bullets that are still missing for them, citing only listed facts "
            "of the same entry.\n"
            + "\n".join(f"- {eid}: {m}" for eid, m in redo_entries.items())
            + "\n"
        )
        try:
            again = ask(redo_entries or None, bad_summary, note)
        except LLMError as exc:  # the first answer is still usable; never lose it
            notes.append(f"Regeneration failed ({type(exc).__name__}); dropped the rejected items.")
            again = {"bullets": []}
        kept = survivors
        for d in _drafts(again, cfg):
            room = d.entry_id in redo_entries and len(kept[d.entry_id]) < len(allowed[d.entry_id])
            if room and not _out_of_selection(d, allowed):
                kept[d.entry_id].append(d)
        if bad_summary:
            summary, again_reject = _summary(again, all_facts, want_summary, notes)
            if again_reject is not None:
                summary = None
        report = check(summary)

    # ---- anything still rejected is dropped, never shown
    still = {r.bullet_id for r in report.rejects}
    if still:
        ids = {b.id: d for b, d in zip(_number(kept), [d for ds in kept.values() for d in ds])}
        for bid in sorted(still - {"summary"}):
            notes.append(f"Bullet '{bid}' was still rejected after one retry; dropped it.")
        gone = {bid for bid in still if bid in ids}
        kept = {
            entry_id: [d for d in drafts if not _is_rejected(d, ids, gone)]
            for entry_id, drafts in kept.items()
        }
        if "summary" in still:
            notes.append("The summary was still rejected after one retry; dropped it.")
            summary = None
        report = check(summary)

    final = Rewrite(bullets=_number(kept), summary=summary, suggestions=suggestions)
    for note in notes:
        log.warning("rewrite: %s", note)
    return RewriteResult(rewrite=final, report=report, notes=notes)


def _is_rejected(d: _Draft, id_to_draft: dict[str, _Draft], gone: set[str]) -> bool:
    return any(id_to_draft[bid] is d for bid in gone)
