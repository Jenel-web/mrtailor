"""Glue between the HTTP routes and the pipeline and review services (T12).

Runs the pipeline in a background thread with progress and cancel, keeps one `ReviewSession` per
run (loading it from the run folder after a restart), and serializes preview renders. It adds no
resume logic of its own: every decision is made by `run_pipeline`, `ReviewSession` or the export.
"""

from __future__ import annotations

import json
import re
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any

from app.config import Config
from app.llm import LLMClient
from app.models import Profile
from app.pipeline.orchestrator import STEP_NAMES, PipelineCancelled, run_pipeline
from app.review import ReviewSession
from app.runs import RUN_FILE, RunStore
from app.web.errors import ERROR_FILE, describe_error

__all__ = ["RunNotFound", "RunNotReady", "RunService"]

_RUN_ID = re.compile(r"^\d{8}-\d{6}(-\d+)?$")
TARGET_FILE = "target.txt"


class RunNotFound(LookupError):
    """No run with this id (or the id is not a run id at all)."""


class RunNotReady(RuntimeError):
    """The run has not produced a resume (still running, failed or cancelled)."""


class _PreparedStore(RunStore):
    """A run folder made up front so the caller knows the run id before the pipeline starts.
    `run_pipeline` calls `create()`, which here hands back that same folder."""

    def __init__(self, runs_dir: Any):
        super().__init__(runs_dir)
        self._prepared = super().create()

    def create(self) -> str:
        return self._prepared


@dataclass
class _Run:
    run_id: str
    status: str = "running"  # running | done | error | cancelled
    step_index: int = 0
    error: dict[str, str] | None = None
    cancel: threading.Event = field(default_factory=threading.Event)


@dataclass
class _Preview:
    guard: threading.Lock = field(default_factory=threading.Lock)
    render_lock: threading.Lock = field(default_factory=threading.Lock)
    ticket: int = 0
    last_good: bytes | None = None


class RunService:
    def __init__(
        self,
        cfg: Config,
        profile_provider: Callable[[], Profile],
        llm_factory: Callable[[], Any] | None = None,
    ):
        self._cfg = cfg
        self._profile = profile_provider
        self._llm_factory = llm_factory or (lambda: LLMClient(cfg))
        self._lock = threading.Lock()
        self._runs: dict[str, _Run] = {}
        self._sessions: dict[str, tuple[ReviewSession, threading.RLock]] = {}
        self._previews: dict[str, _Preview] = {}

    # ---- runs ------------------------------------------------------------------------

    def start(self, jd_text: str, target: str = "") -> str:
        """Start a run in the background and return its id. Raises ValueError for bad input."""
        if not jd_text or not jd_text.strip():
            raise ValueError("The job description is empty. Paste the text of the posting.")
        if len(jd_text) > self._cfg.web.max_jd_chars:
            raise ValueError(
                f"The job description is longer than {self._cfg.web.max_jd_chars} characters. "
                "Paste only the role, responsibilities and requirements."
            )
        store = _PreparedStore(self._cfg.paths.runs_dir)
        run_id = store.create()
        if target.strip():
            store.save(TARGET_FILE, target.strip())
        run = _Run(run_id=run_id)
        with self._lock:
            self._runs[run_id] = run
        threading.Thread(
            target=self._work, args=(run, jd_text, store), name=f"run-{run_id}", daemon=True
        ).start()
        return run_id

    def _work(self, run: _Run, jd_text: str, store: RunStore) -> None:
        def on_step(name: str) -> None:
            run.step_index = STEP_NAMES.index(name)

        try:
            run_pipeline(
                jd_text,
                self._profile(),
                self._llm_factory(),
                self._cfg,
                on_step=on_step,
                cancel=run.cancel.is_set,
                store=store,
            )
            run.status = "done"
        except PipelineCancelled:
            run.status = "cancelled"
        except Exception as exc:  # noqa: BLE001  every failure becomes a typed error; the JD is kept
            info = describe_error(exc, jd_text, run.run_id)
            try:
                store.save(ERROR_FILE, info.public())  # beside the partial run log
            except OSError:
                pass
            run.error = info.public()
            run.status = "error"

    def _run(self, run_id: str) -> _Run:
        if not _RUN_ID.match(run_id):
            raise RunNotFound(run_id)
        with self._lock:
            run = self._runs.get(run_id)
            if run is None:
                # A run from an earlier server start: finished if its run.json is on disk.
                folder = self._cfg.paths.runs_dir / run_id
                if (folder / RUN_FILE).is_file():
                    run = self._runs[run_id] = _Run(run_id=run_id, status="done")
                    run.step_index = len(STEP_NAMES)
                elif (folder / ERROR_FILE).is_file():
                    try:
                        err = json.loads((folder / ERROR_FILE).read_text(encoding="utf-8"))
                    except (OSError, ValueError):
                        raise RunNotFound(run_id) from None
                    run = self._runs[run_id] = _Run(run_id=run_id, status="error", error=err)
                else:
                    raise RunNotFound(run_id)
            return run

    def progress(self, run_id: str) -> dict[str, Any]:
        run = self._run(run_id)
        done = run.status == "done"
        steps = []
        for i, name in enumerate(STEP_NAMES):
            if done or i < run.step_index:
                state = "done"
            elif i == run.step_index and run.status == "running":
                state = "now"
            else:
                state = "todo"
            steps.append({"name": name, "state": state})
        return {
            "run_id": run_id,
            "status": run.status,
            "step": None if done else STEP_NAMES[min(run.step_index, len(STEP_NAMES) - 1)],
            "step_index": run.step_index,
            "steps": steps,
            "error": run.error,
        }

    def cancel(self, run_id: str) -> dict[str, Any]:
        """Ask a running run to stop before its next step. A finished run is left as it is."""
        run = self._run(run_id)
        if run.status == "running":
            run.cancel.set()
        return self.progress(run_id)

    def target(self, run_id: str) -> str:
        path = self._cfg.paths.runs_dir / run_id / TARGET_FILE
        return path.read_text(encoding="utf-8") if path.is_file() else ""

    # ---- review ----------------------------------------------------------------------

    @contextmanager
    def locked(self, run_id: str) -> Iterator[ReviewSession]:
        """The run's review session, held exclusively while the caller works with it."""
        run = self._run(run_id)
        if run.status != "done":
            raise RunNotReady(f"Run {run_id} is {run.status}; there is no resume to review.")
        with self._lock:
            entry = self._sessions.get(run_id)
            if entry is None:
                result = RunStore(self._cfg.paths.runs_dir).load(run_id)
                session = ReviewSession.from_run(result, self._profile(), self._cfg)
                entry = self._sessions[run_id] = (session, threading.RLock())
        session, lock = entry
        with lock:
            yield session

    # ---- preview ---------------------------------------------------------------------

    def preview(self, run_id: str) -> tuple[bytes, bool]:
        """The current page as PDF bytes and whether they are stale.

        Renders are serialized per run. A request waits `web.preview_debounce_seconds`; if a
        newer request for the run arrived meanwhile, or a render is already running, the last good
        render is returned (stale=True) instead of starting another."""
        self._run(run_id)
        with self._lock:
            pv = self._previews.setdefault(run_id, _Preview())
        with pv.guard:
            pv.ticket += 1
            mine = pv.ticket
        time.sleep(self._cfg.web.preview_debounce_seconds)
        with pv.guard:
            superseded = pv.ticket != mine
            last = pv.last_good
        if superseded and last is not None:
            return last, True
        if not pv.render_lock.acquire(blocking=False):
            if last is not None:
                return last, True
            pv.render_lock.acquire()
        try:
            with self.locked(run_id) as session:
                pdf = session.preview().pdf
            with pv.guard:
                pv.last_good = pdf
            return pdf, False
        finally:
            pv.render_lock.release()
