"""T14: the input screen, driven in real Chromium against a live server with a scripted model."""

import json
import re
import socket
import threading
import time
from pathlib import Path

import pytest
import uvicorn
from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright

from app.config import load_config
from app.llm import LLMClient
from app.main import create_app
from tests.jd_sample import JD_TEXT
from tests.test_orchestrator import PROFILE, ScriptedBackend
from tests.test_web_api import make_cfg


class Gated(ScriptedBackend):
    """Holds every model call until the test opens the gate, so the running state can be seen."""

    def __init__(self, gate, fail_stage=None, only_rank=False):
        super().__init__(fail_stage)
        self.gate = gate
        self.only_rank = only_rank  # hold only the second step (rank), let the first through

    def generate(self, model, prompt, *a, **kw):
        if not self.only_rank or prompt.startswith("You rank a candidate"):
            self.gate.wait(60)
        return super().generate(model, prompt, *a, **kw)


class Server:
    def __init__(self, tmp_path, backend=None, max_jd_chars=None):
        cfg = make_cfg(tmp_path)
        if max_jd_chars:
            cfg = cfg.model_copy(
                update={"web": cfg.web.model_copy(update={"max_jd_chars": max_jd_chars})}
            )
        self.cfg = cfg

        def factory():
            return LLMClient(cfg, backend=backend or ScriptedBackend(), sleep=lambda s: None)

        app = create_app(cfg, check_profile=False, profile=PROFILE, llm_factory=factory)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.server = uvicorn.Server(
            uvicorn.Config(app, host="127.0.0.1", port=self.port, log_level="error")
        )
        self.thread = threading.Thread(target=self.server.run, daemon=True)
        self.thread.start()
        end = time.time() + 10
        while not self.server.started and time.time() < end:
            time.sleep(0.05)

    @property
    def url(self):
        return f"http://127.0.0.1:{self.port}"

    def stop(self):
        self.server.should_exit = True
        self.thread.join(5)

    def run_folders(self):
        d = self.cfg.paths.runs_dir
        return list(d.iterdir()) if d.exists() else []


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


@pytest.fixture
def page(browser):
    pg = browser.new_page(viewport={"width": 1280, "height": 900})
    pg.set_default_timeout(60000)
    yield pg
    pg.close()


@pytest.fixture
def serve(tmp_path):
    servers = []

    def make(**kw):
        s = Server(tmp_path, **kw)
        servers.append(s)
        return s

    yield make
    for s in servers:
        s.stop()


# ---- the page itself (no browser) -----------------------------------------------------


def test_the_input_page_has_the_specified_pieces():
    html = TestClient(create_app(check_profile=False)).get("/").text
    for needle in (
        'id="jd"',
        'class="field-control jd"',
        'id="role"',
        "Target role / company",
        "Tailor resume",
        "Ctrl+Enter",
        "Reading job description",
        "Selecting entries",
        "Rewriting bullets",
        "Rendering PDF",
        ">Cancel<",
        "Plain text only",
        "Paste a job description.",
    ):
        assert needle in html, needle
    assert f'data-poll-ms="{load_config().web.progress_poll_ms}"' in html  # from config.yaml
    assert "700" not in Path("app/static/input.js").read_text(encoding="utf-8")
    assert html.count("btn primary") == 1  # one primary action
    assert "<meter" not in html and "serif" not in html.replace("sans-serif", "")
    assert not re.search(r'(?:src|href)="https?://', html)


def test_the_jd_textarea_uses_the_16_24_type_and_the_column_is_720px():
    css = Path("app/static/app.css").read_text(encoding="utf-8")
    assert re.search(r"textarea\.field-control\.jd \{ font: 400 16px/24px", css)
    assert "max-width: var(--column-max)" in css


# ---- in the browser -------------------------------------------------------------------


def test_empty_state_shows_the_example_and_the_count_follows_typing(page, serve):
    srv = serve()
    page.goto(srv.url)
    expect(page.locator("#jd-help")).to_contain_text("Example: paste")
    expect(page.locator("#progress")).to_be_hidden()
    expect(page.locator("#cancel")).to_be_hidden()
    expect(page.locator("#banner")).to_be_hidden()
    page.fill("#jd", "x" * 1204)
    expect(page.locator("#jd-help")).to_have_text("1,204 characters")
    box = page.locator("main.column").bounding_box()
    assert box["width"] <= 720 + 1
    assert page.evaluate("getComputedStyle(document.getElementById('jd')).fontSize") == "16px"


def test_submitting_nothing_shows_a_field_error_and_starts_no_run(page, serve):
    srv = serve()
    page.goto(srv.url)
    page.click("#submit")
    expect(page.locator("#jd-error")).to_be_visible()
    expect(page.locator("#jd-error")).to_contain_text("empty")
    assert page.get_attribute("#jd", "aria-invalid") == "true"
    assert page.evaluate("document.activeElement.id") == "jd"
    page.fill("#jd", "   \n ")
    page.keyboard.press("Control+Enter")
    expect(page.locator("#jd-error")).to_be_visible()
    assert srv.run_folders() == []
    page.fill("#jd", "now text")
    expect(page.locator("#jd-error")).to_be_hidden()


def test_ctrl_enter_runs_the_pipeline_shows_steps_then_opens_the_review(page, serve):
    gate = threading.Event()
    srv = serve(backend=Gated(gate))
    page.goto(srv.url)
    page.fill("#jd", JD_TEXT)
    page.fill("#role", "Backend Engineer · Acme")
    page.press("#jd", "Control+Enter")

    expect(page.locator("#progress")).to_be_visible()
    expect(page.locator("#steps li")).to_have_count(4)
    expect(page.locator("#steps li.now")).to_contain_text("Reading job description")
    expect(page.locator("#cancel")).to_be_visible()
    expect(page.locator("#submit")).to_be_hidden()
    assert page.is_disabled("#jd") and page.is_disabled("#role")
    assert page.locator("#steps li.done").count() == 0

    gate.set()
    page.wait_for_url(re.compile(r"/review/\d{8}-\d{6}"))
    run_id = page.url.rsplit("/", 1)[1]
    assert (srv.cfg.paths.runs_dir / run_id / "run.json").is_file()
    assert (srv.cfg.paths.runs_dir / run_id / "target.txt").read_text(
        encoding="utf-8"
    ) == "Backend Engineer · Acme"
    assert (
        page.url == f"{srv.url}/review/{run_id}"
    )  # the review screen is T15's, only the URL is T14's


def test_the_steps_tick_off_in_order(page, serve):
    gate = threading.Event()
    srv = serve(backend=Gated(gate, only_rank=True))
    page.goto(srv.url)
    page.fill("#jd", JD_TEXT)
    page.click("#submit")
    # parse_jd is through, rank is held: step 1 done, step 2 in progress, the rest waiting
    expect(page.locator("#steps li.now")).to_contain_text("Selecting entries")
    expect(page.locator("#steps li").nth(0)).to_have_class("done")
    assert "✔" in page.locator("#steps li").nth(0).inner_text()  # icon, not colour alone
    assert "in progress" in page.locator("#steps li.now").inner_text()
    expect(page.locator("#steps li.todo")).to_have_count(2)
    gate.set()
    page.wait_for_url(re.compile(r"/review/"))


def test_a_failed_run_shows_a_banner_and_keeps_the_text(page, serve):
    srv = serve(backend=ScriptedBackend(fail_stage="rank"))
    page.goto(srv.url)
    page.fill("#jd", JD_TEXT)
    page.fill("#role", "Acme")
    page.click("#submit")
    expect(page.locator("#banner")).to_be_visible()
    expect(page.locator("#banner-title")).to_contain_text("language-model")
    expect(page.locator("#banner-help")).to_contain_text("still here")
    assert page.input_value("#jd") == JD_TEXT and page.input_value("#role") == "Acme"
    assert page.is_enabled("#jd") and page.is_visible("#submit") and page.is_hidden("#cancel")
    assert page.url.rstrip("/") == srv.url


def test_cancel_stops_the_run_and_keeps_the_text(page, serve):
    gate = threading.Event()
    srv = serve(backend=Gated(gate))
    page.goto(srv.url)
    page.fill("#jd", JD_TEXT)
    page.click("#submit")
    expect(page.locator("#cancel")).to_be_visible()
    page.click("#cancel")
    expect(page.locator("#cancel")).to_have_text("Cancelling…")
    assert page.is_disabled("#cancel")
    gate.set()
    expect(page.locator("#banner")).to_contain_text("Run cancelled")
    assert page.input_value("#jd") == JD_TEXT
    assert page.is_visible("#submit") and page.is_hidden("#progress")
    page.click("#submit")  # and it can be run again
    expect(page.locator("#progress")).to_be_visible()


def test_a_refused_jd_shows_the_servers_reason(page, serve):
    srv = serve(max_jd_chars=50)
    page.goto(srv.url)
    page.fill("#jd", "y" * 80)
    page.click("#submit")
    expect(page.locator("#banner-title")).to_contain_text("longer than 50")
    assert page.input_value("#jd") == "y" * 80 and page.is_enabled("#jd")
    assert srv.run_folders() == []


def test_the_focus_ring_is_visible_on_the_controls(page, serve):
    srv = serve()
    page.goto(srv.url)
    page.keyboard.press("Tab")
    for _ in range(3):  # the textarea, the role field and the Tailor resume button
        outline = page.evaluate(
            "(() => { const s = getComputedStyle(document.activeElement); return s.outlineStyle + ' ' + s.outlineWidth; })()"
        )
        assert outline.startswith("solid 2px"), outline
        page.keyboard.press("Tab")


# ---- T20: every backend error code reaches the banner, the JD stays, and focus is visible --------


@pytest.mark.parametrize(
    "error, title, todo",
    [
        ({"code": "LLM_NO_KEY", "message": "No Gemini API key is set.", "what_to_do": "Put GEMINI_API_KEY in .env."}, "No Gemini API key", "GEMINI_API_KEY"),
        ({"code": "LLM_UNAVAILABLE", "message": "Gemini did not answer in time.", "what_to_do": "Wait a minute and press Generate again."}, "did not answer", "Wait a minute"),
        ({"code": "PROFILE_INVALID", "message": "Your profile could not be used: basics.name", "what_to_do": "Fix that field."}, "basics.name", "Fix that field"),
        ({"code": "PRIVACY_BLOCKED", "message": "A contact detail was found, so nothing was sent.", "what_to_do": "Remove it."}, "nothing was sent", "Remove it"),
        ({"code": "RENDER_FAILED", "message": "Chromium failed.", "what_to_do": "Run playwright install chromium."}, "Chromium", "playwright install"),
        ({"code": "INTERNAL", "message": "Something unexpected went wrong.", "what_to_do": "Try again."}, "unexpected", "Try again"),
    ],
)
def test_each_error_code_shows_what_failed_and_what_to_do(page, serve, error, title, todo):
    srv = serve()
    page.route(
        "**/runs/*/progress",
        lambda r: r.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(
                {"run_id": "x", "status": "error", "steps": [{"name": n, "state": "todo"} for n in range(5)],
                 "error": {**error, "stage": "rank", "retryable": True, "jd_text": JD_TEXT, "run_id": "x"}}
            ),
        ),
    )
    page.goto(srv.url)
    page.fill("#jd", JD_TEXT)
    page.fill("#role", "Acme")
    page.click("#submit")
    expect(page.locator("#banner")).to_be_visible()
    expect(page.locator("#banner-title")).to_contain_text(title)
    expect(page.locator("#banner-help")).to_contain_text(todo)
    expect(page.locator("#banner .ic")).to_be_visible()  # icon plus text, not colour alone
    assert page.input_value("#jd") == JD_TEXT and page.input_value("#role") == "Acme"


def test_a_server_error_on_start_shows_its_what_to_do_and_keeps_the_text(page, serve):
    srv = serve()
    page.route(
        "**/runs",
        lambda r: r.fulfill(
            status=500,
            content_type="application/json",
            body='{"detail": "Something unexpected went wrong.", "code": "INTERNAL", "what_to_do": "Try again later."}',
        )
        if r.request.method == "POST"
        else r.continue_(),
    )
    page.goto(srv.url)
    page.fill("#jd", JD_TEXT)
    page.click("#submit")
    expect(page.locator("#banner-title")).to_contain_text("unexpected")
    expect(page.locator("#banner-help")).to_contain_text("Try again later")
    assert page.input_value("#jd") == JD_TEXT


def test_the_input_screen_works_by_keyboard_with_a_visible_focus_ring(page, serve):
    srv = serve()
    page.goto(srv.url)
    seen = []
    for _ in range(6):
        page.keyboard.press("Tab")
        info = page.evaluate(
            "() => { const e = document.activeElement; const s = getComputedStyle(e);"
            " return {id: e.id, tag: e.tagName, style: s.outlineStyle, width: parseFloat(s.outlineWidth)}; }"
        )
        if info["tag"] in ("BODY", "HTML"):
            continue
        seen.append(info["id"])
        assert info["style"] != "none" and info["width"] >= 2, info
    assert "jd" in seen and "role" in seen and "submit" in seen
    page.focus("#jd")
    page.fill("#jd", JD_TEXT)
    page.keyboard.press("Control+Enter")  # starts the run without the mouse
    page.wait_for_url(re.compile(r"/review/"), timeout=120000)
