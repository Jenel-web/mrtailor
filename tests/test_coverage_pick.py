"""F5: coverage-based pick order and the coverage report (no model calls)."""

import json
from pathlib import Path

from app.config import load_config
from app.models import (
    Coverage,
    Fact,
    Ranking,
    RequirementCoverage,
    ScoreItem,
    SectionPlacement,
)
from app.pipeline.coverage import build_report, fact_covers, has_real_metric, pick_order
from app.pipeline.rank import select
from app.profile import load_profile
from tests.test_orchestrator import go

CFG = load_config()
ROOT = Path(__file__).resolve().parent.parent
PROFILE = load_profile(ROOT / "fixtures" / "profile.qima.json", CFG)

# What the rank stage would say for a QIMA-like AI/ML job. Written out by hand.
REQS = [
    ("Python", "required", ["jobpilot-1", "jobpilot-2", "countdown-1"]),
    ("LLM prompting", "required", ["jobpilot-1"]),
    ("Optimization or constraint solving", "required", ["countdown-1"]),
    ("Kubernetes", "preferred", []),
]


def ranking(order=("experience", "projects")) -> Ranking:
    items = [
        RequirementCoverage(
            requirement=r, kind=k, covered=bool(ids), fact_ids=ids, reason="scripted"
        )
        for r, k, ids in REQS
    ]
    ids = [e.id for e in [*PROFILE.experience, *PROFILE.projects]]
    facts = [f.id for e in [*PROFILE.experience, *PROFILE.projects] for f in e.facts]
    return Ranking(
        entries=[ScoreItem(id=i, score=0.6, reason="x") for i in ids],
        facts=[ScoreItem(id=i, score=0.6, reason="x") for i in facts],
        section_order=[SectionPlacement(section=s, reason="x") for s in order],
        include_summary=False,
        summary_reason="x",
        coverage=Coverage(items=items),
    )


def candidates():
    return [(e.id, f) for e in [*PROFILE.experience, *PROFILE.projects] for f in e.facts]


def test_the_fictional_qima_profile_loads():
    assert [p.id for p in PROFILE.projects] == ["jobpilot", "countdown", "taskboard"]


def test_jobpilot_is_the_first_greedy_pick_and_countdown_covers_optimization():
    rk = ranking()
    covers = fact_covers(PROFILE, rk.coverage, CFG)
    order = pick_order(candidates(), rk.coverage, covers, CFG, {})
    assert order[0] == "jobpilot-1"  # covers Python and LLM prompting
    assert order[1] == "countdown-1"  # then the best uncovered: constraint solving
    sel = select(rk, PROFILE, CFG)
    entries = {e.entry_id: e for s in sel.sections for e in s.entries}
    assert "jobpilot" in entries
    assert "countdown" in entries
    first = entries["countdown"].fact_ids[0]
    assert first == "countdown-1"
    assert 2 in covers["countdown-1"]  # optimization / constraint solving


def test_the_starting_selection_stays_a_subset_of_the_reserve_selection():
    rk = ranking()
    start = select(rk, PROFILE, CFG)
    wide = select(rk, PROFILE, CFG, reserve=True)
    wide_facts = {e.entry_id: e.fact_ids for s in wide.sections for e in s.entries}
    for s in start.sections:
        for e in s.entries:
            assert set(e.fact_ids) <= set(wide_facts[e.entry_id])


def fact(ident, tech=(), result=""):
    return Fact(id=ident, did="Did a thing.", result=result, tech=list(tech))


def one_req(fact_ids):
    return Coverage(
        items=[
            RequirementCoverage(
                requirement="Python", kind="required", covered=True, fact_ids=fact_ids, reason="x"
            )
        ]
    )


def test_a_repeated_skill_is_penalised():
    cov = one_req(["a", "b", "c"])
    covers = {f: {0: "model"} for f in "abc"}
    facts = [("e", fact("a", ["Go"])), ("e", fact("b", ["Go"])), ("e", fact("c", ["Rust"]))]
    # a is picked first (profile order); then b repeats Go but c does not, and nothing is uncovered
    assert pick_order(facts, cov, covers, CFG, {}) == ["a", "c", "b"]


def test_a_real_metric_gets_a_small_bonus_but_a_bracketed_number_does_not():
    assert has_real_metric(fact("a", result="Cut time by 40%."))
    assert not has_real_metric(fact("a", result="Cut time by [15] minutes."))
    assert not has_real_metric(fact("a"))
    cov = one_req([])
    facts = [("e", fact("a")), ("e", fact("b", result="Served 25 users.")), ("e", fact("c"))]
    assert pick_order(facts, cov, {}, CFG, {}) == ["b", "a", "c"]
    assert (
        CFG.selection.metric_bonus < CFG.coverage.preferred_weight
    )  # coverage always outweighs it


def test_coverage_outweighs_the_metric_bonus():
    cov = one_req(["a"])
    covers = {"a": {0: "model"}}
    facts = [("e", fact("b", result="Served 25 users.")), ("e", fact("a"))]
    assert pick_order(facts, cov, covers, CFG, {}) == ["a", "b"]


def test_text_match_counts_less_than_a_model_verdict():
    cov = Coverage(
        items=[
            RequirementCoverage(
                requirement="Rust", kind="required", covered=False, fact_ids=[], reason="x"
            )
        ]
    )
    prof = PROFILE.model_copy(deep=True)
    prof.projects[0].facts[0] = prof.projects[0].facts[0].model_copy(update={"tech": ["Rust"]})
    covers = fact_covers(prof, cov, CFG)
    assert covers["jobpilot-1"] == {0: "text"}
    assert covers["jobpilot-2"] == {}


def test_report_lists_covering_bullets_and_leaves_gaps_uncovered():
    rk = ranking()
    covers = fact_covers(PROFILE, rk.coverage, CFG)
    report = build_report(
        rk.coverage, covers, [("b1", ["jobpilot-1"]), ("b2", ["countdown-2"]), ("b3", [])]
    )
    by_req = {i.requirement: i for i in report.items}
    assert by_req["Python"].bullet_ids == ["b1", "b2"]  # countdown-2 mentions Python in its tech
    assert by_req["LLM prompting"].bullet_ids == ["b1"]
    assert by_req["Optimization or constraint solving"].bullet_ids == []
    assert by_req[
        "Optimization or constraint solving"
    ].in_profile  # in the profile, not on the page
    assert report.uncovered == ["Optimization or constraint solving", "Kubernetes"]
    assert not by_req["Kubernetes"].in_profile


def test_a_run_writes_coverage_json_and_an_uncovered_note(tmp_path):
    run, _, _ = go(tmp_path)
    data = json.loads((Path(run.run_dir) / "coverage.json").read_text(encoding="utf-8"))
    assert {"items", "uncovered"} <= set(data)
    assert all({"requirement", "kind", "bullet_ids", "in_profile"} <= set(i) for i in data["items"])
    gaps = [w for w in run.warnings if w.startswith("UNCOVERED:")]
    assert bool(data["uncovered"]) == bool(gaps)
    for requirement in data["uncovered"]:
        assert requirement in gaps[0]
    on_page = {b.id for s in run.content.sections for e in s.entries for b in e.bullets}
    for item in data["items"]:
        assert set(item["bullet_ids"]) <= on_page


def test_select_only_uses_facts_of_their_own_entry_and_never_changes_the_coverage_verdict():
    rk = ranking()
    before = rk.model_dump()
    for reserve in (False, True):
        sel = select(rk, PROFILE, CFG, reserve=reserve)
        own = {e.id: {f.id for f in e.facts} for e in [*PROFILE.experience, *PROFILE.projects]}
        for s in sel.sections:
            for e in s.entries:
                if e.entry_id in own:
                    assert set(e.fact_ids) <= own[e.entry_id]
                    assert len(set(e.fact_ids)) == len(e.fact_ids)
    assert rk.model_dump() == before  # the text-match cover never touches ranking.coverage/flags
