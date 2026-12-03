"""Rebuilds the HAND-WRITTEN rewrite and summary recordings for the fictional sample profile.

parse_jd and rank replies stay the real Gemini ones in tests/recorded/. Rewrite and summary replies
are built by the scripted backend in tests/test_orchestrator.py (one bullet per fact; a summary
that repeats the first entry's title). Run it after any change to the rewrite or summary prompt or
schema (a changed prompt changes the recording hash):

    python -m tests.make_recordings

Real Gemini replies replace these with `python -m app.cli run <jd> --profile fixtures/profile.sample.json --record`.
"""

import json
from pathlib import Path

from app.config import load_config
from app.llm import LLMClient, RecordedLLM, RecordingLLM
from app.pipeline.orchestrator import run_pipeline
from app.pipeline.rewrite import rewrite
from app.profile import load_profile
from app.runs import RunStore
from tests.jd_sample import parsed_jd
from tests.test_orchestrator import FIXTURE_JDS, SAMPLE, ScriptedBackend
from tests.test_rewrite import sel

NOTE = (
    "HAND-WRITTEN, not real Gemini output. Re-record with `python -m app.cli run <this jd> "
    "--profile fixtures/profile.sample.json --record` once the strong model works."
)


class _Mixed(LLMClient):
    def __init__(self, replay, record):
        self.replay, self.record = replay, record

    def generate_json(self, stage, prompt, schema):
        use = self.replay if stage in ("parse_jd", "rank") else self.record
        return use.generate_json(stage, prompt, schema)


def main() -> None:
    cfg = load_config()
    rec_dir = Path(cfg.paths.recorded_dir)
    for stale in rec_dir.glob("rewrite-*.json"):
        stale.unlink()
    for stale in rec_dir.glob("summary-*.json"):
        stale.unlink()
    profile = load_profile(SAMPLE, cfg)
    inner = LLMClient(cfg, backend=ScriptedBackend(), sleep=lambda s: None)
    recorder = RecordingLLM(inner, rec_dir)
    mixed = _Mixed(RecordedLLM(rec_dir), recorder)
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        for jd in FIXTURE_JDS:
            run_pipeline(jd.read_text("utf-8"), profile, mixed, cfg, store=RunStore(Path(tmp)))
    rewrite(sel(include_summary=False), parsed_jd(), profile, recorder, cfg)  # tests/test_rewrite
    for path in list(rec_dir.glob("rewrite-*.json")) + list(rec_dir.glob("summary-*.json")):
        data = json.loads(path.read_text("utf-8"))
        data["note"] = NOTE
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(
        "wrote",
        len(list(rec_dir.glob("rewrite-*.json"))),
        "rewrite and",
        len(list(rec_dir.glob("summary-*.json"))),
        "summary recordings",
    )


if __name__ == "__main__":
    main()
