"""Stage 3: turn the selected facts into resume bullets (Gemini), then check them (code).

The model may only reword. Every bullet must cite fact IDs, and only facts that `select()` chose
for that entry. The prompt is built from contact-stripped data and is checked for the user's phone,
email and links before it is sent. After the model answers, `validate()` runs; bullets it rejects
(uncited, unknown fact, wrong entry) are regenerated once, and any that are still rejected are
dropped. The summary is not written here (see `summary.py`). All other flags are kept and returned for the review screen.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from app.config import Config
from app.llm import LLMClient, LLMError
from app.models import (
    Bullet,
    Fact,
    ParsedJD,
    Profile,
    Rewrite,
    RewriteResult,
    Selection,
    ValidationReport,
)
from app.pipeline.validate import WORDING_PREFIX, validate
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
        "suggestions": {"type": "array", "items": {"type": "string"}},
    },
}

_PROMPT = """You write resume bullets for a candidate, using ONLY the facts given below.

HARD RULES
- Use only the facts listed under each entry. Do not add skills, tools, employers, dates or numbers
  that are not in those facts. Never invent a number.
- Every bullet cites the ids of the fact(s) it comes from in fact_ids, and only facts listed under
  that same entry. A bullet may combine closely related facts of one entry.
- If the cited facts contain no real number, write the bullet WITHOUT a metric clause. Never write a
  placeholder such as [ADD METRIC], never guess a number, and never describe a result that is only
  descriptive (not a number or a measurable outcome) as if it were measured.
- A number written in square brackets in a fact, such as [15], is unconfirmed. If you use it, copy it
  exactly as written, brackets included.
- The README text is supporting evidence only. If it disagrees with a fact, the fact wins. Do not
  take numbers from the README.
- Use a job keyword only where it truthfully describes the cited facts. Do not copy sentences from
  the job description.
- If you want to say something you cannot source from the facts, put it in "suggestions" instead.

LEAD WITH WHAT THE JOB CARES ABOUT
- This job ({role_type}) values most: {focus}
- Describe each fact from the angle that matters to this job, using the natural words of that field,
  but only where they truthfully describe the cited facts. Example for an AI role: a fact about
  code-level guardrails around local LLMs becomes "Enforced guardrails around local LLMs ...", not
  "Wrote rules". Never say a fact involves AI, an LLM, a model, retrieval or any other technique
  unless the fact (or its tech list) says so.
- Put the part of the fact that matches the job first, then the number, then the method. Leave out
  details the reader of this job does not care about.
- If an entry has little to do with the job's field, lead with its strongest real outcome: users or
  scale first, then time saved or errors prevented, then security or reliability. The facts give
  the numbers; never add one.

BULLET FORMAT
- Say what was achieved, the result if the facts give a real one, and how it was done. This order
  is a guide for the content, not wording: never write the phrases {banned_phrases}.
  Style to aim for: "Monitored 100+ concurrent students across 2 live exams by delivering a
  Chrome extension and live proctor dashboard." (its bold_phrases would be ["100+ concurrent students"])
- Start with a past-tense action verb (present tense only for a role that is still current) that
  matches what was really done: built, delivered, designed, secured, automated, benchmarked. Never
  start with any of: {banned_verbs}. No first person (I, my, we).
- ONE clear sentence, never two and never a run-on: at most {max_commas} commas, {max_ands} "and"s
  and {max_by} "by". At most {max_chars} characters. End with a period. Do not chain participles
  ("built from ...", "consisting of ...", "featuring ...").
- The opening verb must name what the cited facts really show. "Tested" for running test cases, not
  "Audited"; "Benchmarked" only if the facts compare or measure; "Secured" only if the facts say
  something was protected. If unsure, use the plain verb the fact itself uses (built, wrote, ran,
  fixed, filed, hosted).
- No two bullets of the same entry start with the same verb. Across the whole resume, use any one
  opening verb at most {verb_max} times; vary your verbs.
- bold_phrases: at most {max_bold}. Copy them exactly from the bullet text. Only numbers and key
  nouns, never a whole sentence. The bullet "text" is plain text: never put asterisks, markdown or
  any other markup in it.
- Write at most as many bullets for an entry as it has facts listed (fewer if you combine facts).

The summary is written later, from the finished page. Do not write one.
Return JSON only.
{retry_note}
JOB:
{jd}

ENTRIES:
{entries}
"""


def _jd_json(jd: ParsedJD) -> str:
    return json.dumps(jd.for_writing(), indent=1, ensure_ascii=False)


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
    only: dict[str, str] | None = None,
    retry_note: str = "",
) -> str:
    c = cfg.content
    return (
        _PROMPT.replace(
            "{banned_phrases}", ", ".join(f'"{p}"' for p in cfg.validation.banned_phrases)
        )
        .replace("{banned_verbs}", ", ".join(cfg.validation.banned_verbs))
        .replace("{verb_max}", str(cfg.validation.verb_max_uses))
        .replace("{max_chars}", str(c.max_bullet_chars))
        .replace("{max_commas}", str(cfg.validation.max_commas))
        .replace("{max_ands}", str(cfg.validation.max_ands))
        .replace("{max_by}", str(cfg.validation.max_by))
        .replace("{max_bold}", str(c.max_bold_phrases_per_bullet))
        .replace("{role_type}", jd.role_type)
        .replace("{focus}", cfg.role_focus.get(jd.role_type, cfg.role_focus["other"]))
        .replace("{retry_note}", retry_note)
        .replace("{jd}", _jd_json(jd))
        .replace("{entries}", _entries_json(plan, cfg, only))
    )


_BOLD_MARKUP = re.compile(r"\*\*(.+?)\*\*")


def _plain(text: str, bold: list[str]) -> tuple[str, list[str]]:
    """Models sometimes write **bold** markdown into the text. Keep the words, drop the asterisks
    and treat what was starred as a bold phrase (the renderer does the bolding)."""
    found = [m.strip() for m in _BOLD_MARKUP.findall(text)]
    clean = _BOLD_MARKUP.sub(lambda m: m.group(1), text).replace("**", "").strip()
    return clean, [b for b in [*bold, *found] if b and b in clean]


class _Draft:
    """Raw bullets from the model, before ids are assigned."""

    def __init__(self, entry_id: str, fact_ids: list[str], text: str, bold: list[str]):
        self.entry_id, self.fact_ids, self.text, self.bold = entry_id, fact_ids, text, bold


def _drafts(data: dict[str, Any], cfg: Config) -> list[_Draft]:
    out = []
    for raw in data["bullets"]:
        bold = [str(b).replace("**", "").strip() for b in raw.get("bold_phrases", [])]
        text, bold = _plain(str(raw["text"]), [b for b in bold if b])
        out.append(
            _Draft(
                str(raw["entry_id"]),
                [str(f) for f in raw.get("fact_ids", [])],
                text,
                list(dict.fromkeys(bold))[: cfg.content.max_bold_phrases_per_bullet],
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


def rewrite(
    selection: Selection, jd: ParsedJD, profile: Profile, llm: LLMClient, cfg: Config
) -> RewriteResult:
    """Write bullets from the selected facts. The summary is a separate, later stage."""
    safe = strip_contact(profile)
    plan = _plan(selection, safe)
    allowed = {e.id: {f.id for f in facts} for _, e, facts in plan}
    notes: list[str] = []

    def ask(only: dict[str, str] | None, retry_note: str = "") -> dict[str, Any]:
        prompt = _build_prompt(plan, jd, cfg, only, retry_note)
        assert_no_contact(prompt, profile, _STAGE)
        return llm.generate_json(_STAGE, prompt, _SCHEMA)

    if not plan:
        empty = Rewrite(bullets=[])
        return RewriteResult(rewrite=empty, report=ValidationReport(), notes=notes)

    data = ask(None)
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

    def check() -> ValidationReport:
        return validate(Rewrite(bullets=_number(kept)), safe, cfg)

    report = check()
    rejected = {r.bullet_id: r for r in report.rejects}
    id_to_draft = {b.id: d for b, d in zip(_number(kept), [d for ds in kept.values() for d in ds])}

    # ---- one regeneration for entries that lost a bullet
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

    if redo_entries:
        for entry_id, msg in redo_entries.items():
            notes.append(f"Entry '{entry_id}': regenerated once ({msg})")
        gone = {bid for bid in rejected if bid in id_to_draft}
        survivors = {
            entry_id: [d for d in drafts if not _is_rejected(d, id_to_draft, gone)]
            for entry_id, drafts in kept.items()
        }
        note = (
            "\nSECOND TRY: your previous answer broke the rules for the entries below. "
            "Write only the bullets that are still missing for them, citing only listed facts "
            "of the same entry.\n"
            + "\n".join(f"- {eid}: {m}" for eid, m in redo_entries.items())
            + "\n"
        )
        try:
            again = ask(redo_entries, note)
        except LLMError as exc:  # the first answer is still usable; never lose it
            notes.append(f"Regeneration failed ({type(exc).__name__}); dropped the rejected items.")
            again = {"bullets": []}
        kept = survivors
        for d in _drafts(again, cfg):
            room = d.entry_id in redo_entries and len(kept[d.entry_id]) < len(allowed[d.entry_id])
            if room and not _out_of_selection(d, allowed):
                kept[d.entry_id].append(d)
        report = check()

    # ---- anything still rejected is dropped, never shown
    still = {r.bullet_id for r in report.rejects}
    if still:
        ids = {b.id: d for b, d in zip(_number(kept), [d for ds in kept.values() for d in ds])}
        for bid in sorted(still):
            notes.append(f"Bullet '{bid}' was still rejected after one retry; dropped it.")
        gone = {bid for bid in still if bid in ids}
        kept = {
            entry_id: [d for d in drafts if not _is_rejected(d, ids, gone)]
            for entry_id, drafts in kept.items()
        }
        report = check()

    # ---- one more try for bullets whose wording is poor (G6): a dishonest verb, a run-on, ...
    wording = _wording_problems(report)
    if wording:
        drafts_by_id = {
            b.id: d for b, d in zip(_number(kept), [d for ds in kept.values() for d in ds])
        }
        redo = {
            drafts_by_id[bid].entry_id: msg for bid, msg in wording.items() if bid in drafts_by_id
        }
        for entry_id, msg in redo.items():
            notes.append(f"Entry '{entry_id}': wording asked for again once ({msg})")
        note = (
            "\nSECOND TRY: these bullets have wording problems. Write the entry's bullets again "
            "(one per cited fact, citing only listed facts of the same entry) and fix each "
            "problem: one clear sentence, an honest verb.\n"
            + "\n".join(f"- {eid}: {m}" for eid, m in redo.items())
            + "\n"
        )
        try:
            again = ask(redo, note)
        except LLMError as exc:  # keep what we have
            notes.append(f"Wording retry failed ({type(exc).__name__}); kept the first wording.")
            again = {"bullets": []}
        for new in _drafts(again, cfg):
            if new.entry_id not in redo or _out_of_selection(new, allowed):
                continue
            for at, old in enumerate(kept[new.entry_id]):
                if set(old.fact_ids) != set(new.fact_ids) or not _has_wording(
                    old, kept, report, at
                ):
                    continue
                trial = {k: list(v) for k, v in kept.items()}
                trial[new.entry_id][at] = new
                trial_report = validate(Rewrite(bullets=_number(trial)), safe, cfg)
                new_id = f"{new.entry_id}-b{at + 1}"
                # Keep the new bullet only if it is clean: no reject, no empty text, and no flag
                # at all except NO_METRIC (which depends on the cited facts, not the wording).
                # A swap must never trade a clumsy bullet for one with an invented number or tool.
                flagged = [
                    f.code
                    for f in trial_report.flags
                    if f.bullet_id == new_id and f.code != "NO_METRIC"
                ]
                rejected_now = {r.bullet_id for r in trial_report.rejects}
                if new.text.strip() and not flagged and new_id not in rejected_now:
                    kept = trial
                    report = trial_report
                break

    final = Rewrite(bullets=_number(kept), suggestions=suggestions)
    for note in notes:
        log.warning("rewrite: %s", note)
    return RewriteResult(rewrite=final, report=report, notes=notes)


def _wording_problems(report: ValidationReport) -> dict[str, str]:
    """Bullet id -> the G6 wording problems the validator found for it."""
    return {
        f.bullet_id: f.message
        for f in report.flags
        if f.code == "BAD_FORMAT"
        and f.bullet_id
        and any(i.startswith(WORDING_PREFIX) for i in f.items)
    }


def _has_wording(
    draft: _Draft, kept: dict[str, list[_Draft]], report: ValidationReport, at: int
) -> bool:
    return f"{draft.entry_id}-b{at + 1}" in _wording_problems(report)


def _is_rejected(d: _Draft, id_to_draft: dict[str, _Draft], gone: set[str]) -> bool:
    return any(id_to_draft[bid] is d for bid in gone)
