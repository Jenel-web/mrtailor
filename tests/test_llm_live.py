"""Live check against the real Gemini API. Skipped in the normal run.

Run it with:  pytest -m live
It needs the key in the GEMINI_API_KEY environment variable (or in `.env`), makes real
calls, and saves each reply under tests/recorded/ so the normal tests can replay it.
"""

import pytest

from app.config import load_config
from app.llm import LLMClient, LLMNoKey, RecordingLLM
from app.pipeline.parse_jd import parse_jd
from tests.jd_sample import JD_TEXT

pytestmark = pytest.mark.live


def test_parse_jd_against_the_real_api_and_record_it():
    cfg = load_config()
    llm = RecordingLLM(LLMClient(cfg), cfg.paths.recorded_dir)
    try:
        jd = parse_jd(JD_TEXT, llm, cfg)
    except LLMNoKey as exc:
        pytest.skip(str(exc))
    assert jd.role
    assert jd.required_skills
    text = JD_TEXT.lower()
    for skill in jd.required_skills + jd.preferred_skills:
        assert any(word in text for word in skill.lower().split()), f"invented skill: {skill}"
