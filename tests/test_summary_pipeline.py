"""F2 at pipeline level: the summary is the last model call and replaces a stand-in on the page."""

import json
from pathlib import Path

import pytest

import tests.test_orchestrator as orch
from app.llm import RecordedLLM
from app.pipeline.orchestrator import StageError, run_pipeline
from app.runs import RunStore
from tests.test_orchestrator import FIXTURE_JDS, PROFILE, ScriptedBackend, cfg_in, go
from tests.test_rank import reply

WITH_SUMMARY = reply(
    include_summary=True,
    section_order=[
        {"section": "summary", "reason": "first"},
        {"section": "skills", "reason": "tools"},
        {"section": "experience", "reason": "match"},
        {"section": "projects", "reason": "support"},
        {"section": "education", "reason": "degree"},
    ],
)


@pytest.fixture
def summary_on(monkeypatch):
    monkeypatch.setattr(orch, "rank_reply", lambda: WITH_SUMMARY)


def summary_section(run):
    return next((s for s in run.content.sections if s.kind == "summary"), None)


def test_the_summary_is_the_last_model_call_and_replaces_the_stand_in(tmp_path, summary_on):
    run, steps, backend = go(tmp_path)
    assert backend.stages[-1] == "summary" and backend.stages.count("summary") == 1
    assert backend.stages.index("summary") > backend.stages.index("rewrite")
    sec = summary_section(run)
    assert sec is not None and sec.text == run.rewrite.rewrite.summary.text
    assert "Placeholder" not in run.content.model_dump_json()
    assert "Placeholder" not in Path(run.html_path).read_text("utf-8")
    assert run.pages == 1
    assert steps[-1] == "Writing summary"


def test_the_summary_lives_in_the_rewrite_and_validation_logs(tmp_path, summary_on):
    run, _, _ = go(tmp_path)
    saved = json.loads(Path(run.run_dir, "rewrite.json").read_text("utf-8"))
    assert saved["summary"]["text"] == run.rewrite.rewrite.summary.text


class BadSummary(ScriptedBackend):
    @staticmethod
    def _summary(prompt):
        return {
            "text": "Engineer with mobile and vector databases experience.",
            "fact_ids": ["acme-intern-1"],
        }


def test_a_summary_rejected_twice_is_dropped_with_no_heading_and_still_one_page(
    tmp_path, summary_on
):
    run, _, backend = go(tmp_path, backend=BadSummary())
    assert backend.stages.count("summary") == 2  # asked once, regenerated once, never a third
    assert run.rewrite.rewrite.summary is None
    assert summary_section(run) is None
    assert ">SUMMARY<" not in Path(run.html_path).read_text("utf-8")
    assert run.pages == 1
    assert any("still rejected" in n for n in run.rewrite.notes)
    assert not any(f.bullet_id == "summary" for f in run.rewrite.report.flags)


def test_no_summary_call_when_the_ranking_does_not_ask_for_one(tmp_path):
    run, _, backend = go(tmp_path)
    assert "summary" not in backend.stages and summary_section(run) is None


@pytest.mark.parametrize("jd", FIXTURE_JDS, ids=[p.stem for p in FIXTURE_JDS])
def test_fixture_runs_never_show_the_stand_in_and_summaries_are_supported(jd, tmp_path):
    cfg = cfg_in(tmp_path)
    try:
        run = run_pipeline(
            jd.read_text("utf-8"),
            PROFILE,
            RecordedLLM(cfg.paths.recorded_dir),
            cfg,
            store=RunStore(cfg.paths.runs_dir),
        )
    except StageError as exc:
        if "no recorded reply" in str(exc):
            pytest.skip(f"no recordings for {jd.name}: python -m tests.make_recordings")
        raise
    assert "Placeholder" not in Path(run.html_path).read_text("utf-8")
    assert run.pages == 1
    if run.rewrite.rewrite.summary:
        assert summary_section(run) is not None
        assert not [
            f
            for f in run.rewrite.report.flags
            if f.bullet_id == "summary" and f.severity == "danger"
        ]


def test_the_summary_is_re_checked_against_the_final_page_and_kept_when_it_holds(
    tmp_path, summary_on, monkeypatch
):
    import app.pipeline.orchestrator as pipeline

    seen = []
    real = pipeline.check_summary

    def spy(summary, content, *args, **kwargs):
        seen.append(content)  # the page the summary is checked against
        return real(summary, content, *args, **kwargs)

    monkeypatch.setattr(pipeline, "check_summary", spy)
    run, _, _ = go(tmp_path)
    assert len(seen) == 1 and seen[0] == run.content.model_copy(
        update={"sections": seen[0].sections}
    )
    assert run.rewrite.rewrite.summary is not None and summary_section(run) is not None


def test_a_summary_that_no_longer_holds_after_the_page_changed_is_dropped(
    tmp_path, summary_on, monkeypatch
):
    import app.pipeline.orchestrator as pipeline
    from app.models import Reject, ValidationReport

    def fails(*args, **kwargs):
        return ValidationReport(
            rejects=[Reject(bullet_id="summary", reason="not_on_page", message="gone")]
        )

    monkeypatch.setattr(pipeline, "check_summary", fails)
    run, _, _ = go(tmp_path)
    assert run.rewrite.rewrite.summary is None
    assert summary_section(run) is None
    assert ">SUMMARY<" not in Path(run.html_path).read_text("utf-8")
    assert run.pages == 1
    assert any("page changed" in n for n in run.rewrite.notes)
