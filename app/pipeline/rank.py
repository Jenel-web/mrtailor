"""Stage 2: score the profile against the JD (Gemini), then select what goes on the page (code).

The AI scores; code selects. `rank()` asks the model for relevance scores, a section order, a
summary decision and a covered/not-covered verdict for every JD requirement. Code then checks
every id the model returned, recomputes the coverage numbers itself and decides `WEAK_COVERAGE`.
`select()` is pure code and never calls the model.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from app.config import Config
from app.llm import LLMClient
from app.models import (
    IMPACT_CLASSES,
    Coverage,
    Evidence,
    Flag,
    ParsedJD,
    Profile,
    Ranking,
    RequirementCoverage,
    ScoreItem,
    SectionPlacement,
    SelectedEntry,
    SelectedSection,
    Selection,
)
from app.pipeline.coverage import fact_covers, pick_order
from app.profile import assert_no_contact, strip_contact

log = logging.getLogger(__name__)

_STAGE = "rank"
_DEFAULT_ORDER = ("education", "skills", "experience", "projects")
_SECTIONS = ("summary", *_DEFAULT_ORDER)
_NO_SCORE = "Not scored by the model."

_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": [
        "entries",
        "facts",
        "section_order",
        "include_summary",
        "summary_reason",
        "coverage",
    ],
    "additionalProperties": False,
    "properties": {
        "entries": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["id", "score", "reason"],
                "additionalProperties": False,
                "properties": {
                    "id": {"type": "string"},
                    "score": {"type": "number"},
                    "reason": {"type": "string"},
                },
            },
        },
        "facts": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["id", "score", "reason"],
                "additionalProperties": False,
                "properties": {
                    "id": {"type": "string"},
                    "score": {"type": "number"},
                    "reason": {"type": "string"},
                    "impact": {"type": "string", "enum": list(IMPACT_CLASSES)},
                },
            },
        },
        "section_order": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["section", "reason"],
                "additionalProperties": False,
                "properties": {
                    "section": {"type": "string", "enum": list(_SECTIONS)},
                    "reason": {"type": "string"},
                },
            },
        },
        "include_summary": {"type": "boolean"},
        "summary_reason": {"type": "string"},
        "coverage": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["requirement", "covered", "fact_ids", "reason"],
                "additionalProperties": False,
                "properties": {
                    "requirement": {"type": "string"},
                    "covered": {"type": "boolean"},
                    "fact_ids": {"type": "array", "items": {"type": "string"}},
                    "reason": {"type": "string"},
                    "evidence": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["fact_id", "score", "reason"],
                            "additionalProperties": False,
                            "properties": {
                                "fact_id": {"type": "string"},
                                "score": {"type": "integer"},
                                "reason": {"type": "string"},
                            },
                        },
                    },
                },
            },
        },
    },
}

_PROMPT = """You rank a candidate's profile against a job description. You do not write resume text.

Score every entry and every fact from 0 to 1 for how useful it is for THIS job. The "entries" list
has one item per entry id (like "acme-intern"). The "facts" list has one item per fact id (like
"acme-intern-1"). Every id in the profile must appear exactly once, in the right list.
- 0.8 to 1.0: directly shows a required skill or a main responsibility.
- 0.5 to 0.79: related, or shows a preferred skill.
- 0.25 to 0.49: loosely related, still worth a line if there is room.
- below 0.25: not relevant to this job.
Give a one-line reason for each score. Use only the ids listed in the profile. Do not invent ids.

section_order: place the sections the profile has (summary, education, skills, experience,
projects) in the order the reader of this job should see them. Give a one-line reason for each.
Education may move down but must stay in the list. Add summary only if include_summary is true.
include_summary: true only if a 2 to 3 line summary can be written from real facts and fits the job.

WHAT THIS KIND OF JOB VALUES MOST ({role_type}): {focus}
When the job is about one field, facts that do that kind of work outrank facts about side concerns
(access control, header checks, packet caps, UI component counts), even when those have bigger
numbers. If a whole entry has nothing in the job's field, its best facts are the ones that impress
any reader: real scale (users or volume), then a measurable outcome (time saved, errors prevented),
then security or reliability.

Judge by MEANING, not by words. A fact can show a requirement without using its words: "code-level
guardrails and PII scrubbing around local LLMs" shows LLM guardrails and applied LLM work; "benchmarked
two embedding models on held-out questions" shows evaluation and machine learning method; "scores
each exam with traceable penalty rules" shows scoring. Each requirement below lists related_concepts,
which a recruiter would also accept as evidence. Use them to recognise evidence. They are hints, not
requirements, and a fact never needs to contain them.

coverage: list EVERY requirement below, with its "requirement" text copied exactly as written. For
each, judge the profile's facts one by one and list in "evidence" every fact that scores 1 or more,
each with a one-line reason (what in the fact shows it, or why it is only loosely related):
- 3 = the fact directly shows it.
- 2 = the fact clearly shows it by meaning, though in other words.
- 1 = loosely related; not enough on its own.
- facts with 0 are left out.
Then set covered=true only if some fact scores 2 or 3, and list exactly those ids in fact_ids.
Otherwise covered=false and fact_ids is empty. Do not stretch: a related skill does not cover a
different tool, and an idea in related_concepts that the fact does not show is not evidence.

For every fact also give "impact": scale (it shows users, volume or size: students, matches,
events, requests), outcome (it shows time saved, errors prevented, accuracy gained), reliability
(security, privacy, tests, load tests, robustness) or other.

Return JSON only.

JOB:
{jd}

REQUIREMENTS TO CHECK (JSON; "requirement" is the text to copy):
{requirements}

PROFILE:
{profile}
"""


def _norm(text: str) -> str:
    return " ".join(text.casefold().split())


def _requirement_rows(jd: ParsedJD) -> list[tuple[str, str, int, list[str]]]:
    """(requirement, kind, weight, related concepts) without duplicates. A JD parsed by meaning
    (G2) supplies `requirements`; an older one falls back to its required and preferred skill lists
    (required wins when a skill is in both)."""
    seen: set[str] = set()
    out: list[tuple[str, str, int, list[str]]] = []
    if jd.requirements:
        for r in jd.requirements:
            key = _norm(r.text)
            if key and key not in seen:
                seen.add(key)
                out.append((r.text.strip(), r.kind, r.weight, list(r.related_concepts)))
        return out
    for kind, items in (("required", jd.required_skills), ("preferred", jd.preferred_skills)):
        for item in items:
            key = _norm(item)
            if key and key not in seen:
                seen.add(key)
                out.append((item.strip(), kind, 2, []))
    return out


def _requirements(jd: ParsedJD) -> list[tuple[str, str]]:
    """(requirement, kind) without duplicates."""
    return [(text, kind) for text, kind, _, _ in _requirement_rows(jd)]


def _entries(profile: Profile) -> list[tuple[str, Any]]:
    """(section, entry) for every entry, in profile order."""
    return (
        [("education", e) for e in profile.education]
        + [("experience", e) for e in profile.experience]
        + [("projects", e) for e in profile.projects]
    )


def _profile_json(profile: Profile) -> str:
    """The profile as the model sees it. Built from contact-stripped data only."""
    rows = []
    for section, e in _entries(profile):
        if section == "education":
            head = {"title": e.institution, "degree": e.degree, "coursework": e.coursework}
        elif section == "experience":
            head = {"title": e.organization, "role": e.role, "tech": e.tech, "tags": e.tags}
        else:
            head = {"title": e.name, "tech": e.tech, "tags": e.tags}
        facts = [
            {"id": f.id, "did": f.did.strip(), "result": f.result.strip(), "tech": f.tech}
            for f in e.facts
        ]
        rows.append({"id": e.id, "section": section, **head, "facts": facts})
    skills = [{"category": g.category, "items": g.items} for g in profile.skills]
    return json.dumps({"entries": rows, "skills": skills}, indent=1, ensure_ascii=False)


def _jd_json(jd: ParsedJD) -> str:
    """The JD for the prompt. The requirements (with their related concepts) are listed once,
    separately, so they are left out here."""
    return json.dumps(
        jd.model_dump(exclude_none=True, exclude={"requirements"}), indent=1, ensure_ascii=False
    )


def _clamp(value: Any) -> float:
    try:
        return min(1.0, max(0.0, float(value)))
    except (TypeError, ValueError):
        return 0.0


def _collect(rows: list[dict[str, Any]], known: set[str], notes: list[str]) -> dict[str, dict]:
    """Rows by id, from the entries and facts lists together. The model sometimes puts a fact
    score in the entries list (or the other way round); an id is matched by what it is, not by
    which list it came in. Unknown ids are dropped, repeated ids keep the first row."""
    by_id: dict[str, dict[str, Any]] = {}
    for row in rows:
        ident = row.get("id")
        if ident not in known:
            notes.append(f"Dropped unknown id '{ident}' from the model's scores.")
        elif ident in by_id:
            notes.append(f"Ignored a repeated score for '{ident}'.")
        else:
            by_id[ident] = row
    return by_id


def _scores(
    by_id: dict[str, dict[str, Any]], known: list[str], notes: list[str]
) -> list[ScoreItem]:
    """One ScoreItem per known id, in profile order. Missing ids get 0 and a note."""
    out = []
    for ident in known:
        row = by_id.get(ident)
        if row is None:
            notes.append(f"The model gave no score for '{ident}'; scored 0.")
            out.append(ScoreItem(id=ident, score=0.0, reason=_NO_SCORE))
        else:
            impact = row.get("impact")
            out.append(
                ScoreItem(
                    id=ident,
                    score=_clamp(row.get("score")),
                    reason=str(row.get("reason", "")),
                    impact=impact if impact in IMPACT_CLASSES else "other",
                )
            )
    return out


def _section_order(
    rows: list[dict[str, Any]], include_summary: bool, summary_reason: str, notes: list[str]
) -> list[SectionPlacement]:
    placed: list[SectionPlacement] = []
    seen: set[str] = set()
    for row in rows:
        name = row.get("section")
        if name not in _SECTIONS or name in seen:
            notes.append(f"Ignored section '{name}' in the model's section order.")
            continue
        if name == "summary" and not include_summary:
            notes.append(
                "Removed 'summary' from the section order because include_summary is false."
            )
            continue
        seen.add(name)
        placed.append(SectionPlacement(section=name, reason=str(row.get("reason", ""))))
    if include_summary and "summary" not in seen:
        notes.append("The model wanted a summary but did not place it; placed it first.")
        placed.insert(0, SectionPlacement(section="summary", reason=summary_reason))
    for name in _DEFAULT_ORDER:
        if name not in seen:
            notes.append(f"The model did not place '{name}'; added it in the default position.")
            placed.append(SectionPlacement(section=name, reason="Placed by default."))
    return placed


def _evidence(
    raw: Any, fact_ids: set[str], requirement: str, notes: list[str]
) -> list[Evidence]:
    """The model's per-fact judgements for one requirement: unknown ids dropped, scores clamped to
    0-3, a repeated fact keeps its first judgement, best score first."""
    out: list[Evidence] = []
    seen: set[str] = set()
    for row in raw or []:
        ident = row.get("fact_id")
        if ident not in fact_ids:
            notes.append(f"Dropped unknown fact id '{ident}' from evidence for '{requirement}'.")
            continue
        if ident in seen:
            continue
        seen.add(ident)
        try:
            score = min(3, max(0, int(row.get("score", 0))))
        except (TypeError, ValueError):
            score = 0
        out.append(Evidence(fact_id=ident, score=score, reason=str(row.get("reason", ""))))
    return sorted(out, key=lambda e: -e.score)  # stable: ties keep the model's order


def _coverage(
    jd: ParsedJD,
    rows: list[dict[str, Any]],
    fact_ids: set[str],
    cfg: Config,
    notes: list[str],
) -> tuple[Coverage, list[Flag]]:
    """Check the model's verdicts, then compute the ratios in code."""
    verdicts: dict[str, dict[str, Any]] = {}
    for row in rows:
        verdicts.setdefault(_norm(str(row.get("requirement", ""))), row)

    items: list[RequirementCoverage] = []
    for requirement, kind, weight, _ in _requirement_rows(jd):
        row = verdicts.get(_norm(requirement))
        if row is None:
            notes.append(f"The model gave no verdict for requirement '{requirement}'; not covered.")
            items.append(
                RequirementCoverage(
                    requirement=requirement,
                    kind=kind,
                    covered=False,
                    reason="No verdict.",
                    weight=weight,
                )
            )
            continue
        evidence = _evidence(row.get("evidence"), fact_ids, requirement, notes)
        reason = str(row.get("reason", ""))
        if row.get("evidence") is not None:
            # G3: the 0-3 scores decide. Code derives the verdict; the model's own flag is advisory.
            ids = [e.fact_id for e in evidence if e.score >= 2]
            covered = bool(ids)
        else:  # an older reply with only covered + fact_ids
            ids = []
            for ident in row.get("fact_ids") or []:
                if ident in fact_ids and ident not in ids:
                    ids.append(ident)
                elif ident not in fact_ids:
                    notes.append(
                        f"Dropped unknown fact id '{ident}' from coverage of '{requirement}'."
                    )
            covered = bool(row.get("covered")) and bool(ids)
            if row.get("covered") and not ids:
                notes.append(f"'{requirement}' was claimed covered with no valid fact; not covered.")
                reason = "Claimed covered but no supporting fact was named."
        items.append(
            RequirementCoverage(
                requirement=requirement,
                kind=kind,
                covered=covered,
                fact_ids=ids,
                reason=reason,
                weight=weight,
                evidence=evidence,
            )
        )

    weights = {"required": cfg.coverage.required_weight, "preferred": cfg.coverage.preferred_weight}
    total = sum(weights[i.kind] for i in items)
    got = sum(weights[i.kind] for i in items if i.covered)
    ratio = round(got / total, 4) if total > 0 else None
    required = [i for i in items if i.kind == "required"]
    required_ratio = (
        round(sum(i.covered for i in required) / len(required), 4) if required else None
    )
    missing = [i.requirement for i in required if not i.covered] + [
        i.requirement for i in items if i.kind == "preferred" and not i.covered
    ]
    coverage = Coverage(items=items, ratio=ratio, required_ratio=required_ratio, missing=missing)

    flags: list[Flag] = []
    weak = (ratio is not None and ratio < cfg.coverage.weak_ratio) or (
        required_ratio is not None and required_ratio < cfg.coverage.weak_required_ratio
    )
    if weak:
        shown = "all" if ratio is None else f"{round(ratio * 100)}%"
        flags.append(
            Flag(
                code="WEAK_COVERAGE",
                severity="warning",
                message=(
                    f"Your profile covers {shown} of this job's requirements (weighted). "
                    f"Not covered: {', '.join(missing)}."
                ),
                items=missing,
            )
        )
    return coverage, flags


def rank(jd: ParsedJD, profile: Profile, llm: LLMClient, cfg: Config) -> Ranking:
    """Score every entry and fact against the JD. Contact details never reach the prompt."""
    safe = strip_contact(profile)
    prompt = (
        _PROMPT.replace("{role_type}", jd.role_type)
        .replace("{focus}", cfg.role_focus.get(jd.role_type, cfg.role_focus["other"]))
        .replace("{jd}", _jd_json(jd))
        .replace(
            "{requirements}",
            json.dumps(
                [
                    {"requirement": t, "kind": k, "weight": w, "related_concepts": rc}
                    for t, k, w, rc in _requirement_rows(jd)
                ],
                ensure_ascii=False,
                indent=1,
            ),
        )
        .replace("{profile}", _profile_json(safe))
    )
    assert_no_contact(prompt, profile, _STAGE)
    data = llm.generate_json(_STAGE, prompt, _SCHEMA)

    notes: list[str] = []
    entry_ids = [e.id for _, e in _entries(safe)]
    all_facts = [f.id for _, e in _entries(safe) for f in e.facts]
    include_summary = bool(data["include_summary"])
    summary_reason = str(data["summary_reason"])

    by_id = _collect(data["entries"] + data["facts"], set(entry_ids) | set(all_facts), notes)
    entries = _scores(by_id, entry_ids, notes)
    facts = _scores(by_id, all_facts, notes)
    order = _section_order(data["section_order"], include_summary, summary_reason, notes)
    coverage, flags = _coverage(jd, data["coverage"], set(all_facts), cfg, notes)
    for note in notes:
        log.warning("rank: %s", note)
    return Ranking(
        entries=entries,
        facts=facts,
        section_order=order,
        include_summary=include_summary,
        summary_reason=summary_reason,
        coverage=coverage,
        flags=flags,
        notes=notes,
    )


def _recency(entry: Any) -> tuple[str, str]:
    """Sort key: end date (open-ended is latest), then start date. YYYY-MM sorts as text."""
    end = getattr(entry, "end", None)
    if end is None or end.lower() == "present":
        end = "9999-99"
    return end, getattr(entry, "start", None) or "0000-00"


def select(ranking: Ranking, profile: Profile, cfg: Config, reserve: bool = False) -> Selection:
    """Pick entries and facts by score within the configured limits. Pure code, no model.

    With `reserve=True` the limits are widened for the fit loop's candidate pool:
    `selection.reserve_entries` more entries per section, and every entry may use the
    maximum number of facts. The normal selection is always a subset of the reserve one."""
    sel = cfg.selection
    entry_score = {i.id: i.score for i in ranking.entries}
    fact_score = {i.id: i.score for i in ranking.facts}
    impact = {i.id: i.impact for i in ranking.facts}

    covers = fact_covers(profile, ranking.coverage, cfg)

    def ranked_facts(entry: Any, floor: float) -> list[str]:
        # An entry none of whose facts matches the job, and whose facts the model all scored below
        # the cutoff, is judged on impact (G4) instead: every fact stays a candidate.
        if not any(covers.get(f.id) or fact_score.get(f.id, 0.0) >= floor for f in entry.facts):
            floor = 0.0
        ok = [f.id for f in entry.facts if fact_score.get(f.id, 0.0) >= floor]
        return sorted(ok, key=lambda ident: -fact_score.get(ident, 0.0))  # ties keep profile order

    def best_facts(entry: Any) -> list[str]:
        return ranked_facts(entry, sel.min_fact_score)

    # experience and projects: filter, cap per section, then rank across sections
    base: dict[str, list[tuple[float, Any, list[str]]]] = {}
    extras: dict[str, list[tuple[float, Any, list[str]]]] = {}
    for section, entries in (("experience", profile.experience), ("projects", profile.projects)):
        pool = []
        for e in entries:
            score = entry_score.get(e.id, 0.0)
            facts = best_facts(e)
            if score >= sel.min_entry_score and facts:
                pool.append((score, e, facts))
        pool.sort(key=lambda row: -row[0])
        extra = sel.reserve_entries if reserve else 0
        # Required sections: relevance orders and sizes entries, it never removes them. Too few
        # entries pass the score cutoff -> take the best of the rest; the entries that must stay
        # get enough facts for bullets_per_entry_min even if those facts score below the cutoff.
        need = sel.min_entries.get(section, 0)
        if len(pool) < need:
            chosen = {e.id for _, e, _ in pool}
            rest = sorted(
                (
                    (entry_score.get(e.id, 0.0), e)
                    for e in entries
                    if e.id not in chosen and e.facts
                ),
                key=lambda row: -row[0],
            )
            for score, e in rest[: need - len(pool)]:
                pool.append((score, e, ranked_facts(e, 0.0)))
            pool.sort(key=lambda row: -row[0])
        floor_bullets = cfg.content.bullets_per_entry_min
        for i, (score, e, facts) in enumerate(pool[:need]):
            if len(facts) < floor_bullets:
                pool[i] = (score, e, ranked_facts(e, 0.0)[:floor_bullets])
        cut = max(sel.max_entries.get(section, 0), need)
        base[section] = pool[:cut]
        extras[section] = pool[cut : max(sel.max_entries.get(section, 0) + extra, need)]

    # Coverage-based pick (F5): facts are ordered greedily by the requirement weight they add.
    # The first entry to be picked is the best match and gets the top-entry bullet allowance.
    # The reserve entries are ordered after the base ones, so the starting selection is always a
    # subset of the reserve one.
    fact_by_id = {f.id: f for _, e in _entries(profile) for f in e.facts}
    covered: set[int] = set()
    shown: set[str] = set()

    def greedy(rows: list[tuple[float, Any, str, list[str]]]) -> list[tuple[float, Any, str]]:
        candidates = [(e.id, fact_by_id[fid]) for _, e, _, facts in rows for fid in facts]
        order = pick_order(
            candidates, ranking.coverage, covers, cfg, fact_score, covered, shown, impact
        )
        at = {fid: n for n, fid in enumerate(order)}
        ordered = [
            (score, e, section, sorted(facts, key=lambda fid: at[fid]))
            for score, e, section, facts in rows
        ]
        ordered.sort(key=lambda row: min((at[f] for f in row[3]), default=len(at)))
        return ordered

    ordered_rows: list[tuple[float, Any, str, list[str]]] = []
    for group in (base, extras):
        flat = [
            (score, e, section, facts)
            for section, rows in group.items()
            for score, e, facts in rows
        ]
        ordered_rows += greedy(flat)
    kept: dict[str, list[tuple[float, Any, list[str]]]] = {"experience": [], "projects": []}
    for score, e, section, facts in ordered_rows:
        kept[section].append((score, e, facts))
    everyone = [(score, e, facts) for score, e, _, facts in ordered_rows]
    limit_by_id: dict[str, int] = {}
    for position, (_, e, _) in enumerate(everyone):
        top = reserve or position < sel.top_entries
        limit_by_id[e.id] = (
            cfg.content.bullets_per_entry_max
            if top
            else min(sel.lower_entry_bullets, cfg.content.bullets_per_entry_max)
        )

    def build(section: str, rows: list[tuple[float, Any, list[str]]]) -> list[SelectedEntry]:
        rows = sorted(rows, key=lambda row: _recency(row[1]), reverse=True)
        return [
            SelectedEntry(
                entry_id=e.id,
                section=section,
                score=score,
                fact_ids=facts[: limit_by_id[e.id]] if e.id in limit_by_id else facts,
            )
            for score, e, facts in rows
        ]

    education = [
        (entry_score.get(e.id, 0.0), e, best_facts(e)[: sel.education_max_bullets])
        for e in profile.education
    ]
    by_section = {
        "education": build("education", education),
        "experience": build("experience", kept["experience"]),
        "projects": build("projects", kept["projects"]),
    }

    placements = list(ranking.section_order)
    if profile.education and all(p.section != "education" for p in placements):
        placements.append(
            SectionPlacement(section="education", reason="Education is never removed.")
        )
    sections: list[SelectedSection] = []
    for p in placements:
        if p.section == "summary":
            if ranking.include_summary:
                sections.append(SelectedSection(kind="summary", reason=p.reason))
        elif p.section == "skills":
            if profile.skills:
                sections.append(SelectedSection(kind="skills", reason=p.reason))
        elif by_section[p.section]:
            sections.append(
                SelectedSection(kind=p.section, reason=p.reason, entries=by_section[p.section])
            )
    return Selection(
        sections=sections,
        include_summary=ranking.include_summary,
        flags=list(ranking.flags),
        notes=list(ranking.notes),
    )
