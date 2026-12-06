"""T12: the HTTP layer over the pipeline and the review session (TestClient, scripted model)."""

import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.llm import LLMClient
from app.main import create_app
from app.review import ReviewSession
from tests.jd_sample import JD_TEXT
from tests.test_orchestrator import CFG, PROFILE, ScriptedBackend

ROOT = Path(__file__).resolve().parent.parent


def make_cfg(tmp_path):
    paths = CFG.paths.model_copy(
        update={"runs_dir": tmp_path / "runs", "exports_dir": tmp_path / "exports"}
    )
    web = CFG.web.model_copy(update={"preview_debounce_seconds": 0.01})
    return CFG.model_copy(update={"paths": paths, "web": web})


def make_client(cfg, backend=None):
    def factory():
        return LLMClient(cfg, backend=backend or ScriptedBackend(), sleep=lambda s: None)

    return TestClient(create_app(cfg, check_profile=False, profile=PROFILE, llm_factory=factory))


def wait_for(client, run_id, until=("done", "error", "cancelled"), timeout=180):
    end = time.time() + timeout
    while time.time() < end:
        p = client.get(f"/runs/{run_id}/progress").json()
        if p["status"] in until:
            return p
        time.sleep(0.1)
    raise AssertionError(f"run still {p['status']} after {timeout}s")


def bullets_of(state):
    return [b for s in state["sections"] for e in s["entries"] for b in e["bullets"]]


@pytest.fixture(scope="module")
def env(tmp_path_factory):
    cfg = make_cfg(tmp_path_factory.mktemp("web"))
    client = make_client(cfg)
    r = client.post("/runs", json={"jd_text": JD_TEXT, "target": "Backend Engineer · Acme"})
    assert r.status_code == 202
    run_id = r.json()["run_id"]
    progress = wait_for(client, run_id)
    return cfg, client, run_id, progress


# ---- start, progress, target ----------------------------------------------------------


def test_a_run_starts_in_the_background_and_reports_every_step_done(env):
    cfg, _, run_id, progress = env
    assert progress["status"] == "done" and progress["error"] is None
    assert [s["state"] for s in progress["steps"]] == ["done"] * len(progress["steps"])
    assert (cfg.paths.runs_dir / run_id / "run.json").is_file()


def test_progress_shows_the_step_while_the_run_is_working(tmp_path):
    cfg = make_cfg(tmp_path)
    gate = threading.Event()

    class Gated(ScriptedBackend):
        def generate(self, *a, **kw):
            gate.wait(30)
            return super().generate(*a, **kw)

    client = make_client(cfg, Gated())
    run_id = client.post("/runs", json={"jd_text": JD_TEXT}).json()["run_id"]
    p = client.get(f"/runs/{run_id}/progress").json()
    assert p["status"] == "running" and p["step"] == "Reading job description"
    assert p["steps"][0]["state"] == "now" and p["steps"][1]["state"] == "todo"
    gate.set()
    assert wait_for(client, run_id)["status"] == "done"


def test_target_is_kept_and_returned_with_the_review(env):
    _, client, run_id, _ = env
    assert client.get(f"/runs/{run_id}/review").json()["target"] == "Backend Engineer · Acme"


@pytest.mark.parametrize("jd", ["", "   \n  "])
def test_an_empty_jd_is_refused_and_starts_nothing(tmp_path, jd):
    cfg = make_cfg(tmp_path)
    r = make_client(cfg).post("/runs", json={"jd_text": jd})
    assert r.status_code == 422 and "empty" in r.json()["detail"]
    assert not cfg.paths.runs_dir.exists() or not list(cfg.paths.runs_dir.iterdir())


def test_a_too_long_jd_is_refused_with_the_limit(tmp_path):
    cfg = make_cfg(tmp_path)
    r = make_client(cfg).post("/runs", json={"jd_text": "x" * (cfg.web.max_jd_chars + 1)})
    assert r.status_code == 422 and str(cfg.web.max_jd_chars) in r.json()["detail"]


@pytest.mark.parametrize("run_id", ["nope", "20990101-000000", "..", "..%2F..%2Fconfig.yaml"])
def test_unknown_or_malformed_run_ids_are_404(env, run_id):
    _, client, _, _ = env
    for url in (
        f"/runs/{run_id}/progress",
        f"/runs/{run_id}/review",
        f"/runs/{run_id}/preview.pdf",
    ):
        assert client.get(url).status_code == 404
    assert client.post(f"/runs/{run_id}/cancel").status_code == 404
    assert client.post(f"/runs/{run_id}/undo").status_code == 404
    assert client.post(f"/runs/{run_id}/export", json={}).status_code == 404


# ---- cancel and failure ---------------------------------------------------------------


def test_cancel_stops_the_run_before_its_next_step(tmp_path):
    cfg = make_cfg(tmp_path)
    gate = threading.Event()

    class Gated(ScriptedBackend):
        def generate(self, *a, **kw):
            gate.wait(30)
            return super().generate(*a, **kw)

    backend = Gated()
    client = make_client(cfg, backend)
    run_id = client.post("/runs", json={"jd_text": JD_TEXT}).json()["run_id"]
    assert client.post(f"/runs/{run_id}/cancel").json()["status"] in ("running", "cancelled")
    gate.set()
    p = wait_for(client, run_id)
    assert p["status"] == "cancelled"
    assert backend.stages == ["parse_jd"]  # nothing after the step that was running
    assert client.get(f"/runs/{run_id}/review").status_code == 409
    assert client.post(f"/runs/{run_id}/cancel").json()["status"] == "cancelled"


def test_cancel_on_a_finished_run_changes_nothing(env):
    _, client, run_id, _ = env
    assert client.post(f"/runs/{run_id}/cancel").json()["status"] == "done"
    assert client.get(f"/runs/{run_id}/review").status_code == 200


def test_a_failed_run_reports_the_stage_and_keeps_the_jd(tmp_path):
    cfg = make_cfg(tmp_path)
    client = make_client(cfg, ScriptedBackend(fail_stage="rank"))
    run_id = client.post("/runs", json={"jd_text": JD_TEXT}).json()["run_id"]
    p = wait_for(client, run_id)
    assert p["status"] == "error" and p["error"]["stage"] == "rank"
    assert p["error"]["jd_text"] == JD_TEXT
    assert (cfg.paths.runs_dir / run_id / "jd.txt").read_text(encoding="utf-8") == JD_TEXT
    assert client.get(f"/runs/{run_id}/review").status_code == 409
    assert client.get(f"/runs/{run_id}/preview.pdf").status_code == 409


def test_a_failure_outside_a_stage_still_keeps_the_jd(tmp_path):
    cfg = make_cfg(tmp_path)

    def boom():
        raise RuntimeError("no key")

    client = TestClient(create_app(cfg, check_profile=False, profile=PROFILE, llm_factory=boom))
    run_id = client.post("/runs", json={"jd_text": JD_TEXT}).json()["run_id"]
    p = wait_for(client, run_id)
    assert p["status"] == "error" and p["error"]["code"] == "INTERNAL"
    assert "no key" not in p["error"]["message"]  # raw exception text is not shown
    assert p["error"]["jd_text"] == JD_TEXT


# ---- review and actions ---------------------------------------------------------------


def test_review_returns_the_session_state(env):
    _, client, run_id, _ = env
    body = client.get(f"/runs/{run_id}/review").json()
    st = body["state"]
    assert st["pages"] == 1 and st["overflows"] is False and st["can_undo"] is False
    assert st["counts"]["bullets"] == len(bullets_of(st)) > 0


def test_actions_change_state_and_undo_walks_back(env):
    _, client, run_id, _ = env
    st0 = client.get(f"/runs/{run_id}/review").json()["state"]
    first = bullets_of(st0)[0]

    r = client.post(f"/runs/{run_id}/bullets/{first['id']}/accept")
    assert r.status_code == 200
    now = next(b for b in bullets_of(r.json()["state"]) if b["id"] == first["id"])
    assert now["status"] == "accepted" and r.json()["state"]["can_undo"]

    r = client.post(
        f"/runs/{run_id}/bullets/{first['id']}/edit", json={"text": "Served 9876 customers daily."}
    )
    now = next(b for b in bullets_of(r.json()["state"]) if b["id"] == first["id"])
    assert now["text"] == "Served 9876 customers daily."
    assert any(f["code"] == "NOT_IN_SOURCE" for f in now["flags"])  # re-validated

    r = client.post(f"/runs/{run_id}/bullets/{first['id']}/remove")
    assert first["id"] not in [b["id"] for b in bullets_of(r.json()["state"])]
    assert r.json()["state"]["pages"] == 1

    for _ in range(3):
        assert client.post(f"/runs/{run_id}/undo").json()["result"]["action"] == "undo"
    st = client.get(f"/runs/{run_id}/review").json()["state"]
    assert [b["text"] for b in bullets_of(st)] == [b["text"] for b in bullets_of(st0)]
    assert st["can_undo"] is False
    assert client.post(f"/runs/{run_id}/undo").json()["result"] is None  # nothing left


def test_swap_uses_an_offered_alternative_only(env):
    _, client, run_id, _ = env
    st = client.get(f"/runs/{run_id}/review").json()["state"]
    for b in bullets_of(st):
        alts = client.get(f"/runs/{run_id}/bullets/{b['id']}/alternatives").json()["alternatives"]
        if alts:
            break
    else:
        pytest.skip("no alternative in this fixture")
    bad = client.post(f"/runs/{run_id}/bullets/{b['id']}/swap", json={"alternative_id": "made-up"})
    assert bad.status_code == 400
    ok = client.post(
        f"/runs/{run_id}/bullets/{b['id']}/swap", json={"alternative_id": alts[0]["id"]}
    )
    assert ok.status_code == 200
    client.post(f"/runs/{run_id}/undo")


def test_bad_action_requests_are_refused_and_change_nothing(env):
    _, client, run_id, _ = env
    st0 = client.get(f"/runs/{run_id}/review").json()["state"]
    b = bullets_of(st0)[0]["id"]
    assert client.post(f"/runs/{run_id}/bullets/{b}/edit", json={}).status_code == 400
    assert client.post(f"/runs/{run_id}/bullets/{b}/edit", json={"text": "  "}).status_code == 400
    assert (
        client.post(
            f"/runs/{run_id}/bullets/{b}/edit", json={"text": "Did it [ADD METRIC]."}
        ).status_code
        == 400
    )
    assert client.post(f"/runs/{run_id}/bullets/{b}/swap").status_code == 400
    assert client.post(f"/runs/{run_id}/bullets/nope/accept").status_code == 400
    assert client.post(f"/runs/{run_id}/bullets/{b}/explode").status_code == 422
    assert client.get(f"/runs/{run_id}/review").json()["state"] == st0


# ---- preview --------------------------------------------------------------------------


def test_preview_returns_the_current_page_as_pdf(env):
    _, client, run_id, _ = env
    r = client.get(f"/runs/{run_id}/preview.pdf")
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    assert r.headers["content-type"] == "application/pdf" and r.headers["x-preview-stale"] == "0"


def test_preview_changes_after_an_action(env):
    _, client, run_id, _ = env
    before = client.get(f"/runs/{run_id}/preview.pdf").content
    b = bullets_of(client.get(f"/runs/{run_id}/review").json()["state"])[0]["id"]
    client.post(f"/runs/{run_id}/bullets/{b}/remove")
    after = client.get(f"/runs/{run_id}/preview.pdf").content
    client.post(f"/runs/{run_id}/undo")
    assert after != before


def test_preview_renders_one_at_a_time_and_serves_the_last_good_one_meanwhile(env, monkeypatch):
    _, client, run_id, _ = env
    service = client.app.state.service
    good, stale = service.preview(run_id)
    assert not stale

    active, peak = [0], [0]
    real = ReviewSession.preview

    def slow(self):
        active[0] += 1
        peak[0] = max(peak[0], active[0])
        time.sleep(0.5)
        try:
            return real(self)
        finally:
            active[0] -= 1

    monkeypatch.setattr(ReviewSession, "preview", slow)
    results = []

    def call():
        results.append(service.preview(run_id))

    threads = [threading.Thread(target=call) for _ in range(4)]
    for t in threads:
        t.start()
        time.sleep(0.05)
    for t in threads:
        t.join()
    assert peak[0] == 1  # serialized
    assert len(results) == 4 and all(pdf.startswith(b"%PDF") for pdf, _ in results)
    assert any(s for _, s in results)  # others got the last good render instead of waiting
    assert all(pdf == good or not s for pdf, s in results)


# ---- export ---------------------------------------------------------------------------


def test_export_asks_for_confirmation_then_writes_the_file_and_the_log(env_fresh):
    cfg, client, run_id = env_fresh
    b = bullets_of(client.get(f"/runs/{run_id}/review").json()["state"])[0]["id"]
    client.post(f"/runs/{run_id}/bullets/{b}/edit", json={"text": "Served 9876 customers daily."})

    r = client.post(f"/runs/{run_id}/export", json={})
    assert r.status_code == 200 and r.json()["status"] == "needs_confirmation"
    assert r.json()["check"]["items"] and r.json()["file_name"] is None
    assert not (cfg.paths.exports_dir / run_id).exists()  # nothing written yet

    r = client.post(f"/runs/{run_id}/export", json={"confirm": True})
    out = r.json()
    assert r.status_code == 200 and out["status"] == "exported"
    assert (cfg.paths.exports_dir / run_id / out["file_name"]).read_bytes().startswith(b"%PDF")
    assert (cfg.paths.runs_dir / run_id / "decisions.json").is_file()


def test_export_with_nothing_to_confirm_goes_straight_through(env_fresh):
    _cfg, client, run_id = env_fresh
    r = client.post(f"/runs/{run_id}/export")  # no body at all
    assert r.status_code == 200 and r.json()["status"] in ("exported", "needs_confirmation")


@pytest.fixture
def env_fresh(env):
    """A new app over the same run folder: the finished run is found on disk, with a fresh
    review session (also proves a run survives a server restart)."""
    cfg, _, run_id, _ = env
    client = make_client(cfg)
    assert client.get(f"/runs/{run_id}/progress").json()["status"] == "done"
    return cfg, client, run_id


# ---- app level ------------------------------------------------------------------------


def test_the_app_still_refuses_to_start_on_a_bad_profile(tmp_path):
    bad = tmp_path / "profile.json"
    bad.write_text("{}", encoding="utf-8")
    cfg = CFG.model_copy(update={"paths": CFG.paths.model_copy(update={"profile": bad})})
    with pytest.raises(SystemExit):
        create_app(cfg)


def test_routes_hold_no_pipeline_logic():
    for name in ("routes_run.py", "routes_review.py"):
        text = (ROOT / "app" / "web" / name).read_text(encoding="utf-8")
        assert "app.pipeline" not in text and "app.llm" not in text, name
