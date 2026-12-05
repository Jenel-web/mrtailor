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
