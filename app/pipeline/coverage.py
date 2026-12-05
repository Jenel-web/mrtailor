"""Which profile facts cover which JD requirements, and the coverage-based pick order (code only).

A fact covers a requirement in one of two ways:
  * "model": the rank stage named the fact for that requirement (`Coverage.items[].fact_ids`);
  * "text": every token of the requirement appears in the fact's own text or tech list.
The pick order is greedy: each step takes the fact that adds the most not-yet-covered requirement
weight, minus a penalty for tech already shown, plus a small bonus for a real number in the fact.
Nothing here writes resume text; the report only says what the page does and does not cover.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Literal

from app.config import Config
from app.models import (
    Coverage,
    CoverageReport,
    CoverageReportItem,
    Fact,
    Profile,
    RequirementCoverage,
)

__all__ = ["CoverMap", "build_report", "fact_covers", "has_real_metric", "pick_order"]

# fact id -> {requirement index -> how it covers}
# "model": evidence score 3 (or a legacy covered verdict); "partial": evidence score 2;
# "text": every requirement token appears in the fact's own text.
CoverMap = dict[str, dict[int, Literal["model", "partial", "text"]]]

_BRACKET = re.compile(r"\[[^\[\]]*\]")


def _tokens(text: str) -> set[str]:
    """Lowercase alphanumeric tokens (C++, C#, Node.js keep their symbols); plural s folded."""
    words = re.findall(r"[a-z0-9][a-z0-9+#.]*", text.lower())
    return {w.rstrip(".").removesuffix("s") if len(w) > 3 else w.rstrip(".") for w in words}


def has_real_metric(fact: Fact) -> bool:
    """A digit in the result, outside brackets: a bracketed number such as [15] is unconfirmed."""
    return bool(re.search(r"\d", _BRACKET.sub(" ", fact.result)))


def _weight(item: RequirementCoverage, cfg: Config) -> float:
    """Kind weight scaled by the requirement's own 1-3 weight (2 is neutral)."""
    base = cfg.coverage.required_weight if item.kind == "required" else cfg.coverage.preferred_weight
    return base * item.weight / 2


def fact_covers(profile: Profile, coverage: Coverage, cfg: Config) -> CoverMap:
    """For every profile fact, the requirements (by index in `coverage.items`) it covers."""
    del cfg  # kept so a later rule can read config without changing callers
    wanted = [_tokens(i.requirement) for i in coverage.items]
    out: CoverMap = {}
    entries = [*profile.education, *profile.experience, *profile.projects]
    for entry in entries:
        for fact in entry.facts:
            have = _tokens(" ".join([fact.did, fact.result, *fact.tech]))
            hits: dict[int, Literal["model", "partial", "text"]] = {}
            for index, item in enumerate(coverage.items):
                if item.covered and fact.id in item.fact_ids:
                    scored = next((e.score for e in item.evidence if e.fact_id == fact.id), 3)
                    hits[index] = "model" if scored >= 3 else "partial"
                elif wanted[index] and wanted[index] <= have:
                    hits[index] = "text"
            out[fact.id] = hits
    return out


def pick_order(
    candidates: list[tuple[str, Fact]],
    coverage: Coverage,
    covers: CoverMap,
    cfg: Config,
    scores: dict[str, float],
    covered: set[int] | None = None,
    shown: set[str] | None = None,
    impact: dict[str, str] | None = None,
) -> list[str]:
    """Candidate fact ids (with their entry id) in greedy order, best pick first.

    `covered` and `shown` carry the state of earlier picks (requirement indexes already covered
    and tech already shown) and are updated in place.

    Relevance comes first (G4). A pick is ranked by, in order: the requirement weight it newly
    covers; the total weight of the requirements it covers at all; less a small penalty for tech
    already shown (it only separates equally relevant facts, never lets a less relevant fact
    win); its impact class (`selection.impact_order`:
    scale, outcome, reliability), which is what orders an entry with no direct match; whether it
    has a real number (a tie-break only); the model's relevance score; and last profile order.
    Every candidate is returned; a fact that adds nothing simply comes later."""
    sel = cfg.selection
    impact = impact or {}
    rank_of = {name: n for n, name in enumerate(sel.impact_order)}
    covered = covered if covered is not None else set()
    shown = shown if shown is not None else set()
    left = list(candidates)
    order: list[str] = []
    while left:
        best_at, best_key = 0, None
        for at, (_, fact) in enumerate(left):
            gain = total = 0.0
            for index, how in covers.get(fact.id, {}).items():
                share = {
                    "model": 1.0,
                    "partial": sel.partial_match_weight,
                    "text": sel.token_match_weight,
                }[how]
                weight = _weight(coverage.items[index], cfg) * share
                total += weight
                if index not in covered:
                    gain += weight
            repeats = len({t.casefold() for t in fact.tech} & shown) if total > 0 else 0
            first = -rank_of.get(impact.get(fact.id, "other"), len(rank_of))
            key = (
                round(gain, 6),
                round(total, 6),
                -repeats * sel.repeat_skill_penalty,
                first,
                has_real_metric(fact),
                scores.get(fact.id, 0.0),
            )
            if best_key is None or key > best_key:  # strict: earlier profile order wins ties
                best_at, best_key = at, key
        _, fact = left.pop(best_at)
        covered.update(covers.get(fact.id, {}))
        shown.update(t.casefold() for t in fact.tech)
        order.append(fact.id)
    return order


def build_report(
    coverage: Coverage,
    covers: CoverMap,
    page_bullets: Iterable[tuple[str, list[str]]],
) -> CoverageReport:
    """Requirement -> the bullets on the final page that cover it, and what is left uncovered.

    `page_bullets` is (bullet id, cited fact ids). A requirement the page does not cover stays
    listed as uncovered; it is never filled with anything."""
    bullets = list(page_bullets)
    items: list[CoverageReportItem] = []
    for index, item in enumerate(coverage.items):
        ids = [b for b, facts in bullets if any(index in covers.get(f, {}) for f in facts)]
        items.append(
            CoverageReportItem(
                requirement=item.requirement,
                kind=item.kind,
                bullet_ids=ids,
                in_profile=item.covered or any(index in c for c in covers.values()),
                evidence=[e for e in item.evidence if e.score > 0],
            )
        )
    uncovered = [i.requirement for i in items if i.kind == "required" and not i.bullet_ids] + [
        i.requirement for i in items if i.kind == "preferred" and not i.bullet_ids
    ]
    return CoverageReport(items=items, uncovered=uncovered)
