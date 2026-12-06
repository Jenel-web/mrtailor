"""T19: every failure path gives a typed, readable error, keeps the JD and the partial run log,
and never shows a stack trace. Fakes only: no network, no key."""

import json
import time

import pytest
from fastapi.testclient import TestClient

from app.llm import LLMBadResponse, LLMNoKey, LLMUnavailable
from app.main import create_app
from app.profile import PrivacyError, ProfileError
from app.web.errors import describe_error
from tests.jd_sample import JD_TEXT
from tests.test_orchestrator import ScriptedBackend
from tests.test_web_api import PROFILE, make_cfg, make_client, wait_for

SECRET = "SECRET-INTERNAL-DETAIL C:\\Users\\me\\key.txt"


class FailingLLM:
    def __init__(self, exc):
        self.exc = exc

    def generate_json(self, stage, prompt, *a, **kw):
        raise self.exc


def run_with_llm(tmp_path, exc):
    cfg = make_cfg(tmp_path)
    client = TestClient(
        create_app(cfg, check_profile=False, profile=PROFILE, llm_factory=lambda: FailingLLM(exc))
    )
    run_id = client.post("/runs", json={"jd_text": JD_TEXT}).json()["run_id"]
    return cfg, client, run_id, wait_for(client, run_id)


@pytest.mark.parametrize(
    "exc, code, retryable",
    [
        (LLMUnavailable("parse_jd", "timed out after 3 tries", "prompt"), "LLM_UNAVAILABLE", True),
        (LLMNoKey("parse_jd", "no key", "prompt"), "LLM_NO_KEY", False),
        (LLMBadResponse("parse_jd", "bad json", "prompt"), "LLM_BAD_RESPONSE", True),
    ],
)
def test_llm_failures_are_typed_and_keep_the_jd_and_partial_log(tmp_path, exc, code, retryable):
    cfg, _, run_id, p = run_with_llm(tmp_path, exc)
    err = p["error"]
    assert p["status"] == "error" and err["code"] == code
    assert err["stage"] == "parse_jd" and err["retryable"] is retryable
    assert err["jd_text"] == JD_TEXT and err["what_to_do"] and err["message"]
    folder = cfg.paths.runs_dir / run_id
    assert (folder / "jd.txt").read_text(encoding="utf-8") == JD_TEXT
    assert json.loads((folder / "error.json").read_text(encoding="utf-8"))["code"] == code


def test_partial_log_keeps_the_stages_that_finished(tmp_path):
    cfg = make_cfg(tmp_path)
    client = make_client(cfg, ScriptedBackend(fail_stage="rank"))
    run_id = client.post("/runs", json={"jd_text": JD_TEXT}).json()["run_id"]
    wait_for(client, run_id)
    folder = cfg.paths.runs_dir / run_id
    assert (folder / "parsed_jd.json").is_file() and (folder / "error.json").is_file()
    assert not (folder / "run.json").exists()


def test_a_failed_run_is_still_reported_after_a_restart(tmp_path):
    cfg, _, run_id, _ = run_with_llm(tmp_path, LLMUnavailable("rank", "busy", "p"))
    fresh = TestClient(create_app(cfg, check_profile=False, profile=PROFILE))
    p = fresh.get(f"/runs/{run_id}/progress").json()
    assert p["status"] == "error" and p["error"]["code"] == "LLM_UNAVAILABLE"
    assert p["error"]["jd_text"] == JD_TEXT


def test_invalid_profile_is_typed_and_keeps_the_jd(tmp_path):
    cfg = make_cfg(tmp_path)
    paths = cfg.paths.model_copy(update={"profile": tmp_path / "missing-profile.json"})
    cfg = cfg.model_copy(update={"paths": paths})
    client = TestClient(create_app(cfg, check_profile=False, llm_factory=lambda: FailingLLM(None)))
    run_id = client.post("/runs", json={"jd_text": JD_TEXT}).json()["run_id"]
    err = wait_for(client, run_id)["error"]
    assert err["code"] == "PROFILE_INVALID" and err["jd_text"] == JD_TEXT
    assert "Traceback" not in json.dumps(err)


def test_privacy_block_is_typed_and_never_swallowed(tmp_path):
    exc = PrivacyError("rank", "phone number")
    _, _, _, p = run_with_llm(tmp_path, exc)
    assert p["error"]["code"] == "PRIVACY_BLOCKED" and p["error"]["jd_text"] == JD_TEXT


def test_playwright_failure_is_typed(tmp_path, monkeypatch):
    import playwright.sync_api
    from playwright._impl._errors import Error as PlaywrightError

    def boom():
        raise PlaywrightError("Executable doesn't exist at C:\\secret\\chrome.exe")

    monkeypatch.setattr(playwright.sync_api, "sync_playwright", boom)
    cfg = make_cfg(tmp_path)
    client = make_client(cfg)
    run_id = client.post("/runs", json={"jd_text": JD_TEXT}).json()["run_id"]
    err = wait_for(client, run_id)["error"]
    assert err["code"] == "RENDER_FAILED" and err["jd_text"] == JD_TEXT
    assert "secret" not in json.dumps(err) and "playwright install" in err["what_to_do"]


def test_unknown_errors_get_a_generic_message_without_the_exception_text():
    info = describe_error(RuntimeError(SECRET), JD_TEXT, "r1")
    assert info.code == "INTERNAL" and info.jd_text == JD_TEXT
    assert "SECRET" not in json.dumps(info.public())


def test_profile_error_text_is_kept_because_it_names_the_field():
    info = describe_error(ProfileError("profile.json", "basics.name"), JD_TEXT)
    assert info.code == "PROFILE_INVALID" and "basics.name" in info.message


def test_unexpected_server_errors_return_json_without_a_traceback(tmp_path):
    cfg = make_cfg(tmp_path)
    app = create_app(cfg, check_profile=False, profile=PROFILE)

    def boom(run_id):
        raise RuntimeError(SECRET)

    app.state.service.preview = boom
    client = TestClient(app, raise_server_exceptions=False)
    r = client.get("/runs/20260101-000000/preview.pdf")
    assert r.status_code == 500 and r.json()["code"] == "INTERNAL"
    assert "SECRET" not in r.text and "Traceback" not in r.text


def test_a_recorded_run_is_far_under_the_60_second_goal(tmp_path):
    client = make_client(make_cfg(tmp_path))
    start = time.time()
    run_id = client.post("/runs", json={"jd_text": JD_TEXT}).json()["run_id"]
    assert wait_for(client, run_id)["status"] == "done"
    assert time.time() - start < 30
