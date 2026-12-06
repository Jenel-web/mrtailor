"""Pipeline tests: the whole run with scripted model replies (real Chromium, no network)."""

import json
from pathlib import Path

import pytest

from app.cli import main as cli_main
from app.config import load_config
from app.llm import LLMClient, RecordedLLM
from app.models import RunResult
from app.pipeline.orchestrator import STEP_NAMES, PipelineCancelled, StageError, run_pipeline
from app.profile import PrivacyError, load_profile
from app.runs import RunStore
from tests.jd_sample import JD_TEXT, parsed_jd
from tests.test_rank import reply as rank_reply

CFG = load_config()
ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "fixtures" / "profile.sample.json"
PROFILE = load_profile(SAMPLE, CFG)
FIXTURE_JDS = sorted((ROOT / "fixtures" / "jds").glob("*.txt"))


class ScriptedBackend:
    """Answers each stage by recognising its prompt. The rewrite reply is built from the facts
    the prompt lists, one bullet per fact, so it fits whatever the selection was."""

    def __init__(self, fail_stage: str | None = None):
        self.fail_stage = fail_stage
        self.stages: list[str] = []

    @staticmethod
    def is_transient(exc):
        return False

    def generate(self, model, prompt, schema, temperature, timeout):
        if prompt.startswith("You read a job description"):
            stage, data = "parse_jd", parsed_jd().model_dump(exclude_none=True)
        elif prompt.startswith("You rank a candidate"):
            stage, data = "rank", rank_reply()
        elif prompt.startswith("You write the summary line"):
            stage, data = "summary", self._summary(prompt)
        else:
            stage, data = "rewrite", self._rewrite(prompt)
        self.stages.append(stage)
        if stage == self.fail_stage:
            raise ValueError("model exploded")
        return json.dumps(data)

    @staticmethod
    def _summary(prompt):
        """A summary that only repeats the first entry's own title, so the page supports it."""
        page = json.loads(prompt.split("PAGE:" + chr(10), 1)[1])
        first = next(r for r in page if r.get("cite"))
        return {"text": f"Experience at {first['title']}.", "fact_ids": first["cite"][:1]}

    @staticmethod
    def _rewrite(prompt):
        entries = json.loads(prompt.split("ENTRIES:\n", 1)[1])
        bullets = []
        for e in entries:
            for f in e["facts"]:
                did = f["did"].rstrip(".")
                result = f["result"].rstrip(".")
                text = f"{did}, {result[0].lower() + result[1:]}." if result else f"{did}."
                bullets.append(
                    {"entry_id": e["id"], "fact_ids": [f["id"]], "text": text, "bold_phrases": []}
                )
        return {"bullets": bullets, "suggestions": []}


def cfg_in(tmp_path, **selection):
    cfg = CFG.model_copy(
        update={"paths": CFG.paths.model_copy(update={"runs_dir": tmp_path / "runs"})}
    )
    if selection:
        cfg = cfg.model_copy(update={"selection": cfg.selection.model_copy(update=selection)})
    return cfg


def go(tmp_path, backend=None, profile=PROFILE, **kw):
    backend = backend or ScriptedBackend()
    cfg = kw.pop("cfg", None) or cfg_in(tmp_path)
    llm = LLMClient(cfg, backend=backend, sleep=lambda s: None)
    steps = []
    result = run_pipeline(
        JD_TEXT, profile, llm, cfg, on_step=steps.append, store=RunStore(cfg.paths.runs_dir), **kw
    )
    return result, steps, backend


# ---- a full run --------------------------------------------------------------------


def test_run_reports_each_step_in_order_and_writes_the_run_log(tmp_path):
    result, steps, backend = go(tmp_path)
    assert steps == list(STEP_NAMES)
    assert backend.stages == ["parse_jd", "rank", "rewrite"]  # exactly three model calls
    folder = Path(result.run_dir)
    for name in (
        "jd.txt",
        "parsed_jd.json",
        "ranking.json",
        "rewrite.json",
        "validation.json",
        "resume.html",
        "resume.pdf",
        "run.json",
    ):
        assert (folder / name).is_file(), name
    assert (folder / "jd.txt").read_text(encoding="utf-8") == JD_TEXT
    assert (folder / "resume.pdf").read_bytes().startswith(b"%PDF")
    assert json.loads((folder / "validation.json").read_text("utf-8"))["flags"] is not None


def test_the_resume_is_one_page_and_filled_or_warns(tmp_path):
    result, _, _ = go(tmp_path)
    assert result.pages == 1
    in_range = CFG.fit.fill_min <= result.fill <= CFG.fit.fill_max
    assert in_range or any(w.startswith(("UNDER_FILLED", "OVER_FULL")) for w in result.warnings)


def test_run_result_round_trips_through_the_run_folder(tmp_path):
    result, _, _ = go(tmp_path)
    again = RunStore(tmp_path / "runs").load(result.run_id)
    assert isinstance(again, RunResult) and again == result


def test_contact_details_come_from_the_profile_and_only_the_pdf_side(tmp_path):
    result, _, _ = go(tmp_path)
    folder = Path(result.run_dir)
    assert PROFILE.basics.email in (folder / "resume.html").read_text("utf-8")
    for name in (
        "ranking.json",
        "rewrite.json",
        "validation.json",
        "parsed_jd.json",
        "selection.json",
    ):
        text = (folder / name).read_text("utf-8")
        assert PROFILE.basics.email not in text and PROFILE.basics.phone not in text


def test_bullet_text_is_never_edited_after_the_model(tmp_path):
    result, _, _ = go(tmp_path)
    written = {b.id: b.text for b in result.rewrite.rewrite.bullets}
    shown = [b for s in result.content.sections for e in s.entries for b in e.bullets]
    assert shown and all(b.text == written[b.id] for b in shown)


def test_education_is_fixed_first_and_the_rest_follow_the_ranking_order(tmp_path):
    result, _, _ = go(tmp_path)
    kinds = [s.kind for s in result.content.sections]
    assert kinds == ["education", "skills", "experience", "projects"]  # education fixed at top
    skills = next(s for s in result.content.sections if s.kind == "skills")
    # the profile's own skills, reordered for the JD (names untouched, nothing added)
    mine = {(g.category, i) for g in skills.skills for i in g.items}
    assert mine == {(g.category, i) for g in PROFILE.skills for i in g.items}


def test_the_pool_holds_the_reserve_and_the_page_starts_without_it(tmp_path):
    cfg = cfg_in(
        tmp_path, max_entries={"experience": 1, "projects": 1}, reserve_entries=1, top_entries=1
    )
    result, _, _ = go(tmp_path, cfg=cfg)
    pool_ids = [pe.entry.id for pe in result.pool.entries]
    start_ids = [se.entry_id for s in result.selection.sections for se in s.entries]
    assert set(start_ids) < set(pool_ids)  # the pool has entries the starting page did not
    assert [pe.score for pe in result.pool.entries if pe.entry.id in pool_ids]


# ---- failures and cancel -----------------------------------------------------------


def test_a_failing_stage_raises_a_typed_error_and_keeps_the_jd(tmp_path):
    with pytest.raises(StageError) as e:
        go(tmp_path, backend=ScriptedBackend(fail_stage="rank"))
    err = e.value
    assert err.stage == "rank" and err.jd_text == JD_TEXT
    folder = Path(err.run_dir)
    assert (folder / "jd.txt").read_text("utf-8") == JD_TEXT
    assert (folder / "parsed_jd.json").is_file()  # earlier stages are kept
    assert not (folder / "resume.pdf").exists()
    assert "rank" in str(err) and str(folder) in str(err)


@pytest.mark.parametrize("stage", ["parse_jd", "rewrite"])
def test_each_model_stage_names_itself_when_it_fails(tmp_path, stage):
    with pytest.raises(StageError) as e:
        go(tmp_path, backend=ScriptedBackend(fail_stage=stage))
    assert e.value.stage == stage
    assert (Path(e.value.run_dir) / "jd.txt").is_file()


def test_a_privacy_failure_is_a_stage_error_and_nothing_is_sent(tmp_path):
    leaky = PROFILE.model_copy(
        update={
            "experience": [
                PROFILE.experience[0].model_copy(
                    update={
                        "facts": [
                            PROFILE.experience[0]
                            .facts[0]
                            .model_copy(update={"did": "Mail alex.rivera@example.com about it."})
                        ]
                        + PROFILE.experience[0].facts[1:]
                    }
                )
            ]
            + PROFILE.experience[1:]
        }
    )
    backend = ScriptedBackend()
    with pytest.raises(StageError) as e:
        go(tmp_path, backend=backend, profile=leaky)
    assert isinstance(e.value.cause, PrivacyError) and e.value.stage == "rank"
    assert backend.stages == ["parse_jd"]  # rank and rewrite were never sent


def test_cancel_stops_between_steps(tmp_path):
    calls = {"n": 0}

    def cancel():
        calls["n"] += 1
        return calls["n"] == 3  # asked before steps 1, 2, 3: stop before "Rewriting bullets"

    with pytest.raises(PipelineCancelled) as e:
        go(tmp_path, cancel=cancel)
    assert e.value.before == "Rewriting bullets"
    folder = next((tmp_path / "runs").iterdir())
    assert (folder / "ranking.json").is_file() and not (folder / "resume.pdf").exists()


def test_cancel_before_the_first_step_makes_no_model_call(tmp_path):
    backend = ScriptedBackend()
    with pytest.raises(PipelineCancelled):
        go(tmp_path, backend=backend, cancel=lambda: True)
    assert backend.stages == []
    folder = next((tmp_path / "runs").iterdir())
    assert (folder / "jd.txt").read_text("utf-8") == JD_TEXT


@pytest.mark.parametrize("text", ["", "  \n "])
def test_an_empty_jd_is_refused_before_anything_is_created(tmp_path, text):
    cfg = cfg_in(tmp_path)
    llm = LLMClient(cfg, backend=ScriptedBackend(), sleep=lambda s: None)
    with pytest.raises(ValueError, match="empty"):
        run_pipeline(text, PROFILE, llm, cfg, store=RunStore(cfg.paths.runs_dir))
    assert not (tmp_path / "runs").exists()


# ---- run store ---------------------------------------------------------------------


def test_run_folders_are_unique_even_in_the_same_second(tmp_path):
    store = RunStore(tmp_path)
    ids = [store.create() for _ in range(3)]
    assert len(set(ids)) == 3 and all((tmp_path / i).is_dir() for i in ids)


def test_save_handles_text_bytes_models_and_json(tmp_path):
    store = RunStore(tmp_path)
    store.create()
    store.save("a.txt", "héllo")
    store.save("b.bin", b"\x00\x01")
    store.save("c.json", {"x": [1, 2]})
    store.save("d.json", parsed_jd())
    d = store.current_dir
    assert (d / "a.txt").read_text("utf-8") == "héllo" and (d / "b.bin").read_bytes() == b"\x00\x01"
    assert json.loads((d / "c.json").read_text()) == {"x": [1, 2]}
    assert json.loads((d / "d.json").read_text())["role"] == "Backend Engineer"


def test_loading_an_unknown_run_is_a_clear_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="nope"):
        RunStore(tmp_path).load("nope")


# ---- the five fixture JDs from recorded replies ------------------------------------


@pytest.mark.parametrize("jd", FIXTURE_JDS, ids=[p.stem for p in FIXTURE_JDS])
def test_fixture_jd_gives_one_page_and_fill_in_range_from_recorded_replies(jd, tmp_path):
    cfg = cfg_in(tmp_path)
    llm = RecordedLLM(cfg.paths.recorded_dir)
    try:
        result = run_pipeline(
            jd.read_text("utf-8"), PROFILE, llm, cfg, store=RunStore(cfg.paths.runs_dir)
        )
    except StageError as exc:
        if "no recorded reply" in str(exc):
            pytest.skip(
                f"no recordings yet for {jd.name}: python -m app.cli run fixtures/jds/{jd.name} "
                "--profile fixtures/profile.sample.json --record"
            )
        raise
    assert result.pages == 1
    in_range = cfg.fit.fill_min <= result.fill <= cfg.fit.fill_max
    assert in_range or any(w.startswith(("UNDER_FILLED", "OVER_FULL")) for w in result.warnings)
    assert not any(
        f.severity == "danger" for f in result.rewrite.report.flags if f.bullet_id is None
    )


# ---- the developer command ---------------------------------------------------------


def test_cli_replay_fails_clearly_without_a_recording(tmp_path, capsys):
    jd = tmp_path / "jd.txt"
    jd.write_text("Some job that was never recorded.", encoding="utf-8")
    code = cli_main(["run", str(jd), "--profile", str(SAMPLE), "--replay"])
    err = capsys.readouterr().err
    assert code == 1 and "parse_jd" in err and "saved in" in err


def test_cli_reports_a_missing_jd_file(capsys):
    assert cli_main(["run", "no-such-file.txt", "--profile", str(SAMPLE)]) == 2
    assert "Error" in capsys.readouterr().err


# ---- entry headers come from the profile by code -----------------------------------


def test_entry_headers_are_copied_from_the_profile():
    from app.pipeline.orchestrator import _entry_header

    edu = PROFILE.education[0].model_copy(update={"expected": True, "degree": "B.S. in CS"})
    assert _entry_header("education", edu).subtitle == "B.S. in CS (Expected)"
    already = edu.model_copy(update={"degree": "B.S. in CS (Expected)"})
    assert _entry_header("education", already).subtitle == "B.S. in CS (Expected)"  # not doubled
    current = PROFILE.experience[1].model_copy(update={"end": None})
    assert _entry_header("experience", current).end == "present"
    project = PROFILE.projects[1]  # in progress, no end date
    header = _entry_header("projects", project)
    assert header.end == "present" and header.subtitle == ", ".join(project.tech)
    done = project.model_copy(update={"end": "2025-01", "in_progress": True})
    assert _entry_header("projects", done).end == "2025-01"


def test_validator_flags_for_reserve_bullets_stay_in_the_report(tmp_path):
    result, _, _ = go(tmp_path)
    ids = {b.id for b in result.rewrite.rewrite.bullets}
    assert ids == {b.bullet.id for pe in result.pool.entries for b in pe.bullets}
    assert all(f.bullet_id in ids | {"summary", None} for f in result.rewrite.report.flags)


# ---- recordings must never hold the user's real data -------------------------------


def test_cli_refuses_to_record_with_the_real_profile(tmp_path, capsys):
    jd = tmp_path / "jd.txt"
    jd.write_text("A job.", encoding="utf-8")
    code = cli_main(["run", str(jd), "--record"])  # default profile = paths.profile
    assert code == 2 and "real profile" in capsys.readouterr().err
    assert not (tmp_path / "x").exists()


def test_recorded_rank_replies_only_name_sample_profile_ids():
    known = {e.id for e in PROFILE.education + PROFILE.experience + PROFILE.projects}
    known |= {
        f.id for e in PROFILE.education + PROFILE.experience + PROFILE.projects for f in e.facts
    }
    for path in CFG.paths.recorded_dir.glob("rank-*.json"):
        reply = json.loads(path.read_text("utf-8"))["response"]
        ids = {row["id"] for row in reply["entries"] + reply["facts"]}
        assert ids <= known, f"{path.name} names ids that are not in the sample profile"


def test_fast_option_moves_only_the_rewrite_stage_to_the_fast_model():
    from app.cli import with_fast_rewrite

    fast = with_fast_rewrite(CFG)
    assert fast.llm.stage_models["rewrite"] == "fast"
    assert fast.llm.stage_models["parse_jd"] == CFG.llm.stage_models["parse_jd"]
    assert CFG.llm.stage_models["rewrite"] == "strong"  # the original config is untouched


def test_project_status_decides_what_the_date_range_ends_with():
    from app.pipeline.orchestrator import _entry_header

    base = PROFILE.projects[1].model_copy(update={"start": "2025-10", "in_progress": False})

    def end(status, end=None, in_progress=False):
        p = base.model_copy(update={"status": status, "end": end, "in_progress": in_progress})
        return _entry_header("projects", p).end

    assert end(None) is None  # no status, no end: as before
    assert end(None, "present") == "present"
    assert end(None, in_progress=True) == "present"
    assert end("active") == "present"
    assert end("active", "2026-01") == "2026-01"  # an end date always wins
    assert end("paused") is None  # start date only
    assert end("paused", "present") is None  # paused never prints Present
    assert end("paused", in_progress=True) is None  # status beats the legacy flag
    assert end("paused", "2026-01") == "2026-01"
    assert end("complete") is None
    assert end("complete", "present") is None
    assert end("complete", "2026-01") == "2026-01"
