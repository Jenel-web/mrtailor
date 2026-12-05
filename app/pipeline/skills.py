"""Order the Skills section by relevance to the job description (code only, no model).

Only skills that exist in the profile are used and their names are never changed: this module
reorders categories and the items inside them, and (only when the page has no room left) drops the
least relevant items. Relevance of an item is the sum of the weights of the JD fields that name it:
required skills, preferred skills, keywords and responsibilities (weights in config.yaml).
"""

from __future__ import annotations

import re

from app.config import Config
from app.models import ParsedJD, SkillGroup

__all__ = [
    "drop_least_relevant",
    "language_position",
    "order_tech",
    "score_skills",
    "tailor_skills",
]


def _tokens(text: str) -> set[str]:
    """Lowercase alphanumeric tokens (C++, C#, Node.js keep their symbols); plural s folded."""
    words = re.findall(r"[a-z0-9][a-z0-9+#.]*", text.lower())
    return {w.rstrip(".").removesuffix("s") if len(w) > 3 else w.rstrip(".") for w in words}


def _matches(item: str, phrase: str) -> bool:
    """Every token of the item appears among the tokens of the JD phrase."""
    wanted = _tokens(item)
    return bool(wanted) and wanted <= _tokens(phrase)


def _field_weights(cfg: Config) -> dict[str, float]:
    return {
        "required_skills": cfg.coverage.required_weight,
        "preferred_skills": cfg.coverage.preferred_weight,
        "keywords": cfg.skills.keyword_weight,
        "responsibilities": cfg.skills.responsibility_weight,
    }


def score_skills(
    skills: list[SkillGroup], jd: ParsedJD, cfg: Config
) -> dict[tuple[str, str], float]:
    """Relevance of every (category, item): the weights of the JD fields that name it."""
    weights = _field_weights(cfg)
    scores: dict[tuple[str, str], float] = {}
    for group in skills:
        for item in group.items:
            scores[(group.category, item)] = sum(
                weight
                for field, weight in weights.items()
                if any(_matches(item, phrase) for phrase in getattr(jd, field))
            )
    return scores


def _jd_phrases(jd: ParsedJD) -> list[str]:
    """The JD's own phrases in the order the JD reads: requirements, then the skill lists."""
    return [
        *(r.text for r in jd.requirements),
        *jd.required_skills,
        *jd.preferred_skills,
        *jd.keywords,
        *jd.responsibilities,
    ]


_SPLIT = re.compile(r"\s*(?:,|;|/|\||\band\b|\bor\b)\s*", re.IGNORECASE)
_LEAD_IN = re.compile(r"^(?:experience\s+)?(?:in|with|using|knowledge of)\s+", re.IGNORECASE)


def _stands_alone(item: str, part: str) -> bool:
    """An ambiguous language name counts only when it is a whole list element of the JD phrase,
    spelled exactly ("Go and Python", "C or C++", "experience in Go"), never inside a sentence."""
    return _LEAD_IN.sub("", part.strip(" .()")) == item


def language_position(item: str, jd: ParsedJD, cfg: Config) -> int | None:
    """Where the JD first names this item, if it is a programming language the JD names (G5);
    None for any other item. A lower number means the JD mentions it earlier."""
    languages = {lang.casefold() for lang in cfg.skills.languages}
    if item.casefold() not in languages:
        return None
    ambiguous = {lang.casefold() for lang in cfg.skills.ambiguous_languages}
    if item.casefold() in ambiguous:
        named = [*(r.text for r in jd.requirements), *jd.required_skills, *jd.preferred_skills]
        for at, phrase in enumerate([*named, *jd.keywords]):
            if any(_stands_alone(item, part) for part in _SPLIT.split(phrase)):
                return at
        return None
    for at, phrase in enumerate(_jd_phrases(jd)):
        if _matches(item, phrase):
            return at
    return None


def _lead_key(item: str, score: float, jd: ParsedJD, cfg: Config) -> tuple[int, int, float]:
    """Sort key: a named language first (earlier JD mention first), then by relevance."""
    at = language_position(item, jd, cfg)
    return (0, at, -score) if at is not None else (1, 0, -score)


def tailor_skills(skills: list[SkillGroup], jd: ParsedJD, cfg: Config) -> list[SkillGroup]:
    """Same categories and items, ordered by relevance (most relevant first), except that a
    programming language the JD names always leads. Ties keep the profile's order, so a JD that
    names none of the skills leaves the section as written."""
    scores = score_skills(skills, jd, cfg)
    groups = []
    for group in skills:
        items = sorted(
            group.items, key=lambda i: _lead_key(i, scores[(group.category, i)], jd, cfg)
        )  # stable
        groups.append(SkillGroup(category=group.category, items=items))

    def category_key(group: SkillGroup) -> tuple[float, float]:
        values = [scores[(group.category, i)] for i in group.items]
        return (-max(values, default=0.0), -sum(values))

    return sorted(groups, key=category_key)  # stable


def drop_least_relevant(
    skills: list[SkillGroup], jd: ParsedJD, cfg: Config
) -> list[SkillGroup] | None:
    """Skills without their single least relevant item (the last of the lowest score; a category
    that empties disappears). None when only one item is left, so the section never vanishes."""
    scores = score_skills(skills, jd, cfg)
    ordered = [(g.category, i) for g in skills for i in g.items]
    if len(ordered) <= 1:
        return None
    lowest = min(scores[key] for key in ordered)
    victim = [key for key in ordered if scores[key] == lowest][-1]
    out = []
    removed = False
    for group in skills:
        items = []
        for i in group.items:
            if not removed and (group.category, i) == victim:
                removed = True  # one occurrence only, even if the profile repeats the item
                continue
            items.append(i)
        if items:
            out.append(SkillGroup(category=group.category, items=items))
    return out


def order_tech(items: list[str], jd: ParsedJD, cfg: Config) -> list[str]:
    """A project's tech items ordered by JD relevance (ties keep the profile order). Generic items
    (`skills.generic_tech`) the JD does not name are left out, unless that would leave nothing.
    Only items of the entry are returned and no name is changed."""
    weights = _field_weights(cfg)
    generic = {g.casefold() for g in cfg.skills.generic_tech}

    def score(item: str) -> float:
        return sum(
            w for field, w in weights.items() if any(_matches(item, p) for p in getattr(jd, field))
        )

    scored = [(item, score(item)) for item in items]
    kept = [(i, s) for i, s in scored if s > 0 or i.casefold() not in generic]
    if not kept:
        kept = scored
    return [i for i, _ in sorted(kept, key=lambda row: _lead_key(row[0], row[1], jd, cfg))]  # stable
