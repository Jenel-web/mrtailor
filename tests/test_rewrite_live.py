"""Live check of the rewrite stage against the real Gemini API. Skipped in the normal run.

Run it with:  pytest -m live
Uses the fictional sample profile only. Saves the reply under tests/recorded/ so
`test_rewrite_from_a_recorded_reply_works_alone` can replay it.
"""

from pathlib import Path

import pytest

from app.config import load_config
from app.llm import LLMClient, LLMNoKey, RecordingLLM
from app.pipeline.rewrite import rewrite
from app.profile import load_profile
from tests.jd_sample import parsed_jd
from tests.test_rewrite import sel

pytestmark = pytest.mark.live


def test_rewrite_against_the_real_api_and_record_it():
    cfg = load_config()
    profile = load_profile(Path(__file__).parent.parent / "fixtures" / "profile.sample.json", cfg)
    llm = RecordingLLM(LLMClient(cfg), cfg.paths.recorded_dir)
    try:
        result = rewrite(sel(include_summary=True), parsed_jd(), profile, llm, cfg)
    except LLMNoKey as exc:
        pytest.skip(str(exc))
    assert result.rewrite.bullets
    assert result.report.rejects == []
    # every bullet cites only facts of its own entry (the validator would have rejected it)
    assert all(b.fact_ids for b in result.rewrite.bullets)
    for flag in result.report.flags:
        print(flag.code, flag.severity, flag.bullet_id, flag.message)
    for note in result.notes:
        print("NOTE", note)
