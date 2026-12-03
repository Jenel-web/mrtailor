"""Stage 2 tests: rank() with fake model replies and one saved reply, select() with no model."""

import json
from pathlib import Path

import pytest

from app.config import load_config
from app.llm import LLMClient, RecordedLLM
from app.models import ParsedJD, Ranking, ScoreItem, SectionPlacement
from app.pipeline.rank import rank, select
from app.profile import load_profile
from tests.jd_sample import parsed_jd

CFG = load_config()
PROFILE = load_profile(Path(__file__).parent.parent / "fixtures" / "profile.sample.json", CFG)
ENTRY_IDS = [e.id for e in PROFILE.education + PROFILE.experience + PROFILE.projects]
FACT_IDS = [
    f.id for e in PROFILE.education + PROFILE.experience + PROFILE.projects for f in e.facts
]
JD = parsed_jd()

ENTRY_SCORES = {
    "edu-state-u": 0.5,
    "acme-intern": 0.95,
    "campus-it": 0.3,
    "taskboard": 0.7,
    "datawatch": 0.6,
    "quizbot": 0.2,
}
FACT_SCORES = {
    "edu-state-u-1": 0.4,
    "acme-intern-1": 0.95,
    "acme-intern-2": 0.9,
    "acme-intern-3": 0.7,
    "campus-it-1": 0.3,
    "campus-it-2": 0.1,
    "taskboard-1": 0.7,
    "taskboard-2": 0.6,
    "datawatch-1": 0.65,
    "datawatch-2": 0.5,
    "quizbot-1": 0.2,
    "quizbot-2": 0.15,
}
ALL_COVERED = [
    {"requirement": "Python", "covered": True, "fact_ids": ["acme-intern-1"], "reason": "r"},
    {
        "requirement": "FastAPI or Flask",
        "covered": True,
        "fact_ids": ["acme-intern-1"],
        "reason": "r",
    },
    {
        "requirement": "SQL (PostgreSQL)",
        "covered": True,
        "fact_ids": ["acme-intern-1"],
        "reason": "r",
    },
    {"requirement": "Docker", "covered": True, "fact_ids": ["datawatch-2"], "reason": "r"},
    {"requirement": "Kubernetes", "covered": False, "fact_ids": [], "reason": "none"},
]


def reply(**over):
    base = {
        "entries": [{"id": k, "score": v, "reason": f"why {k}"} for k, v in ENTRY_SCORES.items()],
        "facts": [{"id": k, "score": v, "reason": f"why {k}"} for k, v in FACT_SCORES.items()],
        "section_order": [
            {"section": "skills", "reason": "tools first"},
            {"section": "experience", "reason": "strongest match"},
            {"section": "projects", "reason": "supporting"},
            {"section": "education", "reason": "degree"},
        ],
        "include_summary": False,
        "summary_reason": "not enough facts",
        "coverage": ALL_COVERED,
    }
    base.update(over)
    return base


class FakeBackend:
    def __init__(self, *script):
        self.script = list(script)
        self.prompts = []

    def generate(self, model, prompt, schema, temperature, timeout):
        self.prompts.append(prompt)
        return json.dumps(self.script.pop(0))

    @staticmethod
    def is_transient(exc):
        return False


def run_rank(data, jd=JD):
    backend = FakeBackend(data)
    llm = LLMClient(CFG, backend=backend, sleep=lambda s: None)
    return rank(jd, PROFILE, llm, CFG), backend


def coverage_reply(*verdicts):
    """verdicts: (requirement, covered) in the JD's own order; covered ones cite a real fact."""
    return [
        {
            "requirement": r,
            "covered": c,
            "fact_ids": ["acme-intern-1"] if c else [],
            "reason": "r",
        }
        for r, c in verdicts
    ]


# ---- rank: shape -------------------------------------------------------------------


def test_rank_from_a_recorded_reply_works_alone():
    """Uses the saved reply in tests/recorded/; no key, no network."""
    ranking = rank(JD, PROFILE, RecordedLLM(CFG.paths.recorded_dir), CFG)
    assert isinstance(ranking, Ranking)
    assert [i.id for i in ranking.entries] == ENTRY_IDS
    assert [i.id for i in ranking.facts] == FACT_IDS
    assert all(0 <= i.score <= 1 and i.reason for i in ranking.entries + ranking.facts)
    assert ranking.section_order and all(p.reason for p in ranking.section_order)
    assert ranking.summary_reason
    assert {c.requirement for c in ranking.coverage.items} == {
        "Python",
        "FastAPI or Flask",
        "SQL (PostgreSQL)",
        "Docker",
        "Kubernetes",
    }


def test_every_entry_and_fact_gets_a_score_and_reason():
    ranking, _ = run_rank(reply())
    assert [i.id for i in ranking.entries] == ENTRY_IDS
    assert [i.id for i in ranking.facts] == FACT_IDS
    assert ranking.facts[1].score == 0.95 and ranking.facts[1].reason == "why acme-intern-1"
    assert [p.section for p in ranking.section_order] == [
        "skills",
        "experience",
        "projects",
        "education",
    ]
    assert ranking.include_summary is False and ranking.summary_reason


# ---- rank: privacy -----------------------------------------------------------------


def test_prompt_has_no_contact_details():
    _, backend = run_rank(reply())
    prompt = backend.prompts[0]
    for secret in (
        PROFILE.basics.phone,
        PROFILE.basics.email,
        "linkedin.example.com",
        "github.example.com",
        "http",
        "@",
    ):
        assert secret not in prompt
    assert "acme-intern-1" in prompt and "Built REST endpoints" in prompt  # real content is there


def test_prompt_never_contains_the_profile_name_or_readme_paths():
    _, backend = run_rank(reply())
    assert PROFILE.basics.name not in backend.prompts[0]
    assert "readme" not in backend.prompts[0].lower()


# ---- rank: bad model output never crashes ------------------------------------------


def test_unknown_ids_are_dropped_with_a_note():
    data = reply()
    data["entries"].append({"id": "ghost-entry", "score": 1, "reason": "x"})
    data["facts"].append({"id": "ghost-1", "score": 1, "reason": "x"})
    ranking, _ = run_rank(data)
    assert "ghost-entry" not in [i.id for i in ranking.entries]
    assert "ghost-1" not in [i.id for i in ranking.facts]
    assert any("ghost-entry" in n for n in ranking.notes)
    assert any("ghost-1" in n for n in ranking.notes)


def test_missing_scores_become_zero_with_a_note():
    data = reply(entries=[], facts=[])
    ranking, _ = run_rank(data)
    assert all(i.score == 0 for i in ranking.entries + ranking.facts)
    assert any("acme-intern-1" in n for n in ranking.notes)


def test_scores_are_clamped_to_0_1():
    data = reply()
    data["facts"][0]["score"] = 7
    data["facts"][1]["score"] = -3
    ranking, _ = run_rank(data)
    assert ranking.facts[0].score == 1.0 and ranking.facts[1].score == 0.0


def test_repeated_score_for_one_id_keeps_the_first():
    data = reply()
    data["facts"].append({"id": "acme-intern-1", "score": 0.0, "reason": "dup"})
    ranking, _ = run_rank(data)
    assert ranking.facts[1].score == 0.95


def test_section_order_is_repaired():
    data = reply(
        section_order=[
            {"section": "summary", "reason": "x"},  # but include_summary is false
            {"section": "projects", "reason": "x"},
            {"section": "projects", "reason": "again"},
            {"section": "experience", "reason": "x"},
        ]
    )
    ranking, _ = run_rank(data)
    names = [p.section for p in ranking.section_order]
    assert names == ["projects", "experience", "education", "skills"]  # education kept
    assert any("summary" in n for n in ranking.notes)


def test_summary_wanted_but_not_placed_goes_first():
    ranking, _ = run_rank(reply(include_summary=True, summary_reason="strong backend story"))
    assert ranking.section_order[0].section == "summary"
    assert ranking.section_order[0].reason == "strong backend story"


# ---- coverage ----------------------------------------------------------------------


def test_coverage_ratio_is_weighted_in_code():
    ranking, _ = run_rank(reply())
    cov = ranking.coverage
    # required 3 x weight 2 all covered, preferred: Docker covered (1), Kubernetes not (1)
    assert cov.ratio == pytest.approx(7 / 8, abs=1e-4)
    assert cov.required_ratio == 1.0
    assert cov.missing == ["Kubernetes"]
    assert ranking.flags == []


def test_weak_coverage_when_most_requirements_are_missing():
    data = reply(
        coverage=coverage_reply(
            ("Python", True),
            ("FastAPI or Flask", False),
            ("SQL (PostgreSQL)", False),
            ("Docker", False),
            ("Kubernetes", False),
        )
    )
    ranking, _ = run_rank(data)
    # covered 2 of 8 weight = 0.25; required 1 of 3
    assert ranking.coverage.ratio == pytest.approx(0.25)
    (flag,) = ranking.flags
    assert flag.code == "WEAK_COVERAGE" and flag.severity == "warning" and flag.bullet_id is None
    assert flag.items == ["FastAPI or Flask", "SQL (PostgreSQL)", "Docker", "Kubernetes"]
    assert "FastAPI or Flask" in flag.message


def test_weak_when_required_skills_are_missing_even_if_preferred_are_covered():
    jd = ParsedJD(
        role="x",
        required_skills=["Rust", "Go", "C++"],
        preferred_skills=["Python", "Docker", "SQL", "Git"],
        keywords=[],
        responsibilities=[],
    )
    verdicts = [("Rust", False), ("Go", False), ("C++", True)] + [
        (s, True) for s in jd.preferred_skills
    ]
    ranking, _ = run_rank(reply(coverage=coverage_reply(*verdicts)), jd)
    # weighted: (2 + 4) / (6 + 4) = 0.6 passes, but required is only 1 of 3
    assert ranking.coverage.ratio == pytest.approx(0.6)
    assert ranking.coverage.required_ratio == pytest.approx(1 / 3, abs=1e-3)
    assert [f.code for f in ranking.flags] == ["WEAK_COVERAGE"]


def test_exactly_at_the_threshold_is_not_weak():
    jd = ParsedJD(
        role="x",
        required_skills=["Python", "Rust"],
        preferred_skills=[],
        keywords=[],
        responsibilities=[],
    )
    ranking, _ = run_rank(reply(coverage=coverage_reply(("Python", True), ("Rust", False))), jd)
    assert ranking.coverage.ratio == 0.5 and ranking.flags == []


def test_covered_claim_without_a_real_fact_does_not_count():
    data = reply(
        coverage=[
            {"requirement": "Python", "covered": True, "fact_ids": [], "reason": "trust me"},
            {
                "requirement": "FastAPI or Flask",
                "covered": True,
                "fact_ids": ["ghost-9"],
                "reason": "",
            },
            {
                "requirement": "SQL (PostgreSQL)",
                "covered": True,
                "fact_ids": ["acme-intern-1"],
                "reason": "",
            },
        ]
    )
    ranking, _ = run_rank(data)
    items = {c.requirement: c for c in ranking.coverage.items}
    assert not items["Python"].covered and not items["FastAPI or Flask"].covered
    assert items["SQL (PostgreSQL)"].covered
    assert any("ghost-9" in n for n in ranking.notes)
    assert ranking.flags and ranking.flags[0].code == "WEAK_COVERAGE"


def test_requirements_the_model_skipped_count_as_not_covered():
    ranking, _ = run_rank(reply(coverage=[]))
    assert ranking.coverage.ratio == 0.0
    assert ranking.coverage.missing[:3] == ["Python", "FastAPI or Flask", "SQL (PostgreSQL)"]
    assert [f.code for f in ranking.flags] == ["WEAK_COVERAGE"]


def test_a_jd_with_no_requirements_has_no_ratio_and_no_flag():
    jd = ParsedJD(
        role="x", required_skills=[], preferred_skills=[], keywords=[], responsibilities=[]
    )
    ranking, _ = run_rank(reply(coverage=[]), jd)
    assert ranking.coverage.ratio is None and ranking.flags == []


def test_a_skill_in_both_lists_counts_once_as_required():
    jd = ParsedJD(
        role="x",
        required_skills=["Python"],
        preferred_skills=["python"],
        keywords=[],
        responsibilities=[],
    )
    ranking, _ = run_rank(reply(coverage=coverage_reply(("Python", True))), jd)
    assert [(c.requirement, c.kind) for c in ranking.coverage.items] == [("Python", "required")]


# ---- select ------------------------------------------------------------------------


def make_ranking(entry_scores=None, fact_scores=None, order=None, include_summary=False):
    es = {**ENTRY_SCORES, **(entry_scores or {})}
    fs = {**FACT_SCORES, **(fact_scores or {})}
    names = order or ["education", "skills", "experience", "projects"]
    return Ranking(
        entries=[ScoreItem(id=k, score=v, reason="r") for k, v in es.items()],
        facts=[ScoreItem(id=k, score=v, reason="r") for k, v in fs.items()],
        section_order=[SectionPlacement(section=n, reason=f"{n} reason") for n in names],
        include_summary=include_summary,
        summary_reason="s",
        coverage=rank(
            JD, PROFILE, LLMClient(CFG, backend=FakeBackend(reply()), sleep=lambda s: None), CFG
        ).coverage,
    )


def by_kind(selection):
    return {s.kind: s for s in selection.sections}


def test_select_follows_the_section_order_and_reasons():
    sel = select(
        make_ranking(order=["skills", "experience", "projects", "education"]), PROFILE, CFG
    )
    assert [s.kind for s in sel.sections] == ["skills", "experience", "projects", "education"]
    assert by_kind(sel)["experience"].reason == "experience reason"


def test_select_picks_facts_by_score_within_limits():
    sel = select(make_ranking(), PROFILE, CFG)
    acme = next(e for e in by_kind(sel)["experience"].entries if e.entry_id == "acme-intern")
    assert acme.fact_ids == ["acme-intern-1", "acme-intern-2", "acme-intern-3"]  # best first
    it = next(e for e in by_kind(sel)["experience"].entries if e.entry_id == "campus-it")
    assert it.fact_ids == ["campus-it-1"]  # campus-it-2 scores 0.1, below the minimum


def test_top_entries_get_the_maximum_and_lower_entries_fewer():
    many = {f"acme-intern-{i}": 0.9 for i in (1, 2, 3)}
    sel = select(make_ranking(fact_scores=many), PROFILE, CFG)
    # shrink the limits through config copy: top = 4, lower = 3 by default, so use a tiny profile
    # check the rule on counts directly:
    top_n = CFG.selection.top_entries
    ranked = sorted(
        (e for s in sel.sections for e in s.entries if s.kind != "education"),
        key=lambda e: -e.score,
    )
    for position, entry in enumerate(ranked):
        cap = (
            CFG.content.bullets_per_entry_max
            if position < top_n
            else CFG.selection.lower_entry_bullets
        )
        assert len(entry.fact_ids) <= cap


def test_limits_come_from_config_not_code():
    cfg = CFG.model_copy(
        update={
            "selection": CFG.selection.model_copy(
                update={"top_entries": 1, "lower_entry_bullets": 1}
            )
        }
    )
    sel = select(make_ranking(), PROFILE, cfg)
    entries = {e.entry_id: e for s in sel.sections for e in s.entries}
    assert len(entries["acme-intern"].fact_ids) == 3  # best entry: up to the maximum (it has 3)
    assert len(entries["taskboard"].fact_ids) == 1  # lower entries: 1


def test_low_scoring_entries_are_dropped_but_education_stays():
    sel = select(make_ranking(entry_scores={"edu-state-u": 0.0, "quizbot": 0.1}), PROFILE, CFG)
    ids = [e.entry_id for s in sel.sections for e in s.entries]
    assert "quizbot" not in ids
    assert "edu-state-u" in ids  # education is never removed, whatever it scores


def test_education_stays_even_if_the_ranking_leaves_it_out():
    ranking = make_ranking(order=["experience", "projects"])
    sel = select(ranking, PROFILE, CFG)
    assert "education" in [s.kind for s in sel.sections]


def test_entries_are_reverse_chronological_not_by_score():
    sel = select(make_ranking(), PROFILE, CFG)
    exp = [e.entry_id for e in by_kind(sel)["experience"].entries]
    assert exp == ["campus-it", "acme-intern"]  # still working (present) comes first
    proj = [e.entry_id for e in by_kind(sel)["projects"].entries]
    assert proj == ["datawatch", "taskboard"]  # in progress, then Jan-Apr 2024


def test_required_sections_survive_zero_scores():
    """F1: relevance never removes Experience, Education or Projects (2 entries)."""
    low = {k: 0.0 for k in FACT_SCORES if not k.startswith("edu")}
    sel = select(make_ranking(fact_scores=low), PROFILE, CFG)
    kinds = by_kind(sel)
    assert {"education", "skills", "experience", "projects"} == set(kinds)
    assert len(kinds["projects"].entries) >= 2
    assert any(len(e.fact_ids) >= 2 for e in kinds["experience"].entries)


def test_sections_the_profile_does_not_have_are_omitted():
    profile = PROFILE.model_copy(update={"experience": []})
    sel = select(make_ranking(), profile, CFG)
    assert "experience" not in [s.kind for s in sel.sections]


def test_skills_omitted_when_the_profile_has_none():
    profile = PROFILE.model_copy(update={"skills": []})
    sel = select(make_ranking(), profile, CFG)
    assert "skills" not in [s.kind for s in sel.sections]


def test_summary_only_when_the_ranking_includes_it():
    off = select(make_ranking(order=["education", "experience"]), PROFILE, CFG)
    assert "summary" not in [s.kind for s in off.sections]
    on = select(
        make_ranking(order=["summary", "education", "experience"], include_summary=True),
        PROFILE,
        CFG,
    )
    assert on.sections[0].kind == "summary" and on.include_summary


def test_max_entries_per_section_comes_from_config():
    cfg = CFG.model_copy(
        update={
            "selection": CFG.selection.model_copy(
                update={
                    "max_entries": {"experience": 1, "projects": 1},
                    "min_entries": {"education": 1, "experience": 1, "projects": 1},
                }
            )
        }
    )
    sel = select(make_ranking(), PROFILE, cfg)
    assert [e.entry_id for e in by_kind(sel)["experience"].entries] == ["acme-intern"]
    assert [e.entry_id for e in by_kind(sel)["projects"].entries] == ["taskboard"]


def test_select_passes_the_weak_coverage_flag_through():
    data = reply(coverage=[])
    ranking, _ = run_rank(data)
    sel = select(ranking, PROFILE, CFG)
    assert [f.code for f in sel.flags] == ["WEAK_COVERAGE"]


def test_select_needs_no_model():
    """select() takes no llm argument: it is pure code on a saved ranking."""
    ranking = make_ranking()
    assert select(ranking, PROFILE, CFG) == select(ranking, PROFILE, CFG)


def test_scores_are_matched_by_id_even_if_the_model_uses_the_wrong_list():
    """Seen with the real API: fact scores arrived inside the 'entries' list."""
    data = reply()
    data["entries"], data["facts"] = data["entries"] + data["facts"], []
    ranking, _ = run_rank(data)
    assert ranking.facts[1].score == 0.95
    assert not [n for n in ranking.notes if "no score" in n]
