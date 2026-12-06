"""T15: the read-only review screen (HTML) and its view model."""

import re
import threading
from html import escape
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from app.models import Flag, ReviewBullet, SourceFact
from app.web.review_view import bullet_row, word_diff
from tests.jd_sample import JD_TEXT
from tests.test_orchestrator import PROFILE
from tests.test_web_api import bullets_of, env, env_fresh, wait_for  # noqa: F401  (module fixtures)

STATIC = Path(__file__).resolve().parent.parent / "app" / "static"


def test_word_diff_marks_added_and_removed_words():
    parts = word_diff("Wrote payment APIs in FastAPI.", "Built payment APIs in FastAPI.")
    assert [(p.kind, p.text) for p in parts] == [
        ("del", "Wrote"),
        ("add", "Built"),
        ("same", "payment APIs in FastAPI."),
    ]


def test_word_diff_identical_text_is_all_same():
    assert [p.kind for p in word_diff("a b c", "a b c")] == ["same"]


def _bullet(flags=(), facts=True):
    return ReviewBullet(
        id="b1",
        entry_id="e",
        text="Built it.",
        rewrite_text="Built it.",
        source_facts=[SourceFact(id="e-1", text="Wrote it.")] if facts else [],
        flags=list(flags),
    )


def test_danger_flag_row_uses_danger_and_icon_plus_text():
    f = Flag(code="NOT_IN_SOURCE", severity="danger", bullet_id="b1", message="m")
    row = bullet_row(_bullet([f]), "Acme")
    assert row["severity"] == "danger"
    assert row["flags"][0]["icon"] == "⊘" and row["flags"][0]["label"] == "Not in source"


def test_warning_flag_row_and_clean_row():
    f = Flag(code="NO_METRIC", severity="warning", bullet_id="b1", message="m")
    assert bullet_row(_bullet([f]), "Acme")["severity"] == "warn"
    assert bullet_row(_bullet(), "Acme")["severity"] == ""
    assert bullet_row(_bullet(facts=False), "Acme")["has_source"] is False


def test_page_shows_every_bullet_in_resume_order(env):  # noqa: F811
    _cfg, client, run_id, _ = env
    r = client.get(f"/review/{run_id}")
    assert r.status_code == 200
    state = client.get(f"/runs/{run_id}/review").json()["state"]
    bullets = bullets_of(state)
    assert bullets
    html = r.text
    positions = [html.index(f'id="b-{b["id"]}"') for b in bullets]
    assert positions == sorted(positions)
    assert f"{state['counts']['bullets']} bullet" in html
    assert "Backend Engineer · Acme" in html  # target in the top bar


def test_page_has_panels_filter_divider_and_placeholders(env):  # noqa: F811
    _cfg, client, run_id, _ = env
    html = client.get(f"/review/{run_id}").text
    for needle in (
        "Why this section order?",
        "Suggestions (",
        'data-filter="flagged"',
        'data-filter="unreviewed"',
        'class="divider"',
        'id="run-warnings"',
        "Show changes",
    ):
        assert needle in html
    for label in ("Re-run",):
        assert re.search(rf"<button[^>]*disabled[^>]*>[^<]*{label}", html)


def test_page_never_shows_placeholder_text(env):  # noqa: F811
    _cfg, client, run_id, _ = env
    assert "ADD METRIC" not in client.get(f"/review/{run_id}").text


def test_page_escapes_text(env):  # noqa: F811
    _cfg, client, run_id, _ = env
    assert "<script>alert" not in client.get(f"/review/{run_id}").text


def test_unknown_and_unfinished_runs(env):  # noqa: F811
    _cfg, client, _run_id, _ = env
    assert client.get("/review/%2e%2e").status_code == 404
    assert client.get("/review/20000101-000000").status_code == 404


def test_review_assets_stay_sans_serif_and_use_tokens():
    css = (STATIC / "app.css").read_text(encoding="utf-8")
    review = css[css.index("Review screen (T15)") :]
    assert "serif" not in review.lower().replace("sans-serif", "")
    assert not re.search(r"#[0-9a-fA-F]{3,6}\b", review)


def test_section_order_panel_shows_reasons_and_summary_reason(env):  # noqa: F811
    _cfg, client, run_id, _ = env
    state = client.get(f"/runs/{run_id}/review").json()["state"]
    html = client.get(f"/review/{run_id}").text
    panel = html[html.index("Why this section order?") : html.index('id="bullet-list"')]
    for sec in state["sections"]:
        assert sec["kind"].title() in panel
        if sec["reason"]:
            assert escape(sec["reason"]) in panel
    assert "<strong>Summary:</strong>" in panel
    if state["summary"]["reason"]:
        assert escape(state["summary"]["reason"]) in panel


def test_summary_bar_counts_and_source_chip_match_the_state(env):  # noqa: F811
    _cfg, client, run_id, _ = env
    state = client.get(f"/runs/{run_id}/review").json()["state"]
    c = state["counts"]
    html = client.get(f"/review/{run_id}").text
    assert f"{c['flagged']} flagged" in html and f"{c['accepted']} accepted" in html
    first = bullets_of(state)[0]
    assert escape(first["text"]) in html
    assert "from: " in html and first["source_facts"][0]["id"] in html
    assert escape(first["source_facts"][0]["text"]) in html


def test_a_run_that_is_not_finished_answers_409(env):  # noqa: F811
    cfg, _client, _run_id, _ = env
    gate = threading.Event()
    slow = TestClient(
        create_app(cfg, check_profile=False, profile=PROFILE, llm_factory=_gated_factory(cfg, gate))
    )
    rid = slow.post("/runs", json={"jd_text": JD_TEXT}).json()["run_id"]
    try:
        assert slow.get(f"/review/{rid}").status_code == 409
    finally:
        gate.set()
        wait_for(slow, rid)


def _gated_factory(cfg, gate):
    from app.llm import LLMClient
    from tests.test_input_screen import Gated

    return lambda: LLMClient(cfg, backend=Gated(gate), sleep=lambda s: None)


# ---- T16 --------------------------------------------------------------------------------------


def test_every_row_has_the_four_actions_and_the_page_has_undo_and_hints(env):  # noqa: F811
    _cfg, client, run_id, _ = env
    html = client.get(f"/review/{run_id}").text
    n = html.count('data-bullet="')
    for act in ("accept", "edit", "swap", "remove"):
        assert html.count(f'data-act="{act}"') == n
    assert 'id="undo-btn"' in html and 'aria-label="Undo last change' in html
    assert 'id="key-hints"' in html and 'id="keys-enabled"' in html
    assert "/static/review.js" in html
    assert "[ADD METRIC]" not in html


def test_undo_button_is_enabled_only_when_there_is_something_to_undo(env_fresh):  # noqa: F811
    _cfg, client, run_id = env_fresh
    assert 'id="undo-btn"' in client.get(f"/review/{run_id}").text
    html = client.get(f"/review/{run_id}").text
    assert re.search(r'id="undo-btn"[^>]*\bdisabled\b', html)
    bid = bullets_of(client.get(f"/runs/{run_id}/review").json()["state"])[0]["id"]
    client.post(f"/runs/{run_id}/bullets/{bid}/accept")
    html = client.get(f"/review/{run_id}").text
    assert not re.search(r'id="undo-btn"[^>]*\bdisabled\b', html)
    assert 'data-reviewed="true"' in html


def test_review_script_is_local_and_sans_serif_and_has_no_literals_for_styling():
    js = (STATIC / "review.js").read_text(encoding="utf-8")
    assert "http://" not in js and "https://" not in js  # only local endpoints
    assert "serif" not in js.lower()
    assert not re.search(r"#[0-9a-fA-F]{3,6}\b", js)
    css = (STATIC / "app.css").read_text(encoding="utf-8")
    t16 = css[css.index("Review screen actions (T16)") :]
    assert "serif" not in t16.lower()
    assert not re.search(r"#[0-9a-fA-F]{3,6}\b", t16)


# ---- T17 --------------------------------------------------------------------------------------


def test_right_pane_has_preview_zoom_meter_and_text_version(env):  # noqa: F811
    _cfg, client, run_id, _ = env
    html = client.get(f"/review/{run_id}").text
    for needle in (
        'id="preview-frame"',
        f'data-src="/runs/{run_id}/preview.pdf"',
        'data-zoom="page-fit"',
        'data-zoom="100"',
        'id="rendering"',
        'id="resume-text"',
        'role="meter"',
        "/static/preview.js",
    ):
        assert needle in html
    assert "appears here in a later step" not in html
    assert "[ADD METRIC]" not in html


def test_preview_script_is_local_and_has_no_styling_literals():
    js = (STATIC / "preview.js").read_text(encoding="utf-8")
    assert "http://" not in js and "https://" not in js and "cdn" not in js.lower()
    assert not re.search(r"#[0-9a-fA-F]{3,6}\b", js)


def _meter_html(pct):
    from jinja2 import Environment, FileSystemLoader

    env_ = Environment(loader=FileSystemLoader(str(STATIC.parent / "templates")), autoescape=True)
    return env_.from_string('{% from "_components.html" import meter %}{{ meter(pct) }}').render(pct=pct)


def test_meter_states_and_boundaries():
    cases = {
        50: ("Room for more", "room"),
        84: ("Room for more", "room"),
        85: ("Fits on one page", None),
        100: ("Fits on one page", None),
        101: ("Overflows", "over"),
    }
    for pct, (label, cls) in cases.items():
        html = _meter_html(pct)
        assert f"{pct}%" in html and label in html, pct
        for other in ("Room for more", "Fits on one page", "Overflows"):
            assert (other in html) == (other == label), (pct, other)
        meter_cls = re.search(r'class="meter ?([a-z]*)"', html).group(1)
        assert meter_cls == (cls or ""), pct
    assert 'aria-valuenow="100"' in _meter_html(130)  # the bar is capped; the number is not
    assert "130%" in _meter_html(130)


def test_page_count_is_plural_for_two_pages():
    from jinja2 import Environment, FileSystemLoader

    t = Environment(loader=FileSystemLoader(str(STATIC.parent / "templates")))
    out = t.from_string('{{ v.pages }} page{{ "" if v.pages == 1 else "s" }}').render(v={"pages": 2})
    assert out == "2 pages"


# ---- T18 --------------------------------------------------------------------------------------


def test_export_button_and_dialog_are_on_the_page(env):  # noqa: F811
    _cfg, client, run_id, _ = env
    html = client.get(f"/review/{run_id}").text
    assert 'id="export-btn"' in html and "primary lg" in html
    assert not re.search(r'id="export-btn"[^>]*\bdisabled\b', html) or '"overflows"' in html
    for needle in ('role="dialog"', 'aria-modal="true"', 'aria-labelledby="export-title"', "Go back", "Export anyway"):
        assert needle in html
    assert "Jane_Doe" not in html
    assert "[ADD METRIC]" not in html


def test_export_button_is_disabled_when_the_page_overflows(env, monkeypatch):  # noqa: F811
    from app.web import routes_review

    _cfg, client, run_id, _ = env
    real = routes_review.review_view
    monkeypatch.setattr(routes_review, "review_view", lambda state: {**real(state), "overflows": True})
    html = client.get(f"/review/{run_id}").text
    tag = re.search(r'<button[^>]*id="export-btn"[^>]*>', html).group(0)
    assert "disabled" in tag and 'aria-disabled="true"' in tag and "overflows" in tag
    assert "Page overflows" in html  # the banner agrees with the button


# ---- T20: empty, all-flagged and run-level warning states -------------------------------------


def test_run_warnings_get_a_plain_label_and_keep_their_text():
    from app.web.review_view import warning_item

    w = warning_item("UNDER_FILLED: could not reach 95% (best 80.2%)")
    assert w == {"code": "UNDER_FILLED", "label": "Page is not full", "text": "could not reach 95% (best 80.2%)"}
    assert warning_item("WEAK_COVERAGE: missing Kubernetes")["label"] == "Weak coverage"
    assert warning_item("UNCOVERED: no bullet covers X.")["label"] == "Requirements not covered"
    other = warning_item("something else entirely")
    assert other["label"] == "Note" and other["text"] == "something else entirely"


def _with_view(monkeypatch, **changes):
    from app.web import routes_review

    real = routes_review.review_view
    monkeypatch.setattr(routes_review, "review_view", lambda state: {**real(state), **changes})


def test_page_shows_labelled_run_warnings_with_icon_and_text(env, monkeypatch):  # noqa: F811
    from app.web.review_view import warning_item

    _cfg, client, run_id, _ = env
    items = [
        warning_item("WEAK_COVERAGE: only 2 of 6 requirements match."),
        warning_item("UNDER_FILLED: could not reach 95% (best 80.0%)"),
    ]
    _with_view(monkeypatch, warning_items=items)
    html = client.get(f"/review/{run_id}").text
    assert "<strong>Weak coverage.</strong> only 2 of 6 requirements match." in html
    assert "<strong>Page is not full.</strong>" in html
    assert html.count('data-warning=') >= 2 and "WEAK_COVERAGE:" not in html


def test_page_with_no_bullets_says_what_to_do(env, monkeypatch):  # noqa: F811
    _cfg, client, run_id, _ = env
    _with_view(monkeypatch, no_bullets=True, all_flagged=False)
    html = client.get(f"/review/{run_id}").text
    assert 'id="no-bullets"' in html and "No bullets on this resume." in html and "Undo" in html


def test_page_with_every_bullet_flagged_says_flags_do_not_block_export(env, monkeypatch):  # noqa: F811
    _cfg, client, run_id, _ = env
    _with_view(monkeypatch, no_bullets=False, all_flagged=True)
    html = client.get(f"/review/{run_id}").text
    assert 'id="all-flagged"' in html and "Flags do not block export." in html


def test_the_real_run_is_neither_empty_nor_all_flagged(env):  # noqa: F811
    _cfg, client, run_id, _ = env
    html = client.get(f"/review/{run_id}").text
    assert 'id="no-bullets"' not in html and 'id="all-flagged"' not in html


def test_no_bullets_and_all_flagged_are_computed_from_the_real_counts():
    from types import SimpleNamespace as NS

    from app.web.review_view import review_view

    def view(bullets, flagged):
        state = NS(
            sections=[], counts=NS(bullets=bullets, flagged=flagged, accepted=0), summary={},
            suggestions=[], warnings=["UNDER_FILLED: could not reach 95% (best 70.0%)"],
            overflows=False, can_undo=False, pages=1, fill=0.7,
        )
        return review_view(state)

    assert view(0, 0)["no_bullets"] is True and view(0, 0)["all_flagged"] is False
    assert view(4, 4)["all_flagged"] is True and view(4, 4)["no_bullets"] is False
    assert view(4, 3)["all_flagged"] is False
    assert view(4, 3)["warning_items"][0]["label"] == "Page is not full"


def test_overflow_banner_has_icon_and_text_and_says_what_to_do(env, monkeypatch):  # noqa: F811
    _cfg, client, run_id, _ = env
    _with_view(monkeypatch, overflows=True)
    html = client.get(f"/review/{run_id}").text
    banner = re.search(r'<div class="banner" role="alert"><span class="ic" aria-hidden="true">⚠</span><div>(.*?)</div>', html)
    assert banner and "Page overflows." in banner.group(1) and "Remove or edit a bullet" in banner.group(1)
