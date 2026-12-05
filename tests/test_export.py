"""Export tests: confirmation list, _DRAFT, file name, overflow refusal, decisions.json."""

import json
from pathlib import Path

import pytest

from app.review import ReviewSession
from app.review.export import export_file_name
from tests.test_orchestrator import CFG, PROFILE, cfg_in, go


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    cfg = cfg_in(tmp_path_factory.mktemp("runs"))
    return go(None, cfg=cfg)[0]


@pytest.fixture
def session(run, tmp_path):
    (Path(run.run_dir) / "decisions.json").unlink(missing_ok=True)  # the run folder is shared
    cfg = CFG.model_copy(
        update={"paths": CFG.paths.model_copy(update={"exports_dir": tmp_path / "exports"})}
    )
    return ReviewSession.from_run(run, PROFILE, cfg)


def first_bullet(s):
    return s.state().sections[0].entries[0].bullets[0]


# ---- file name ------------------------------------------------------------------------


def test_file_name_is_name_dash_resume():
    assert export_file_name("Jane Doe", False, CFG) == "Jane Doe - Resume.pdf"


def test_draft_suffix_goes_before_the_extension():
    assert export_file_name("Jane Doe", True, CFG) == "Jane Doe - Resume_DRAFT.pdf"


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ('Jane: "J" <Doe>/x', "Jane J Doe x - Resume.pdf"),
        ("Jane   Doe.. ", "Jane Doe - Resume.pdf"),
        ("José Núñez", "José Núñez - Resume.pdf"),
        ("???", "Resume - Resume.pdf"),
        ("A\tB\nC", "A B C - Resume.pdf"),
    ],
)
def test_file_name_is_safe_for_windows(name, expected):
    assert export_file_name(name, False, CFG) == expected


def test_a_long_name_is_cut():
    stem = export_file_name("x" * 500, False, CFG)
    assert len(stem) <= CFG.export.max_name_chars + len(" - Resume.pdf")


# ---- a clean page ---------------------------------------------------------------------


def test_a_page_with_no_danger_flags_exports_without_confirmation(run, tmp_path):
    """Keep only bullets with no danger flag, then export without confirm."""
    session = ReviewSession.from_run(run, PROFILE, CFG)
    for b in _bullets(session.state()):
        if any(f.severity == "danger" for f in b.flags):
            session.remove(b.id)
    cfg = CFG.model_copy(
        update={"paths": CFG.paths.model_copy(update={"exports_dir": tmp_path / "exports"})}
    )
    session._cfg = cfg
    state = session.state()
    if state.summary.flags and any(f.severity == "danger" for f in state.summary.flags):
        pytest.skip("summary carries a danger flag in this scripted run")
    result = session.export()
    assert result.status == "exported"
    assert result.file_name == f"{PROFILE.basics.name} - Resume.pdf"


def test_export_writes_the_pdf_into_a_folder_for_the_run(session, run):
    result = session.export(confirm=True)
    assert result.status == "exported"
    pdf = Path(result.path)
    assert pdf.parent.name == run.run_id and pdf.name == result.file_name
    assert pdf.read_bytes().startswith(b"%PDF")
    assert pdf.parent.parent == session._cfg.paths.exports_dir


def test_export_pdf_has_the_reviewed_text_not_the_original(session):
    b = first_bullet(session)
    session.edit(b.id, "Wrote a distinctive reviewed sentence.")
    result = session.export(confirm=True)
    import fitz

    text = "".join(p.get_text() for p in fitz.open(result.path))
    assert "distinctive reviewed sentence" in text
    assert b.text not in text


def test_export_pdf_is_one_page_and_filled(session):
    import fitz

    result = session.export(confirm=True)
    assert fitz.open(result.path).page_count == 1


# ---- confirmation ---------------------------------------------------------------------


def hand_number(s):
    b = first_bullet(s)
    s.edit(b.id, "Served 9876 customers every day.")
    return b


def test_a_danger_flag_needs_confirmation_and_nothing_is_written(session, run):
    b = hand_number(session)
    result = session.export(confirm=False)
    assert result.status == "needs_confirmation" and result.file_name is None
    assert any(i.kind == "danger_flag" and i.bullet_id == b.id for i in result.check.items)
    assert not session._cfg.paths.exports_dir.exists()
    assert not (Path(run.run_dir) / "decisions.json").exists()


def test_confirming_exports_a_flagged_page_without_draft(session):
    hand_number(session)
    result = session.export(confirm=True)
    assert result.status == "exported"
    assert not result.check.draft and "_DRAFT" not in result.file_name


def test_warning_flags_never_block_export(session):
    check = session.export_check()
    assert not any(i.code in ("NO_METRIC", "TOO_LONG", "DUPLICATE_VERB") for i in check.items)
    assert all(i.kind != "danger_flag" or i.code for i in check.items)


def _bullets(state):
    return [b for s in state.sections for e in s.entries for b in e.bullets]


def test_an_unconfirmed_bracket_number_makes_the_file_a_draft(session):
    b = first_bullet(session)
    session.edit(b.id, "Served [15] customers every day.")
    check = session.export_check()
    assert check.draft and check.file_name.endswith("_DRAFT.pdf")
    assert any(i.kind == "unconfirmed_number" for i in check.items)
    assert session.export(confirm=False).status == "needs_confirmation"
    result = session.export(confirm=True)
    assert result.file_name == f"{PROFILE.basics.name} - Resume_DRAFT.pdf"
    assert Path(result.path).name == result.file_name


def test_undoing_the_bad_edit_clears_the_draft(session):
    b = first_bullet(session)
    session.edit(b.id, "Served [15] customers every day.")
    session.undo()
    assert not session.export_check().draft


# ---- overflow -------------------------------------------------------------------------


def test_overflow_is_refused_even_with_confirm(session):
    snap = session._snap
    session._snap = type(snap)(**{**snap.__dict__, "pages": 2})
    result = session.export(confirm=True)
    assert result.status == "refused" and result.check.overflows
    assert not session._cfg.paths.exports_dir.exists()


def test_underfilled_page_is_not_refused(session):
    snap = session._snap
    session._snap = type(snap)(**{**snap.__dict__, "fill": 0.5})
    assert session.export(confirm=True).status == "exported"


# ---- decisions.json -------------------------------------------------------------------


def test_decisions_json_has_every_decision_and_the_export_info(session, run):
    bs = [b for s in session.state().sections for e in s.entries for b in e.bullets]
    session.accept(bs[0].id)
    session.remove(bs[1].id)
    session.undo()
    result = session.export(confirm=True)
    data = json.loads((Path(run.run_dir) / "decisions.json").read_text(encoding="utf-8"))
    assert [d["action"] for d in data["decisions"]] == ["accept", "remove", "undo"]
    assert data["decisions"][2]["undone"] == 2
    assert data["export"]["file_name"] == result.file_name
    assert data["export"]["confirmed"] is True and data["export"]["draft"] is False
    assert Path(result.decisions_path) == Path(run.run_dir) / "decisions.json"


def test_exporting_again_rewrites_the_same_files(session, run):
    first = session.export(confirm=True)
    b = first_bullet(session)
    session.accept(b.id)
    second = session.export(confirm=True)
    assert first.path == second.path
    data = json.loads(Path(second.decisions_path).read_text(encoding="utf-8"))
    assert len(data["decisions"]) == 1
    assert len(list(Path(second.path).parent.iterdir())) == 1


def test_a_path_in_the_config_pattern_cannot_leave_the_export_folder():
    export = CFG.export.model_copy(update={"file_pattern": "../{name}/x", "draft_suffix": r"\d"})
    cfg = CFG.model_copy(update={"export": export})
    name = export_file_name("Jane", True, cfg)
    assert "/" not in name and "\\" not in name and name.endswith(".pdf")


# ---- placeholder text (edit refuses it, so plant it in the run's page) -----------------


def _plant(run, summary=None, bullet=False):
    from app.models import ResumeSection

    content = run.content
    if bullet:
        sections = []
        done = False
        for s in content.sections:
            entries = []
            for e in s.entries:
                if e.bullets and not done:
                    first = e.bullets[0].model_copy(
                        update={"text": f"Built a thing {CFG.content.placeholder}."}
                    )
                    e = e.model_copy(update={"bullets": [first, *e.bullets[1:]]})
                    done = True
                entries.append(e)
            sections.append(s.model_copy(update={"entries": entries}))
        content = content.model_copy(update={"sections": sections})
    if summary:
        content = content.model_copy(
            update={"sections": [ResumeSection(kind="summary", text=summary), *content.sections]}
        )
    return run.model_copy(update={"content": content})


def test_placeholder_text_in_a_bullet_needs_confirmation_and_makes_a_draft(run, tmp_path):
    cfg = CFG.model_copy(
        update={"paths": CFG.paths.model_copy(update={"exports_dir": tmp_path / "exports"})}
    )
    s = ReviewSession.from_run(_plant(run, bullet=True), PROFILE, cfg)
    check = s.export_check()
    item = next(i for i in check.items if i.kind == "placeholder")
    assert CFG.content.placeholder in item.text and check.draft
    assert check.file_name.endswith("_DRAFT.pdf")
    assert s.export(confirm=False).status == "needs_confirmation"
    assert not (tmp_path / "exports").exists()
    assert s.export(confirm=True).file_name.endswith("_DRAFT.pdf")


def test_placeholder_text_in_the_summary_needs_confirmation_and_makes_a_draft(run):
    text = f"Experience at work {CFG.content.placeholder}."
    s = ReviewSession.from_run(_plant(run, summary=text), PROFILE, CFG)
    check = s.export_check()
    assert any(i.kind == "placeholder" and i.bullet_id == "summary" for i in check.items)
    assert check.draft and check.needs_confirmation


def test_a_page_with_only_warning_flags_exports_without_confirmation(run, tmp_path):
    cfg = CFG.model_copy(
        update={"paths": CFG.paths.model_copy(update={"exports_dir": tmp_path / "exports"})}
    )
    s = ReviewSession.from_run(run, PROFILE, cfg)
    for b in _bullets(s.state()):
        if any(f.severity == "danger" for f in b.flags):
            s.remove(b.id)
    state = s.state()
    if any(f.severity == "danger" for f in state.summary.flags):
        pytest.skip("summary carries a danger flag in this scripted run")
    assert s.export().status == "exported"
