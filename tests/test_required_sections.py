"""F1: Experience (and the other required sections) can never disappear.

Required minimums (specs/GUARDRAILS.md section 3): Experience 1 entry with 2 bullets when the
profile has experience, Education 1 entry, Projects 2 entries. Relevance changes order and bullet
counts only."""

import json
from pathlib import Path

import pytest

from app.config import load_config
from app.llm import LLMClient, RecordedLLM
from app.models import ResumeContent
from app.pipeline.orchestrator import StageError, run_pipeline
from app.pipeline.rank import rank, select
from app.pipeline.render import fit
from app.profile import load_profile
from app.runs import RunStore
from tests.jd_sample import parsed_jd
from tests.sample_pool import content_from_pool, make_pool
from tests.test_orchestrator import FIXTURE_JDS, cfg_in
from tests.test_rank import ENTRY_SCORES, FACT_SCORES, FakeBackend, reply

CFG = load_config()
ROOT = Path(__file__).resolve().parent.parent
PROFILE = load_profile(ROOT / "fixtures" / "profile.sample.json", CFG)
FULL = {"edu": 0, "acme": 4, "helpdesk": 4, "taskboard": 4, "datawatch": 4, "quizbot": 3}


def entries_of(content: ResumeContent, kind: str):
    return [e for s in content.sections if s.kind == kind for e in s.entries]


def assert_required(content: ResumeContent, profile=PROFILE):
    exp = entries_of(content, "experience")
    if profile.experience:
        assert len(exp) >= 1, "Experience section is missing"
        assert any(len(e.bullets) >= 2 for e in exp)
        assert [s.kind for s in content.sections].count("experience") == 1
    assert len(entries_of(content, "education")) >= 1
    assert len(entries_of(content, "projects")) >= min(2, len(profile.projects))
    for s in content.sections:  # no heading without entries
        if s.kind in ("education", "experience", "projects"):
            assert s.entries


def low_experience_pool():
    """Experience entries rank lowest of all: the old fit loop dropped them first."""
    pool = make_pool()
    low = {"acme": 0.15, "helpdesk": 0.1}
    for pe in pool.entries:
        if pe.entry.id in low:
            pe.score = low[pe.entry.id]
            for pb in pe.bullets:
                pb.score = round(low[pe.entry.id] - 0.001, 3)
    return pool


def test_fit_never_drops_experience_even_when_it_ranks_lowest():
    """Reproduces the real runs: aws-ugph-qa and gdg-pup-ops were dropped by the fit loop."""
    pool = low_experience_pool()
    result = fit(content_from_pool(pool, FULL), pool, CFG)
    assert result.rendered.pages == 1
    assert_required(result.content)
    dropped = {c.id for c in result.changes if c.action == "dropped" and c.kind == "entry"}
    assert not dropped & {"acme", "helpdesk"}


def test_overflow_trims_projects_bullets_before_experience_bullets():
    pool = low_experience_pool()
    result = fit(content_from_pool(pool, FULL), pool, CFG)
    dropped = [c for c in result.changes if c.action == "dropped" and c.kind == "bullet"]
    assert dropped, "this start is over 100%, so something must be trimmed"
    first_experience = next(
        (i for i, c in enumerate(dropped) if c.entry_id in ("acme", "helpdesk")), len(dropped)
    )
    assert all(
        c.entry_id in ("taskboard", "datawatch", "quizbot") for c in dropped[:first_experience]
    )
    assert first_experience >= 1


def test_fit_keeps_two_bullets_on_the_required_experience_entry():
    pool = low_experience_pool()
    result = fit(content_from_pool(pool, FULL), pool, CFG)
    assert max(len(e.bullets) for e in entries_of(result.content, "experience")) >= 2


def ranking_with(entry_scores, fact_scores):
    backend = FakeBackend(
        reply(
            entries=[{"id": k, "score": v, "reason": "r"} for k, v in entry_scores.items()],
            facts=[{"id": k, "score": v, "reason": "r"} for k, v in fact_scores.items()],
        )
    )
    llm = LLMClient(CFG, backend=backend, sleep=lambda s: None)
    return rank(parsed_jd(), PROFILE, llm, CFG)


def test_select_keeps_experience_when_every_experience_score_is_below_the_cutoff():
    entries = {**ENTRY_SCORES, "acme-intern": 0.05, "campus-it": 0.04}
    facts = {
        **FACT_SCORES,
        "acme-intern-1": 0.05,
        "acme-intern-2": 0.04,
        "acme-intern-3": 0.03,
        "campus-it-1": 0.02,
        "campus-it-2": 0.01,
    }
    for reserve in (False, True):
        sel = select(ranking_with(entries, facts), PROFILE, CFG, reserve=reserve)
        exp = [e for s in sel.sections if s.kind == "experience" for e in s.entries]
        assert exp, "Experience must survive a low score"
        assert any(len(e.fact_ids) >= 2 for e in exp)


def test_select_keeps_two_projects_when_scores_are_low():
    entries = {**ENTRY_SCORES, "taskboard": 0.1, "datawatch": 0.05, "quizbot": 0.01}
    facts = {
        k: (0.05 if k.split("-")[0] in ("taskboard", "datawatch", "quizbot") else v)
        for k, v in FACT_SCORES.items()
    }
    sel = select(ranking_with(entries, facts), PROFILE, CFG)
    projects = [e for s in sel.sections if s.kind == "projects" for e in s.entries]
    assert len(projects) >= 2


def test_select_never_orders_by_relevance_out_of_a_required_section():
    sel = select(ranking_with(ENTRY_SCORES, FACT_SCORES), PROFILE, CFG)
    kinds = [s.kind for s in sel.sections]
    assert {"education", "experience", "projects"} <= set(kinds)


@pytest.mark.parametrize("jd", FIXTURE_JDS, ids=[p.stem for p in FIXTURE_JDS])
def test_every_fixture_jd_gives_an_experience_section(jd, tmp_path):
    cfg = cfg_in(tmp_path)
    llm = RecordedLLM(cfg.paths.recorded_dir)
    try:
        run = run_pipeline(
            jd.read_text("utf-8"), PROFILE, llm, cfg, store=RunStore(cfg.paths.runs_dir)
        )
    except StageError as exc:
        if "no recorded reply" in str(exc):
            pytest.skip(f"no recordings yet for {jd.name}")
        raise
    assert run.pages == 1
    assert_required(run.content)
    headings = json.loads(Path(run.run_dir, "run.json").read_text("utf-8"))
    assert headings["content"]["sections"]


def test_qima_fixture_is_present():
    assert "aiml_qima" in {p.stem for p in FIXTURE_JDS}


@pytest.mark.parametrize("jd", FIXTURE_JDS, ids=[p.stem for p in FIXTURE_JDS])
def test_every_fixture_jd_keeps_experience_even_when_the_model_scores_it_low(
    jd, tmp_path, monkeypatch
):
    """Works without recordings: a scripted model that scores both experience entries near 0."""
    import tests.test_orchestrator as orch

    low_entries = {**ENTRY_SCORES, "acme-intern": 0.05, "campus-it": 0.04}
    low_facts = {
        **FACT_SCORES,
        **{k: 0.02 for k in FACT_SCORES if k.startswith(("acme-intern", "campus-it"))},
    }
    monkeypatch.setattr(
        orch,
        "rank_reply",
        lambda: reply(
            entries=[{"id": k, "score": v, "reason": "r"} for k, v in low_entries.items()],
            facts=[{"id": k, "score": v, "reason": "r"} for k, v in low_facts.items()],
        ),
    )
    cfg = cfg_in(tmp_path)
    llm = LLMClient(cfg, backend=orch.ScriptedBackend(), sleep=lambda s: None)
    run = run_pipeline(jd.read_text("utf-8"), PROFILE, llm, cfg, store=RunStore(cfg.paths.runs_dir))
    assert run.pages == 1
    assert_required(run.content)


def test_select_includes_what_exists_when_the_profile_has_fewer_than_the_minimums():
    profile = PROFILE.model_copy(update={"projects": PROFILE.projects[:1]})
    sel = select(ranking_with(ENTRY_SCORES, FACT_SCORES), profile, CFG)
    projects = [e for s in sel.sections if s.kind == "projects" for e in s.entries]
    assert len(projects) == 1
