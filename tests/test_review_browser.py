"""T15: the review screen in real Chromium (layout numbers, filter, toggles, divider)."""

import json
import re

import pytest
from fastapi.testclient import TestClient  # noqa: F401
from playwright.sync_api import sync_playwright

from tests.jd_sample import JD_TEXT
from tests.test_input_screen import Server
from tests.test_web_api import wait_for


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    s = Server(tmp_path_factory.mktemp("review-browser"))
    import urllib.request

    req = urllib.request.Request(
        s.url + "/runs",
        data=json.dumps({"jd_text": JD_TEXT, "target": "Backend Engineer · Acme"}).encode(),
        headers={"Content-Type": "application/json"},
    )
    run_id = json.loads(urllib.request.urlopen(req).read())["run_id"]

    class _C:  # tiny client for wait_for
        def get(self, path):
            class R:
                def json(_self):
                    return json.loads(urllib.request.urlopen(s.url + path).read())

            return R()

    wait_for(_C(), run_id)
    yield s, run_id
    s.stop()


@pytest.fixture(scope="module")
def page(site):
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1280, "height": 800})
        pg.set_default_timeout(30000)
        s, run_id = site
        pg.goto(f"{s.url}/review/{run_id}")
        yield pg
        b.close()


def test_topbar_is_48px_and_panes_are_55_45(page):
    assert page.eval_on_selector(".topbar", "e => e.getBoundingClientRect().height") == 48
    left = page.eval_on_selector(".pane.left", "e => e.getBoundingClientRect().width")
    right = page.eval_on_selector(".pane.right", "e => e.getBoundingClientRect().width")
    assert 0.53 < left / (left + right) < 0.57
    assert "Backend Engineer" in page.inner_text("#role-line")


def test_left_pane_scrolls_alone(page):
    page.eval_on_selector(".pane.left", "e => { e.scrollTop = 200 }")
    assert page.evaluate("window.scrollY") == 0
    assert page.eval_on_selector(".pane.right", "e => e.scrollTop") == 0
    assert page.eval_on_selector(
        ".pane.left", "e => e.style.overflow || getComputedStyle(e).overflowY"
    ) in (
        "auto",
        "scroll",
    )
    page.eval_on_selector(".pane.left", "e => { e.scrollTop = 0 }")


def test_divider_drags_and_uses_arrow_keys(page):
    before = page.eval_on_selector(".pane.left", "e => e.getBoundingClientRect().width")
    page.focus(".divider")
    page.keyboard.press("ArrowRight")
    after = page.eval_on_selector(".pane.left", "e => e.getBoundingClientRect().width")
    assert after > before
    box = page.locator(".divider").bounding_box()
    page.mouse.move(box["x"] + 4, box["y"] + 100)
    page.mouse.down()
    page.mouse.move(400, box["y"] + 100)
    page.mouse.up()
    dragged = page.eval_on_selector(".pane.left", "e => e.getBoundingClientRect().width")
    assert dragged < after
    page.keyboard.press("Tab")
    page.eval_on_selector(".panes", "e => e.style.removeProperty('--left-width')")


def test_filter_shows_and_hides_rows(page):
    total = page.locator("[data-bullet]").count()
    flagged = page.locator('[data-bullet][data-flagged="true"]').count()
    unreviewed = page.locator('[data-bullet][data-reviewed="false"]').count()
    visible = lambda: page.locator("[data-bullet]:visible").count()
    page.click('[data-filter="flagged"]')
    assert visible() == flagged
    assert page.is_visible("#filter-empty") == (flagged == 0)
    page.click('[data-filter="unreviewed"]')
    assert visible() == unreviewed
    page.click('[data-filter="all"]')
    assert visible() == total
    assert page.get_attribute('[data-filter="all"]', "aria-pressed") == "true"


def test_filter_with_no_match_shows_the_empty_message(page):
    page.evaluate(
        "document.querySelectorAll('[data-bullet]').forEach(r => r.dataset.flagged = 'false')"
    )
    page.click('[data-filter="flagged"]')
    assert page.locator("[data-bullet]:visible").count() == 0
    assert page.is_visible("#filter-empty")
    assert page.locator("[data-group]:visible").count() == 0
    page.click('[data-filter="all"]')
    assert not page.is_visible("#filter-empty")


def test_provenance_chip_shows_source_and_diff_toggles(page):
    row = page.locator("[data-bullet]").first
    chip = row.locator("button.chip")
    src = page.locator(f"#{chip.get_attribute('aria-controls')}")
    assert not src.is_visible()
    chip.click()
    assert src.is_visible() and src.inner_text().strip()
    chip.click()
    assert not src.is_visible()
    btn = row.locator('[aria-controls^="diff-"]')
    diff = page.locator(f"#{btn.get_attribute('aria-controls')}")
    assert not diff.is_visible()
    btn.click()
    assert diff.is_visible()
    assert btn.get_attribute("aria-pressed") == "true"


def test_flag_styles_follow_the_tokens(page):
    css = page.evaluate(
        """() => {
        const out = {};
        const root = getComputedStyle(document.documentElement);
        for (const k of ['warn', 'danger']) {
          const el = document.createElement('article');
          el.className = 'bullet ' + k;
          document.body.appendChild(el);
          const c = getComputedStyle(el);
          out[k] = [c.borderLeftWidth, c.borderLeftColor, c.backgroundColor];
          el.remove();
        }
        const tok = n => { const d = document.createElement('i'); d.style.color = root.getPropertyValue(n);
          document.body.appendChild(d); const v = getComputedStyle(d).color; d.remove(); return v; };
        out.t = {icon: tok('--warning-icon'), tint: tok('--warning-tint'),
                 dacc: tok('--danger-accent'), dtint: tok('--danger-tint')};
        return out;
    }"""
    )
    assert css["warn"] == ["3px", css["t"]["icon"], css["t"]["tint"]]
    assert css["danger"] == ["3px", css["t"]["dacc"], css["t"]["dtint"]]


def test_no_serif_and_no_horizontal_overflow_at_1280(page):
    fams = page.evaluate(
        "[...document.querySelectorAll('body *')].map(e => getComputedStyle(e).fontFamily)"
    )
    assert not any(re.search(r"\b(times|georgia|garamond)\b", f, re.IGNORECASE) for f in fams)
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


def test_screenshot_for_the_mockup_comparison(page, tmp_path):
    page.screenshot(path=str(tmp_path / "review-1280.png"))
    assert (tmp_path / "review-1280.png").stat().st_size > 5000


# ---- T16: actions, undo, keyboard ------------------------------------------------------------


def _counts(page):
    return page.inner_text(".summary-bar")


def _row_ids(page):
    return page.eval_on_selector_all("[data-bullet]", "els => els.map(e => e.dataset.bullet)")


def _fresh(page, site):
    s, run_id = site
    # the run is shared by the tests: undo everything so each starts from the pipeline's output
    while page.request.get(f"{s.url}/runs/{run_id}/review").json()["state"]["can_undo"]:
        page.request.post(f"{s.url}/runs/{run_id}/undo")
    page.goto(f"{s.url}/review/{run_id}")
    page.evaluate("localStorage.clear()")
    page.reload()


def test_accept_updates_row_and_counts_without_reload(page, site):
    _fresh(page, site)
    page.evaluate("window.__marker = 1")
    row = page.locator('[data-bullet][data-reviewed="false"]').first
    bid = row.get_attribute("data-bullet")
    before = page.locator('[data-bullet][data-reviewed="true"]').count()
    row.locator('[data-act="accept"]').click()
    page.wait_for_selector(f'#b-{bid}[data-reviewed="true"]')
    assert page.locator('[data-bullet][data-reviewed="true"]').count() == before + 1
    assert f"{before + 1} accepted" in _counts(page)
    assert page.evaluate("window.__marker") == 1  # same document: no full reload
    assert page.is_visible(".toast")
    assert page.is_enabled("#undo-btn")


def test_undo_button_reverses_actions_in_sequence(page, site):
    _fresh(page, site)
    ids = _row_ids(page)
    page.locator(f"#b-{ids[0]} [data-act=accept]").click()
    page.wait_for_selector(f'#b-{ids[0]}[data-reviewed="true"]')
    page.locator(f"#b-{ids[1]} [data-act=accept]").click()
    page.wait_for_selector(f'#b-{ids[1]}[data-reviewed="true"]')
    page.click("#undo-btn")
    page.wait_for_selector(f'#b-{ids[1]}[data-reviewed="false"]')
    assert page.get_attribute(f"#b-{ids[0]}", "data-reviewed") == "true"
    page.keyboard.press("Control+z")
    page.wait_for_selector(f'#b-{ids[0]}[data-reviewed="false"]')
    assert page.is_disabled("#undo-btn")


def test_remove_then_undo_restores_the_row(page, site):
    _fresh(page, site)
    ids = _row_ids(page)
    page.locator(f"#b-{ids[0]} [data-act=remove]").click()
    page.wait_for_selector(f"#b-{ids[0]}", state="detached")
    assert "Removed" in page.inner_text(".toast")
    page.click(".toast [data-toast-undo]")
    page.wait_for_selector(f"#b-{ids[0]}")
    assert _row_ids(page) == ids


def test_edit_is_inline_with_cancel_and_save_and_shows_server_flags(page, site):
    _fresh(page, site)
    bid = _row_ids(page)[0]
    row = page.locator(f"#b-{bid}")
    original = row.locator(".bullet-text").inner_text()
    row.locator('[data-act="edit"]').click()
    box = row.locator("textarea")
    assert box.input_value() == original
    box.fill("changed")
    row.locator("[data-editor] >> text=Cancel").click()
    assert row.locator("textarea").count() == 0
    assert row.locator(".bullet-text").inner_text() == original
    row.locator('[data-act="edit"]').click()
    row.locator("textarea").fill("Invented a Kubernetes platform serving 9,999 users")
    row.locator("[data-editor] >> text=Save").click()
    page.wait_for_function(
        "id => document.querySelector('#b-' + id + ' .bullet-text').textContent.includes('Kubernetes')",
        arg=bid,
    )
    assert page.get_attribute(f"#b-{bid}", "data-flagged") == "true"
    assert "Not in source" in page.inner_text(f"#b-{bid} .meta")
    page.click("#undo-btn")
    page.wait_for_function(
        "id => document.querySelector('#b-' + id + ' .bullet-text').textContent !== ''"
        " && !document.querySelector('#b-' + id + ' .bullet-text').textContent.includes('Kubernetes')",
        arg=bid,
    )


def test_empty_edit_is_refused_inline(page, site):
    _fresh(page, site)
    bid = _row_ids(page)[0]
    row = page.locator(f"#b-{bid}")
    row.locator('[data-act="edit"]').click()
    row.locator("textarea").fill("   ")
    row.locator("[data-editor] >> text=Save").click()
    assert "cannot be empty" in row.locator("[data-editor]").inner_text()


def test_swap_picker_lists_alternatives_and_swaps(page, site):
    _fresh(page, site)
    for bid in _row_ids(page):
        row = page.locator(f"#b-{bid}")
        row.locator('[data-act="swap"]').click()
        row.locator("[data-picker] .lbl").first.wait_for()
        if row.locator("[data-picker] .alt").count():
            before = row.locator(".bullet-text").inner_text()
            alt_text = row.locator("[data-picker] .alt span").first.inner_text()
            row.locator("[data-picker] .alt").first.click()
            has = "t => [...document.querySelectorAll('.bullet-text')].some(e => e.textContent === t)"
            page.wait_for_function(has, arg=alt_text)
            assert page.evaluate(has, before) is False  # the old bullet left the page
            page.click("#undo-btn")
            page.wait_for_function(has, arg=before)
            return
        row.locator("[data-picker] >> text=Cancel").click()
    pytest.skip("no bullet has an alternative in this fixture profile")


def test_filter_is_kept_after_an_action(page, site):
    _fresh(page, site)
    page.click('[data-filter="unreviewed"]')
    bid = page.locator("[data-bullet]:visible").first.get_attribute("data-bullet")
    page.locator(f"#b-{bid} [data-act=accept]").click()
    page.wait_for_selector(f'#b-{bid}[data-reviewed="true"]', state="hidden")
    assert page.get_attribute('[data-filter="unreviewed"]', "aria-pressed") == "true"


def test_shortcuts_work_only_when_the_list_has_focus(page, site):
    _fresh(page, site)
    ids = _row_ids(page)
    # focus is outside the list (on a filter button): A does nothing
    page.focus('[data-filter="all"]')
    page.keyboard.press("a")
    page.wait_for_timeout(300)
    assert page.locator('[data-bullet][data-reviewed="true"]').count() == 0
    # J / K move between rows
    page.focus(f"#b-{ids[0]}")
    page.keyboard.press("j")
    assert page.evaluate("document.activeElement.id") == f"b-{ids[1]}"
    page.keyboard.press("k")
    assert page.evaluate("document.activeElement.id") == f"b-{ids[0]}"
    # D toggles the diff of the focused row
    diff = page.locator(f"#b-{ids[0]} .diff")
    if diff.count():
        page.keyboard.press("d")
        assert diff.is_visible()
        page.keyboard.press("d")
        assert not diff.is_visible()
    # A accepts the focused row, and the focus stays on it
    page.keyboard.press("a")
    page.wait_for_selector(f'#b-{ids[0]}[data-reviewed="true"]')
    assert page.evaluate("document.activeElement.id") == f"b-{ids[0]}"
    # E opens the editor; typing letters in it does not trigger shortcuts
    page.keyboard.press("e")
    page.wait_for_selector(f"#b-{ids[0]} textarea")
    page.keyboard.type("jkrs")
    assert page.locator(f"#b-{ids[0]} textarea").count() == 1
    page.keyboard.press("Escape")
    assert page.locator(f"#b-{ids[0]} textarea").count() == 0


def test_the_setting_turns_single_key_shortcuts_off(page, site):
    _fresh(page, site)
    ids = _row_ids(page)
    page.uncheck("#keys-enabled")
    page.reload()
    assert not page.is_checked("#keys-enabled")  # remembered
    page.focus(f"#b-{ids[0]}")
    page.keyboard.press("j")
    page.keyboard.press("a")
    page.wait_for_timeout(300)
    assert page.evaluate("document.activeElement.id") == f"b-{ids[0]}"
    assert page.get_attribute(f"#b-{ids[0]}", "data-reviewed") == "false"
    page.check("#keys-enabled")


def test_hints_bar_is_monospace_and_controls_are_labelled(page, site):
    _fresh(page, site)
    assert "mono" in page.eval_on_selector("#key-hints", "e => getComputedStyle(e).fontFamily").lower() or (
        "Consolas" in page.eval_on_selector("#key-hints", "e => getComputedStyle(e).fontFamily")
    )
    assert page.get_attribute("#undo-btn", "aria-label")
    # every button has an accessible name
    nameless = page.evaluate(
        "() => [...document.querySelectorAll('button')].filter(b => !(b.getAttribute('aria-label') || b.textContent.trim())).length"
    )
    assert nameless == 0


def test_focused_row_is_not_hidden_behind_the_sticky_bar_and_has_a_focus_ring(page, site):
    _fresh(page, site)
    ids = _row_ids(page)
    page.focus(f"#b-{ids[0]}")
    for _ in range(len(ids) - 1):
        page.keyboard.press("j")
    last = page.locator(f"#b-{ids[-1]}")
    top = last.bounding_box()["y"]
    bar = page.locator(".summary-bar").bounding_box()
    assert top >= bar["y"] + bar["height"] - 1
    ring = page.eval_on_selector(
        f"#b-{ids[-1]}", "e => { const s = getComputedStyle(e); return [s.outlineWidth, s.outlineStyle]; }"
    )
    assert ring == ["2px", "solid"]
    page.keyboard.press("k")
    first_bottom = page.locator(f"#b-{ids[-1]}").bounding_box()["y"]
    assert first_bottom is not None


def test_fit_loop_message_is_shown_after_a_change(page, site):
    _fresh(page, site)

    def inject(route):
        resp = route.fetch()
        body = json.loads(resp.text())
        body["result"]["messages"] = ["To keep one page, dropped: Example bullet."]
        route.fulfill(response=resp, body=json.dumps(body))

    page.route("**/bullets/*/accept", inject)
    page.locator("[data-bullet] [data-act=accept]").first.click()
    page.wait_for_selector(".toast")
    assert "dropped: Example bullet" in page.inner_text(".toast")
    page.unroute("**/bullets/*/accept")
    page.click(".toast [aria-label='Dismiss message']")
    assert page.locator(".toast").count() == 0


def test_a_failed_action_shows_the_error_and_keeps_the_page(page, site):
    _fresh(page, site)
    page.route(
        "**/bullets/*/accept",
        lambda r: r.fulfill(status=400, content_type="application/json", body='{"detail": "No such bullet."}'),
    )
    page.locator("[data-bullet] [data-act=accept]").first.click()
    page.wait_for_selector(".toast.error")
    assert "No such bullet" in page.inner_text(".toast")
    page.unroute("**/bullets/*/accept")
    # the next action still works (busy flag released)
    page.locator("[data-bullet] [data-act=accept]").first.click()
    page.wait_for_selector('[data-bullet][data-reviewed="true"]')


# ---- T17: preview pane -----------------------------------------------------------------------


def _frame_src(page):
    return page.get_attribute("#preview-frame", "src")


def test_preview_shows_the_pdf_on_a_subtle_backdrop_with_zoom_and_page_count(page, site):
    _fresh(page, site)
    page.wait_for_function("document.getElementById('preview-frame').src.startsWith('blob:')")
    assert "zoom=page-fit" in _frame_src(page)
    assert page.inner_text("#page-count").strip() == "1 page"
    stage = page.eval_on_selector("#preview-stage", "e => getComputedStyle(e).backgroundColor")
    pane = page.eval_on_selector(".pane.left", "e => getComputedStyle(e).backgroundColor")
    assert stage == pane  # bg.subtle token
    assert page.eval_on_selector(".page-frame", "e => getComputedStyle(e).boxShadow") != "none"
    page.click('#zoom [data-zoom="100"]')
    assert "zoom=100" in _frame_src(page)
    assert page.get_attribute('#zoom [data-zoom="100"]', "aria-pressed") == "true"
    assert page.get_attribute('#zoom [data-zoom="page-fit"]', "aria-pressed") == "false"
    page.click('#zoom [data-zoom="page-fit"]')
    assert "zoom=page-fit" in _frame_src(page)


def test_preview_is_fetched_again_after_an_action_and_meter_shows_number_and_text(page, site):
    _fresh(page, site)
    page.wait_for_function("document.getElementById('preview-frame').src.startsWith('blob:')")
    first = _frame_src(page)
    meter = page.inner_text("#fit-slot")
    assert "%" in meter and any(t in meter for t in ("Room for more", "Fits on one page", "Overflows"))
    assert page.get_attribute("#fit-slot [role=meter]", "aria-valuenow")
    page.locator("[data-bullet] [data-act=accept]").first.click()
    page.wait_for_function("old => document.getElementById('preview-frame').src !== old", arg=first)
    assert page.is_hidden("#rendering")


def test_last_good_pdf_stays_under_a_rendering_overlay_and_requests_are_serialized(page, site):
    _fresh(page, site)
    page.wait_for_function("document.getElementById('preview-frame').src.startsWith('blob:')")
    before = _frame_src(page)
    state = {"open": 0, "max": 0, "calls": 0}

    def slow(route):
        state["open"] += 1
        state["calls"] += 1
        state["max"] = max(state["max"], state["open"])
        page.wait_for_timeout(700)
        route.continue_()
        state["open"] -= 1

    page.route("**/preview.pdf", slow)
    ids = _row_ids(page)
    page.locator(f"#b-{ids[0]} [data-act=accept]").click()
    page.wait_for_selector(f'#b-{ids[0]}[data-reviewed="true"]')
    page.locator(f"#b-{ids[1]} [data-act=accept]").click()
    page.wait_for_selector("#rendering", state="visible")
    assert _frame_src(page) == before  # last good one still shown
    page.wait_for_selector("#rendering", state="hidden")
    page.unroute("**/preview.pdf")
    assert state["max"] == 1  # never two renders at once
    assert state["calls"] <= 2  # two quick actions fold into at most 2 renders


def test_preview_failure_keeps_the_last_good_pdf_and_says_so(page, site):
    _fresh(page, site)
    page.wait_for_function("document.getElementById('preview-frame').src.startsWith('blob:')")
    before = _frame_src(page)
    page.route("**/preview.pdf", lambda r: r.fulfill(status=500, body="boom"))
    page.locator("[data-bullet] [data-act=accept]").first.click()
    page.wait_for_selector("#preview-error", state="visible")
    assert _frame_src(page) == before
    assert "last good preview" in page.inner_text("#preview-error")
    page.unroute("**/preview.pdf")


def test_screen_reader_text_version_matches_the_bullets(page, site):
    _fresh(page, site)
    text = page.text_content("#resume-text")
    for t in page.eval_on_selector_all(".bullet-text", "els => els.map(e => e.textContent)"):
        assert t in text
    assert page.get_attribute("#preview-frame", "aria-describedby") == "resume-text"
    box = page.locator("#resume-text").bounding_box()
    assert box["width"] <= 2 and box["height"] <= 2  # visually hidden


def test_preview_text_never_contains_placeholders_and_ui_stays_sans_serif(page, site):
    _fresh(page, site)
    assert "[ADD METRIC]" not in page.content()
    fonts = page.eval_on_selector_all(
        ".pane.right *", "els => els.map(e => getComputedStyle(e).fontFamily)"
    )
    assert fonts and not any("times" in f.lower() or f.lower().endswith("serif") and "sans" not in f.lower() for f in fonts)


# ---- T18: export -----------------------------------------------------------------------------


def test_export_button_is_primary_40px_and_enabled_when_the_page_fits(page, site):
    _fresh(page, site)
    box = page.locator("#export-btn").bounding_box()
    assert round(box["height"]) == 40
    assert "primary" in page.get_attribute("#export-btn", "class")
    assert page.is_enabled("#export-btn")  # flags never disable it


def test_export_runs_directly_when_nothing_needs_confirming(page, site):
    _fresh(page, site)
    # _fresh() restored the pipeline output, which has only warnings (no danger flag)
    calls = []
    page.on("request", lambda r: calls.append((r.method, r.url)) if r.url.endswith("/export") else None)
    page.click("#export-btn")
    page.wait_for_selector(".toast")
    text = page.inner_text(".toast")
    assert "Exported" in text and ".pdf" in text
    assert page.is_hidden("#export-dialog")
    assert len([c for c in calls if c[0] == "POST"]) == 1
    assert "Undo" not in text  # exporting is not an undoable action


def test_export_with_a_danger_flag_asks_then_exports_anyway(page, site):
    _fresh(page, site)
    bid = _row_ids(page)[0]
    row = page.locator(f"#b-{bid}")
    row.locator('[data-act="edit"]').click()
    row.locator("textarea").fill("Invented a Kubernetes platform serving 9,999 users")
    row.locator("[data-editor] >> text=Save").click()
    page.wait_for_function(
        "id => document.querySelector('#b-' + id + ' .bullet-text').textContent.includes('Kubernetes')",
        arg=bid,
    )
    page.click("#export-btn")
    page.wait_for_selector("#export-dialog", state="visible")
    dlg = page.locator("#export-dialog")
    assert page.get_attribute("#export-dialog [role=dialog]", "aria-modal") == "true"
    assert "Kubernetes" in dlg.inner_text()
    assert "Not in source" in dlg.inner_text() or "NOT_IN_SOURCE" in dlg.inner_text()
    assert page.evaluate("document.activeElement.id") == "export-back"
    assert "Exported" not in page.inner_text("#toast-region")  # nothing exported yet
    page.click("#export-anyway")
    page.wait_for_function("document.getElementById('toast-region').textContent.includes('Exported')")
    assert page.is_hidden("#export-dialog")
    assert page.evaluate("document.activeElement.id") == "export-btn"


def test_dialog_traps_focus_and_escape_goes_back(page, site):
    _fresh(page, site)
    bid = _row_ids(page)[0]
    row = page.locator(f"#b-{bid}")
    row.locator('[data-act="edit"]').click()
    row.locator("textarea").fill("Invented a Kubernetes platform serving 9,999 users")
    row.locator("[data-editor] >> text=Save").click()
    page.wait_for_function(
        "id => document.querySelector('#b-' + id + ' .bullet-text').textContent.includes('Kubernetes')",
        arg=bid,
    )
    page.click("#export-btn")
    page.wait_for_selector("#export-dialog", state="visible")
    seen = set()
    for _ in range(4):
        page.keyboard.press("Tab")
        seen.add(page.evaluate("document.activeElement.id"))
    assert seen <= {"export-back", "export-anyway"}
    page.keyboard.press("Control+z")  # no undo behind the dialog
    page.wait_for_timeout(300)
    assert page.locator(f"#b-{bid} .bullet-text").inner_text().count("Kubernetes") == 1
    page.keyboard.press("Escape")
    assert page.is_hidden("#export-dialog")
    assert page.evaluate("document.activeElement.id") == "export-btn"


def test_refused_export_shows_the_message_and_keeps_the_page(page, site):
    _fresh(page, site)
    page.route(
        "**/export",
        lambda r: r.fulfill(
            status=409,
            content_type="application/json",
            body=json.dumps(
                {
                    "status": "refused",
                    "message": "The page overflows, so it cannot be exported.",
                    "check": {"items": [], "draft": False, "overflows": True, "needs_confirmation": False, "file_name": "x.pdf"},
                }
            ),
        ),
    )
    page.click("#export-btn")
    page.wait_for_selector(".toast.error")
    assert "overflows" in page.inner_text(".toast")
    assert page.locator("[data-bullet]").count() > 0
    page.unroute("**/export")


def test_draft_name_is_shown_in_the_dialog_and_toast(page, site):
    _fresh(page, site)

    def fake(route):
        body = json.loads(route.request.post_data or "{}")
        check = {
            "items": [{"kind": "unconfirmed_number", "bullet_id": "x", "code": "UNCONFIRMED_NUMBER",
                       "message": "A number in the source is in [brackets].", "text": "Cut lookups from [15] minutes."}],
            "draft": True, "overflows": False, "needs_confirmation": True, "file_name": "A Name - Resume_DRAFT.pdf",
        }
        if body.get("confirm"):
            out = {"status": "exported", "check": check, "file_name": check["file_name"], "path": "out/A Name - Resume_DRAFT.pdf", "message": ""}
        else:
            out = {"status": "needs_confirmation", "check": check, "message": ""}
        route.fulfill(status=200, content_type="application/json", body=json.dumps(out))

    page.route("**/export", fake)
    page.click("#export-btn")
    page.wait_for_selector("#export-dialog", state="visible")
    assert "_DRAFT.pdf" in page.inner_text("#export-sub")
    assert "Unconfirmed number" in page.inner_text("#export-items") and "[15]" in page.inner_text("#export-items")
    page.click("#export-anyway")
    page.wait_for_selector(".toast")
    assert "A Name - Resume_DRAFT.pdf" in page.inner_text(".toast")
    page.unroute("**/export")


def test_export_button_follows_the_servers_overflow_state_after_an_action(page, site):
    _fresh(page, site)
    assert page.is_enabled("#export-btn")

    def overflow(route):
        resp = route.fetch()
        html = resp.text().replace(
            'id="export-btn">', 'id="export-btn" disabled aria-disabled="true" title="The page overflows">'
        )
        route.fulfill(response=resp, body=html)

    page.route(re.compile(r".*/review/[^/]+$"), overflow)
    page.locator("[data-bullet] [data-act=accept]").first.click()
    page.wait_for_selector("#export-btn:disabled")
    assert page.get_attribute("#export-btn", "aria-disabled") == "true"
    assert "overflows" in page.get_attribute("#export-btn", "title")
    page.unroute(re.compile(r".*/review/[^/]+$"))
    page.click("#undo-btn")  # the next refresh gives the real state back
    page.wait_for_selector("#export-btn:enabled")
    assert page.get_attribute("#export-btn", "title") is None


def test_export_network_failure_shows_an_error_and_keeps_the_page(page, site):
    _fresh(page, site)
    page.route("**/export", lambda r: r.abort())
    page.click("#export-btn")
    page.wait_for_selector(".toast.error")
    assert page.locator("[data-bullet]").count() > 0
    page.unroute("**/export")
    page.click("#export-btn")  # the busy flag was released
    page.wait_for_function("document.getElementById('toast-region').textContent.includes('Exported')")


# ---- T20: keyboard-only pass of the review screen ---------------------------------------------


def test_review_screen_controls_are_reachable_by_tab_with_a_visible_focus_ring(page, site):
    _fresh(page, site)
    page.evaluate("document.activeElement && document.activeElement.blur()")
    seen = set()
    for _ in range(40):
        page.keyboard.press("Tab")
        info = page.evaluate(
            "() => { const e = document.activeElement; const s = getComputedStyle(e);"
            " const r = e.getBoundingClientRect();"
            " return {id: e.id, tag: e.tagName, style: s.outlineStyle, width: parseFloat(s.outlineWidth),"
            " box: s.boxShadow, h: r.height, w: r.width, label: e.getAttribute('aria-label') || e.textContent.trim().slice(0, 30)}; }"
        )
        if info["tag"] in ("BODY", "HTML", "IFRAME"):
            continue
        seen.add(info["id"] or info["label"])
        ring = (info["style"] != "none" and info["width"] >= 2) or info["box"] != "none"
        assert ring, info
    assert {"undo-btn", "export-btn"} & seen or "Export PDF" in seen
    assert any("flagged" in str(x).lower() or x in ("All", "Flagged", "Unreviewed") for x in seen)
