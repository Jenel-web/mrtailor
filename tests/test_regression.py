"""F8 regression suite: the quality problems found in generated resumes must not come back.

Two paths, both checked on the HTML and on the text of the real PDF:
  * every fixture JD (QIMA included) through the recorded replies. A missing recording FAILS here
    (the other tests skip), so a skip can never hide a regression;
  * a scripted run with a summary, and a scripted run on a larger fictional profile.

Fill: the small sample profile cannot fill a page, so its runs pass through the honest
UNDER_FILLED warning (stated in each assertion message). That is NOT a verified 95-100% fill; the
larger fictional profile (fixtures/profile.large.json) is the offline check that the fit loop does
reach the range when the profile has enough content.
"""

import re
from pathlib import Path

import pytest

import tests.test_orchestrator as orch
from app.llm import RecordedLLM
from app.pipeline.orchestrator import StageError, run_pipeline
from app.pipeline.summary import check_summary
from app.profile import load_profile
from app.runs import RunStore
from tests.test_orchestrator import CFG, FIXTURE_JDS, PROFILE, cfg_in, go
from tests.test_rank import reply
from tests.test_required_sections import assert_required
from tests.test_summary_pipeline import WITH_SUMMARY, summary_section

import fitz  # PyMuPDF is in requirements.txt; a missing install must fail, not skip

ROOT = Path(__file__).resolve().parent.parent
LARGE = load_profile(ROOT / "fixtures" / "profile.large.json", CFG)
BANNED_PHRASES = ("as measured by", "by doing")
# Any bracketed text in a resume. The sample profiles hold no unconfirmed [15]-style numbers, so
# there must be none; a profile that does would show them flagged UNCONFIRMED_NUMBER instead.
PLACEHOLDER = re.compile(r"\[[^\]]*\]|\bTODO\b|\bXXX\b|\bTBD\b|lorem ipsum|Placeholder")


def pdf_text(run) -> str:
    doc = fitz.open(str(Path(run.pdf_path)))
    assert doc.page_count == run.pages
    return "\n".join(page.get_text() for page in doc)


def page_texts(run) -> list[str]:
    html = Path(run.html_path).read_text("utf-8")
    bullets = [b.text for s in run.content.sections for e in s.entries for b in e.bullets]
    return [html, pdf_text(run), *bullets]


def skills_order(run):
    section = next(s for s in run.content.sections if s.kind == "skills")
    return [(g.category, tuple(g.items)) for g in section.skills]


def assert_clean(run):
    """The shared checks: one page, Experience, no banned wording, no placeholders."""
    assert run.pages == 1
    assert_required(run.content)  # Education, Experience and at least 2 Projects
    assert any(s.kind == "experience" and s.entries for s in run.content.sections)
    assert any(e.bullets for s in run.content.sections if s.kind == "experience" for e in s.entries)
    for text in page_texts(run):
        low = text.lower()
        assert not any(p in low for p in BANNED_PHRASES), text[:200]
        assert CFG.content.placeholder.lower() not in low
        assert not PLACEHOLDER.search(text), PLACEHOLDER.search(text).group(0)


def assert_fill(run, cfg=CFG):
    """Fill is inside the range, or below it with the UNDER_FILLED warning (never silently)."""
    assert cfg.fit.fill_min <= run.fill <= cfg.fit.fill_max or (
        run.fill < cfg.fit.fill_min and any(w.startswith("UNDER_FILLED") for w in run.warnings)
    ), f"fill {run.fill:.1%} outside {cfg.fit.fill_min:.0%}-{cfg.fit.fill_max:.0%} with no warning"
    assert run.fill <= cfg.fit.fill_max
    assert not any(w.startswith("OVER_FULL") for w in run.warnings)


def assert_summary_supported(run, profile=PROFILE):
    summary = run.rewrite.rewrite.summary
    if summary is None:
        return
    assert summary_section(run) is not None
    assert not [
        f for f in run.rewrite.report.flags if f.bullet_id == "summary" and f.severity == "danger"
    ]
    assert not check_summary(summary, run.content, profile, CFG).rejects


# ---- every fixture JD, recorded replies (no skipping) --------------------------------


@pytest.fixture(scope="module")
def recorded_runs(tmp_path_factory):
    cfg = cfg_in(tmp_path_factory.mktemp("regression"))
    runs = {}
    for jd in FIXTURE_JDS:
        try:
            runs[jd.stem] = run_pipeline(
                jd.read_text("utf-8"),
                PROFILE,
                RecordedLLM(cfg.paths.recorded_dir),
                cfg,
                store=RunStore(cfg.paths.runs_dir),
            )
        except StageError as exc:
            if "no recorded reply" in str(exc):
                pytest.fail(f"no recordings for {jd.name}: run python -m tests.make_recordings")
            raise
    return runs


def test_the_qima_fixture_is_one_of_the_fixture_jds():
    assert "aiml_qima" in {p.stem for p in FIXTURE_JDS} and len(FIXTURE_JDS) >= 5


@pytest.mark.parametrize("jd", FIXTURE_JDS, ids=[p.stem for p in FIXTURE_JDS])
def test_every_fixture_jd_is_clean_one_page_and_supported(jd, recorded_runs):
    run = recorded_runs[jd.stem]
    assert_clean(run)
    assert_fill(run)  # on the sample profile this passes through UNDER_FILLED, see the docstring
    assert_summary_supported(run)
    assert "UNCONFIRMED_NUMBER" not in {f.code for f in run.rewrite.report.flags}


def test_the_skills_section_is_reordered_between_jds(recorded_runs):
    orders = {name: skills_order(run) for name, run in recorded_runs.items()}
    assert len({repr(o) for o in orders.values()}) >= 2, orders
    for name, order in orders.items():  # same skills, only the order differs (nothing dropped)
        flat = sorted((c, i) for c, items in order for i in items)
        assert flat == sorted((g.category, i) for g in PROFILE.skills for i in g.items), name


# ---- scripted runs ----------------------------------------------------------------


def test_a_written_summary_is_supported_by_the_final_page(tmp_path, monkeypatch):
    monkeypatch.setattr(orch, "rank_reply", lambda: WITH_SUMMARY)
    run, _, backend = go(tmp_path)
    assert backend.stages.count("summary") >= 1
    assert run.rewrite.rewrite.summary is not None  # not vacuous: a summary really was written
    assert_clean(run)
    assert_summary_supported(run)
    assert_fill(run)


def large_rank_reply():
    people = [*LARGE.experience, *LARGE.projects]
    return reply(
        entries=[
            {"id": e.id, "score": round(0.9 - 0.05 * i, 2), "reason": "r"}
            for i, e in enumerate(people)
        ]
        + [{"id": LARGE.education[0].id, "score": 0.5, "reason": "r"}],
        facts=[
            {"id": f.id, "score": round(0.9 - 0.02 * j, 2), "reason": "r"}
            for e in people
            for j, f in enumerate(e.facts)
        ]
        + [{"id": f.id, "score": 0.4, "reason": "r"} for f in LARGE.education[0].facts],
        coverage=[
            {"requirement": "Python", "covered": True, "fact_ids": ["northwind-1"], "reason": "r"},
            {
                "requirement": "FastAPI or Flask",
                "covered": True,
                "fact_ids": ["northwind-1"],
                "reason": "r",
            },
            {
                "requirement": "SQL (PostgreSQL)",
                "covered": True,
                "fact_ids": ["northwind-3"],
                "reason": "r",
            },
            {"requirement": "Docker", "covered": True, "fact_ids": ["trailmap-1"], "reason": "r"},
            {"requirement": "Kubernetes", "covered": False, "fact_ids": [], "reason": "none"},
        ],
    )


def test_a_profile_with_enough_content_really_fills_the_page(tmp_path, monkeypatch):
    """The offline check of the 95-100% rule: fixtures/profile.large.json is fictional and big
    enough, and the run must land inside the range (not just warn)."""
    monkeypatch.setattr(orch, "rank_reply", large_rank_reply)
    run, _, _ = go(tmp_path, profile=LARGE)
    assert_clean(run)
    assert CFG.fit.fill_min <= run.fill <= CFG.fit.fill_max, f"fill {run.fill:.1%}"
    assert not any(w.startswith(("UNDER_FILLED", "OVER_FULL")) for w in run.warnings)


# ---- the checks themselves must be able to fail ---------------------------------------


def test_the_regression_checks_catch_the_old_problems(tmp_path):
    run, _, _ = go(tmp_path)
    assert_clean(run)

    def with_bullet_text(text):
        sections = []
        for s in run.content.sections:
            entries = [
                e.model_copy(
                    update={"bullets": [b.model_copy(update={"text": text}) for b in e.bullets]}
                )
                for e in s.entries
            ]
            sections.append(s.model_copy(update={"entries": entries}))
        return run.model_copy(
            update={"content": run.content.model_copy(update={"sections": sections})}
        )

    for bad in (
        "Built an API as measured by test coverage.",
        "Raised coverage by [ADD METRIC] by doing tests.",
        "Raised coverage by [TBD].",
    ):
        with pytest.raises(AssertionError):
            assert_clean(with_bullet_text(bad))
    no_experience = run.model_copy(
        update={
            "content": run.content.model_copy(
                update={"sections": [s for s in run.content.sections if s.kind != "experience"]}
            )
        }
    )
    with pytest.raises(AssertionError):
        assert_clean(no_experience)
    with pytest.raises(AssertionError):  # under-filled without the warning
        assert_fill(run.model_copy(update={"fill": 0.5, "warnings": []}))
    assert_fill(run.model_copy(update={"fill": 0.5, "warnings": ["UNDER_FILLED: x"]}))
