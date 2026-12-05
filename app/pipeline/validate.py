"""Stage 4: check rewritten bullets against the profile. Code only, no AI, no network.

Fails closed: a bullet that cites nothing, or cites facts that do not exist or belong to
another entry, is rejected outright. Everything else is flagged and shown to the user.

How things are detected (all heuristics, word lists live in config.yaml):
- Numbers: digits (with commas, decimals, %, k/M/B and x suffixes) and spelled-out numbers
  from two upward, compared by value. Digits inside names such as S3 or Python3 are ignored.
  Only the cited facts' `did` and `result` count as a source (never README text).
  Units are not compared (15 minutes in a fact also allows "15%"), a limit we accept.
- Tools: (a) capitalised or technical-looking words in the middle of the text that are not in
  the allowed vocabulary, (b) words right after "using"/"via" (config) that are not allowed,
  (c) any tool named elsewhere in the profile that is not allowed here. Allowed = cited facts'
  tech and text, the entry's tech and own words, profile skills. An unknown lowercase tool in
  any other position cannot be detected without a word list; that is a known limit.
"""

from __future__ import annotations

import re

from app.config import Config
from app.models import Bullet, Flag, Profile, Reject, Rewrite, ValidationReport, plain_text

__all__ = ["WORDING_PREFIX", "check_verbs", "validate"]

_SEVERITY = {  # GUARDRAILS.md section 9
    "NO_METRIC": "warning",
    "UNCONFIRMED_NUMBER": "danger",
    "NOT_IN_SOURCE": "danger",
    "TOO_LONG": "warning",
    "BAD_FORMAT": "warning",
    "DUPLICATE_VERB": "warning",
    "WEAK_COVERAGE": "warning",
}
_UNITS = {
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
    "hundred": 100,
    "thousand": 1_000,
    "million": 1_000_000,
    "billion": 1_000_000_000,
}
_ONES = {k: v for k, v in _UNITS.items() if v < 10}
_TENS = {k: v for k, v in _UNITS.items() if 20 <= v <= 90 and v % 10 == 0}
_COMPOUND_ONES = {"one": 1, **_ONES}  # "twenty one" counts; a lone "one" does not
_WORD_NUM = re.compile(
    r"\b(?:("
    + "|".join(_TENS)
    + r")[- ]("
    + "|".join(_COMPOUND_ONES)
    + r")|("
    + "|".join(_UNITS)
    + r"))\b",
    re.IGNORECASE,
)
# digits (thousands commas only in groups of 3), optional % or k/M/B/x suffix; letters glued
# to the number (200ms, 5yrs) are allowed after it so those numbers are still checked
_DIGIT_NUM = re.compile(
    r"(?<![A-Za-z0-9.])(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?(?:\s?(%|[kKmMbB](?![A-Za-z])|x(?![A-Za-z])))?"
)
_SCALE = {"k": 1e3, "m": 1e6, "b": 1e9}
_TOKEN = re.compile(r"[A-Za-z][A-Za-z0-9+#.]*[A-Za-z0-9+#]|[A-Za-z]")


def _strip_placeholder(text: str, placeholder: str) -> str:
    return re.sub(re.escape(placeholder), " ", text, flags=re.IGNORECASE)


def _has_placeholder(text: str, placeholder: str) -> bool:
    return re.search(re.escape(placeholder), text, re.IGNORECASE) is not None


def _numbers(text: str, placeholder: str) -> set[float]:
    text = _strip_placeholder(text, placeholder)
    found: set[float] = set()
    for m in _DIGIT_NUM.finditer(text):
        value = float(m.group(1).replace(",", "") + (m.group(2) or ""))
        found.add(value * _SCALE.get((m.group(3) or "").lower(), 1))
    for m in _WORD_NUM.finditer(text):
        if m.group(3):
            found.add(float(_UNITS[m.group(3).lower()]))
        else:
            found.add(float(_TENS[m.group(1).lower()] + _COMPOUND_ONES[m.group(2).lower()]))
    return found


_PERCENT = re.compile(
    r"(?<![A-Za-z0-9.])(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?\s?(?:%|percent\b)", re.IGNORECASE
)


def _percents(text: str) -> set[float]:
    return {
        float(m.group(1).replace(",", "") + (m.group(2) or "")) for m in _PERCENT.finditer(text)
    }


def _fmt(n: float) -> str:
    return str(int(n)) if n == int(n) else str(n)


def _words(text: str) -> set[str]:
    """Lower-case word parts of a text, split on hyphens and slashes, plural s stripped."""
    out: set[str] = set()
    for tok in _TOKEN.findall(text):
        for part in re.split(r"[-/]", tok.strip(".")):
            low = part.lower()
            if low:
                out.add(low)
                if low.endswith("s") and len(low) > 3:
                    out.add(low[:-1])
    return out


def _strict_toolish(tok: str) -> bool:
    core = tok.strip(".")
    return any(c.isupper() for c in core[1:]) or any(c.isdigit() or c in "+#" for c in core)


def _verb_like(tok: str, cfg: Config) -> bool:
    low = tok.lower()
    return low.endswith("ed") or low in cfg.validation.irregular_past_verbs


def _toolish(tok: str) -> bool:
    core = tok.strip(".")
    return (
        core[:1].isupper()
        or any(c.isupper() for c in core[1:])
        or any(c.isdigit() or c in "+#" for c in core)
    )


class _Index:
    """Lookups over the profile: entries, facts and the skills vocabulary."""

    def __init__(self, profile: Profile):
        self.entries: dict[str, object] = {}
        self.facts: dict[str, tuple[str, object]] = {}
        for section in (profile.education, profile.experience, profile.projects):
            for entry in section:
                self.entries[entry.id] = entry
                for fact in entry.facts:
                    self.facts[fact.id] = (entry.id, fact)
        self.skills = {item.lower() for g in profile.skills for item in g.items}
        self.all_tech = {
            t
            for e in self.entries.values()
            for t in [*getattr(e, "tech", []), *(x for f in e.facts for x in f.tech)]
        }

    def entry_words(self, entry_id: str) -> set[str]:
        e = self.entries[entry_id]
        parts = [
            getattr(e, k, "") or ""
            for k in ("organization", "institution", "role", "degree", "name", "location")
        ]
        return _words(" ".join(parts))

    def entry_current(self, entry_id: str) -> bool:
        e = self.entries[entry_id]
        if isinstance(getattr(e, "is_current", None), bool):  # projects: status decides
            return e.is_current
        return getattr(e, "end", None) == "present"


def _flag(code: str, bullet_id: str | None, message: str, items: list[str] | None = None) -> Flag:
    return Flag(
        code=code, severity=_SEVERITY[code], bullet_id=bullet_id, message=message, items=items or []
    )


def _source_checks(
    text, bullet_id, cited, tech_extra, entry_words, idx, cfg, check_first_word=False
) -> list[Flag]:
    """NOT_IN_SOURCE for numbers and tools, against the cited facts."""
    ph = cfg.content.placeholder
    fact_text = " ".join(f"{f.did} {f.result}".strip() for f in cited)
    flags: list[Flag] = []

    unsourced = sorted(_numbers(text, ph) - _numbers(fact_text, ph))
    if unsourced:
        shown = [_fmt(n) for n in unsourced]
        flags.append(
            _flag(
                "NOT_IN_SOURCE",
                bullet_id,
                f"Number not in the cited facts: {', '.join(shown)}.",
                shown,
            )
        )

    # a percentage must appear as a percentage; "15 minutes" in a fact does not allow "15%"
    fake_pct = [n for n in sorted(_percents(text) - _percents(fact_text)) if n not in unsourced]
    if fake_pct:
        shown = [f"{_fmt(n)}%" for n in fake_pct]
        flags.append(
            _flag(
                "NOT_IN_SOURCE",
                bullet_id,
                f"Percentage not in the cited facts: {', '.join(shown)}.",
                shown,
            )
        )

    claimed = [
        w
        for w in cfg.validation.quantity_words
        if re.search(rf"\b{re.escape(w)}\b", text, re.IGNORECASE)
        and not re.search(rf"\b{re.escape(w)}\b", fact_text, re.IGNORECASE)
    ]
    if claimed:
        flags.append(
            _flag(
                "NOT_IN_SOURCE",
                bullet_id,
                f"Number not in the cited facts: quantity claimed as '{', '.join(claimed)}'.",
                claimed,
            )
        )

    allowed_terms = {t.lower() for f in cited for t in f.tech}
    allowed_terms |= {t.lower() for t in tech_extra} | idx.skills
    allowed_terms |= {t.lower() for t in cfg.validation.ignore_terms}
    allowed_words = set(entry_words)
    for term in allowed_terms:
        allowed_words |= _words(term)
    allowed_words |= _words(fact_text)

    def sourced(tok: str) -> bool:
        parts = [p.lower() for p in re.split(r"[-/]", tok.strip(".")) if p]
        low = tok.lower().strip(".")
        return low in allowed_terms or all(
            p in allowed_words or p.rstrip("s") in allowed_words or p in allowed_terms
            for p in parts
        )

    bad: list[str] = []
    tokens = _TOKEN.findall(_strip_placeholder(text, ph))
    intro = {w.lower() for w in cfg.validation.tool_intro_words}
    for i, tok in enumerate(tokens):
        if i == 0:
            # The first word is normally the verb; check it only if it is not verb-like.
            if not check_first_word or not (
                _toolish(tok) and (_strict_toolish(tok) or not _verb_like(tok, cfg))
            ):
                continue
        elif _toolish(tok):
            pass
        elif tokens[i - 1].lower() in intro or (
            i > 1 and tokens[i - 1].lower() in ("a", "an", "the") and tokens[i - 2].lower() in intro
        ):
            pass  # a plain word right after "using"/"via" is treated as a tool name
        else:
            continue
        if not sourced(tok):
            bad.append(tok.strip("."))
    padded = f" {text} "
    for term in sorted(idx.all_tech):
        if term.lower() in allowed_terms or _words(term) <= allowed_words and len(term) > 3:
            continue
        flags_case = 0 if len(term) <= 3 else re.IGNORECASE
        if re.search(rf"(?<![A-Za-z0-9]){re.escape(term)}(?![A-Za-z0-9])", padded, flags_case):
            bad.append(term)
    # Lowercase technique words (G4 audit): each needs the same word in the cited facts, entry tech or
    # skills, so a role-focus word cannot dress up a fact that does not show it.
    support = " ".join([fact_text, *allowed_terms, *entry_words]).lower()
    for pattern in cfg.validation.technique_patterns:
        rx = re.compile(rf"(?<![a-z0-9]){pattern}", re.IGNORECASE)
        used = rx.search(_strip_placeholder(text, ph))
        if used and not rx.search(support):
            bad.append(used.group(0).strip().lower())
    bad = sorted(dict.fromkeys(bad), key=str.lower)
    if bad:
        flags.append(
            _flag(
                "NOT_IN_SOURCE",
                bullet_id,
                f"Tool or technology not in the cited facts, entry tech or skills: {', '.join(bad)}.",
                bad,
            )
        )
    return flags


def _first_word(text: str) -> str:
    m = re.match(r"\s*([A-Za-z][A-Za-z'-]*)", text)
    return m.group(1).lower() if m else ""


def _format_flags(b: Bullet, current: bool, cfg: Config) -> list[Flag]:
    v, ph = cfg.validation, cfg.content.placeholder
    text = b.text.strip()
    flags: list[Flag] = []
    if len(text) > cfg.content.max_bullet_chars:
        flags.append(
            _flag(
                "TOO_LONG",
                b.id,
                f"{len(text)} characters; the limit is {cfg.content.max_bullet_chars}.",
            )
        )
    problems: list[str] = []
    first = _first_word(text)
    past_ok = first.endswith("ed") or first in v.irregular_past_verbs
    if not first or first in v.non_verb_starts or first.endswith("ing"):
        problems.append("does not start with an action verb")
    elif not past_ok and not current:
        problems.append(f"starts with '{first}', which is not a past-tense action verb")
    if not text.endswith("."):
        problems.append("does not end with a period")
    words = {w.lower() for w in _TOKEN.findall(_strip_placeholder(text, ph))}
    if words & set(v.first_person_words):
        problems.append("uses a first-person pronoun")
    low = text.lower()
    for phrase in v.banned_phrases:
        if phrase.lower() in low:
            problems.append(f"uses the phrase '{phrase}'")
    opening = " ".join(low.split())
    for banned in v.banned_verbs:  # one word (executed) or an opening phrase (responsible for)
        word = banned.lower()
        if opening == word or opening.startswith(word + " "):
            problems.append(f"starts with the banned verb '{banned}'")
            break
    if _has_placeholder(text, ph):
        problems.append(f"contains placeholder text {ph}")
    if problems:
        flags.append(_flag("BAD_FORMAT", b.id, "Bullet " + "; ".join(problems) + ".", problems))
    return flags


# G6 problem kinds. They are kept in the flag's `items` so the rewrite stage can ask for a better
# sentence for exactly these bullets.
WORDING_PREFIX = "g6:"


def _wording_flags(b: Bullet, cited: list, cfg: Config) -> list[Flag]:
    """One clear sentence with an honest verb (G6): not more than one sentence, not a run-on
    (too many commas, "and"s or "by"s), no garbled phrase, and an opening verb the cited facts
    support (`validation.verb_evidence`)."""
    v = cfg.validation
    text = b.text.strip()
    body = text.rstrip(".")
    found: dict[str, str] = {}
    if re.search(r"(?<=[a-z0-9)%])\.\s+(?=[A-Z])", body):
        found["two_sentences"] = "has more than one sentence"
    commas, ands = body.count(","), len(re.findall(r"\band\b", body, re.IGNORECASE))
    bys = len(re.findall(r"\bby\b", body, re.IGNORECASE))
    if commas > v.max_commas or ands > v.max_ands or bys > v.max_by:
        found["run_on"] = (
            f"is a run-on ({commas} commas, {ands} 'and', {bys} 'by'; the limits are "
            f"{v.max_commas}, {v.max_ands} and {v.max_by})"
        )
    low = body.lower()
    garbled = [
        p
        for p in v.garbled_phrases
        if re.search(rf"(?<![a-z]){re.escape(p.lower())}(?![a-z])", low)
    ]
    if garbled:
        found["garbled"] = "uses awkward phrasing: " + ", ".join(f"'{p}'" for p in garbled)
    verb = _first_word(text)
    needed = v.verb_evidence.get(verb)
    if needed:
        facts = " ".join(f"{f.did} {f.result}" for f in cited)
        if not any(re.search(rf"(?<![a-z0-9]){p}", facts, re.IGNORECASE) for p in needed):
            found["verb"] = (
                f"opens with '{verb}', but the cited facts do not show that action "
                f"(they never mention: {', '.join(needed[:4])}); use the verb the facts support"
            )
    if not found:
        return []
    return [
        _flag(
            "BAD_FORMAT",
            b.id,
            "Bullet " + "; ".join(found.values()) + ".",
            [WORDING_PREFIX + k for k in found],
        )
    ]


# Any [bracketed] span holding a digit or a number word, such as [15], [30%], [15 to 20], [$15] or
# [ten], is an unconfirmed placeholder number in a profile fact.
_BRACKET = re.compile(r"\[[^\[\]]*\]")


def _is_number_bracket(span: str) -> bool:
    return bool(re.search(r"\d", span) or _WORD_NUM.search(span))


def _bracket_spans(text: str) -> list[str]:
    return [m for m in _BRACKET.findall(text) if _is_number_bracket(m)]


def _bracketed(text: str) -> list[str]:
    return [re.sub(r"\s+", "", m) for m in _bracket_spans(text)]


def _strip_brackets(text: str) -> str:
    return _BRACKET.sub(lambda m: " " if _is_number_bracket(m.group(0)) else m.group(0), text)


def _metric_flags(
    text: str, cited: list, bullet_id: str, cfg: Config, metric: bool = True
) -> list[Flag]:
    """NO_METRIC when the cited facts hold no real number; UNCONFIRMED_NUMBER when the text
    uses a number a fact only holds in brackets (an unconfirmed placeholder like [15])."""
    ph = cfg.content.placeholder
    fact_text = " ".join(f"{f.did} {f.result}".strip() for f in cited)
    spans = _bracket_spans(fact_text)
    plain = _strip_brackets(fact_text)
    flags: list[Flag] = []
    if metric and not (_numbers(plain, ph) or _percents(plain)):
        flags.append(
            _flag(
                "NO_METRIC",
                bullet_id,
                "The cited facts have no real number, so this bullet has no metric. "
                "Add one from your own records if you have it.",
            )
        )
    text_plain_numbers = _numbers(_strip_brackets(text), ph)
    flat = text.replace(" ", "")
    used = []
    for span in dict.fromkeys(spans):
        norm = re.sub(r"\s+", "", span)
        if norm in flat or _numbers(span.strip("[]"), ph) & text_plain_numbers:
            used.append(norm)
    shown_in_text = _bracketed(text)
    for b in shown_in_text:
        if b not in used:
            used.append(b)
    if used:
        flags.append(
            _flag(
                "UNCONFIRMED_NUMBER",
                bullet_id,
                f"Uses an unconfirmed number from your profile: {', '.join(used)}. "
                "Confirm the real value before sending the resume.",
                used,
            )
        )
    return flags


def check_verbs(bullets: list[tuple[str, str]], cfg: Config) -> list[Flag]:
    """DUPLICATE_VERB for every bullet that opens with a verb already used
    `validation.verb_max_uses` times earlier on the page. `bullets` is (id, text) in page order."""
    limit = cfg.validation.verb_max_uses
    counts: dict[str, int] = {}
    flags: list[Flag] = []
    for bullet_id, text in bullets:
        verb = _first_word(text)
        if not verb:
            continue
        counts[verb] = counts.get(verb, 0) + 1
        if counts[verb] > limit:
            flags.append(
                _flag(
                    "DUPLICATE_VERB",
                    bullet_id,
                    f"'{verb}' already opens {limit} bullets on the page; use a different verb.",
                    [verb],
                )
            )
    return flags


def validate(rewrite: Rewrite, profile: Profile, cfg: Config) -> ValidationReport:
    """Check every bullet and the summary. Returns flags (kept and shown to the user) and
    rejects (the caller regenerates those bullets)."""
    # Check the text the way it prints: `**1**0` is the number 10, never 1 and 0 (G1 audit).
    rewrite = rewrite.model_copy(
        update={
            "bullets": [b.model_copy(update={"text": plain_text(b.text)}) for b in rewrite.bullets],
            "summary": (
                rewrite.summary.model_copy(update={"text": plain_text(rewrite.summary.text)})
                if rewrite.summary
                else None
            ),
        }
    )
    idx = _Index(profile)
    ph = cfg.content.placeholder
    flags: list[Flag] = []
    rejects: list[Reject] = []
    accepted: list[tuple[Bullet, list]] = []

    for b in rewrite.bullets:
        if b.entry_id not in idx.entries:
            rejects.append(
                Reject(
                    bullet_id=b.id,
                    reason="unknown_entry",
                    message=f"Entry '{b.entry_id}' is not in the profile.",
                )
            )
            continue
        if not b.fact_ids:
            rejects.append(
                Reject(bullet_id=b.id, reason="uncited", message="Bullet cites no fact IDs.")
            )
            continue
        bad = next((f for f in b.fact_ids if f not in idx.facts), None)
        if bad:
            rejects.append(
                Reject(
                    bullet_id=b.id, reason="unknown_fact", message=f"Fact '{bad}' does not exist."
                )
            )
            continue
        wrong = next((f for f in b.fact_ids if idx.facts[f][0] != b.entry_id), None)
        if wrong:
            rejects.append(
                Reject(
                    bullet_id=b.id,
                    reason="wrong_entry",
                    message=f"Fact '{wrong}' belongs to '{idx.facts[wrong][0]}', not '{b.entry_id}'.",
                )
            )
            continue
        accepted.append((b, [idx.facts[f][1] for f in b.fact_ids]))

    seen_verbs: dict[tuple[str, str], str] = {}
    for b, cited in accepted:
        entry = idx.entries[b.entry_id]
        flags += _format_flags(b, idx.entry_current(b.entry_id), cfg)
        flags += _wording_flags(b, cited, cfg)
        flags += _metric_flags(b.text, cited, b.id, cfg)
        flags += _source_checks(
            b.text,
            b.id,
            cited,
            getattr(entry, "tech", []),
            idx.entry_words(b.entry_id),
            idx,
            cfg,
            check_first_word=not idx.entry_current(b.entry_id),
        )
        verb = _first_word(b.text)
        if verb:
            first_id = seen_verbs.setdefault((b.entry_id, verb), b.id)
            if first_id != b.id:
                flags.append(
                    _flag(
                        "DUPLICATE_VERB",
                        b.id,
                        f"Starts with '{verb}', like bullet '{first_id}' in the same entry.",
                        [verb],
                    )
                )

    s = rewrite.summary
    if s is not None:
        bad = next((f for f in s.fact_ids if f not in idx.facts), None)
        if not s.fact_ids:
            rejects.append(
                Reject(bullet_id="summary", reason="uncited", message="Summary cites no fact IDs.")
            )
        elif bad:
            rejects.append(
                Reject(
                    bullet_id="summary",
                    reason="unknown_fact",
                    message=f"Fact '{bad}' does not exist.",
                )
            )
        else:
            cited = [idx.facts[f][1] for f in s.fact_ids]
            owners = {idx.facts[f][0] for f in s.fact_ids}
            tech = [t for o in owners for t in getattr(idx.entries[o], "tech", [])]
            words: set[str] = set()
            for o in owners:
                words |= idx.entry_words(o)
            flags += _source_checks(s.text, "summary", cited, tech, words, idx, cfg)
            flags += _metric_flags(s.text, cited, "summary", cfg, metric=False)
            if _has_placeholder(s.text, ph):
                flags.append(_flag("BAD_FORMAT", "summary", f"Contains placeholder text {ph}."))
            low = s.text.lower()
            filler = [
                w for w in cfg.validation.filler_words if re.search(rf"\b{re.escape(w)}\b", low)
            ]
            if filler:
                flags.append(
                    _flag("BAD_FORMAT", "summary", f"Filler words: {', '.join(filler)}.", filler)
                )
    return ValidationReport(flags=flags, rejects=rejects)
