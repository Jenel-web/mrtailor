"""Live check of the rank stage against the real Gemini API. Skipped in the normal run.

Run it with:  pytest -m live
Uses the fictional sample profile and JD only. Saves the reply under tests/recorded/ so
`test_rank_from_a_recorded_reply_works_alone` can replay it.
"""

from pathlib import Path

import pytest

from app.config import load_config
from app.llm import LLMClient, LLMNoKey, RecordingLLM
from app.pipeline.rank import rank
from app.profile import load_profile
from tests.jd_sample import parsed_jd

pytestmark = pytest.mark.live


def test_rank_against_the_real_api_and_record_it():
    cfg = load_config()
    profile = load_profile(Path(__file__).parent.parent / "fixtures" / "profile.sample.json", cfg)
    llm = RecordingLLM(LLMClient(cfg), cfg.paths.recorded_dir)
    try:
        ranking = rank(parsed_jd(), profile, llm, cfg)
    except LLMNoKey as exc:
        pytest.skip(str(exc))
    assert len(ranking.entries) == 6 and len(ranking.facts) == 12
    assert ranking.coverage.items
    # the model must score every id itself (nothing defaulted to 0) and invent no ids
    assert not [n for n in ranking.notes if "no score" in n or "unknown" in n.lower()], (
        ranking.notes
    )
    # a fact from a project that never mentions Kubernetes must not cover it
    kube = next(c for c in ranking.coverage.items if c.requirement == "Kubernetes")
    assert not kube.covered
