import json

import pytest

from app.config import load_config
from app.llm import LLMBadResponse, LLMClient, RecordedLLM
from app.models import ParsedJD
from app.pipeline.parse_jd import parse_jd
from tests.jd_sample import JD_TEXT

CFG = load_config()


class FakeBackend:
    def __init__(self, *script):
        self.script = list(script)
        self.prompts = []

    def generate(self, model, prompt, schema, temperature, timeout):
        self.prompts.append(prompt)
        return self.script.pop(0)

    @staticmethod
    def is_transient(exc):
        return False


def fake_llm(*script):
    backend = FakeBackend(*script)
    return LLMClient(CFG, backend=backend, sleep=lambda s: None), backend


REPLY = {
    "role": "Backend Engineer",
    "required_skills": ["Python"],
    "preferred_skills": [],
    "keywords": ["Python"],
    "responsibilities": ["Build APIs"],
    "role_type": "software_engineering",
    "requirements": [
        {
            "text": "Python",
            "kind": "required",
            "category": "backend",
            "weight": 3,
            "related_concepts": ["FastAPI", "scripting"],
        }
    ],
}


def test_parse_jd_from_a_recorded_reply_works_alone():
    """Uses the saved reply in tests/recorded/; no key, no network."""
    jd = parse_jd(JD_TEXT, RecordedLLM(CFG.paths.recorded_dir), CFG)
    assert isinstance(jd, ParsedJD)
    assert jd.role == "Backend Engineer"
    assert jd.company == "Orbit Labs" and jd.seniority == "mid-level"
    assert any("Python" in s for s in jd.required_skills)  # real reply: "2+ years of Python"
    assert "Docker" in jd.preferred_skills
    assert jd.responsibilities and jd.keywords


def test_optional_fields_default_to_none():
    llm, _ = fake_llm(json.dumps(REPLY))
    jd = parse_jd(JD_TEXT, llm, CFG)
    assert jd.company is None and jd.seniority is None


def test_prompt_contains_the_jd_and_the_no_invention_rule():
    llm, backend = fake_llm(json.dumps(REPLY))
    parse_jd(JD_TEXT, llm, CFG)
    prompt = backend.prompts[0]
    assert "Orbit Labs" in prompt and "FastAPI or Flask" in prompt
    assert "Never add skills" in prompt


def test_invalid_json_twice_raises_a_clear_error_and_keeps_the_jd():
    llm, backend = fake_llm("nope {", "still nope")
    with pytest.raises(LLMBadResponse) as e:
        parse_jd(JD_TEXT, llm, CFG)
    assert len(backend.prompts) == 2
    assert JD_TEXT.strip() in e.value.prompt  # the pasted JD is not lost
    assert "not valid JSON" in str(e.value)


def test_one_bad_reply_is_retried():
    llm, backend = fake_llm("nope {", json.dumps(REPLY))
    assert parse_jd(JD_TEXT, llm, CFG).role == "Backend Engineer"
    assert len(backend.prompts) == 2


def test_reply_missing_a_required_field_is_a_bad_response():
    bad = {k: v for k, v in REPLY.items() if k != "role"}
    llm, _ = fake_llm(json.dumps(bad), json.dumps(bad))
    with pytest.raises(LLMBadResponse, match="role"):
        parse_jd(JD_TEXT, llm, CFG)


def test_reply_with_unknown_field_is_a_bad_response():
    llm, _ = fake_llm(json.dumps({**REPLY, "salary": "1"}), json.dumps({**REPLY, "salary": "1"}))
    with pytest.raises(LLMBadResponse):
        parse_jd(JD_TEXT, llm, CFG)


@pytest.mark.parametrize("text", ["", "   \n  "])
def test_empty_jd_is_rejected_before_calling_the_model(text):
    llm, backend = fake_llm()
    with pytest.raises(ValueError, match="empty"):
        parse_jd(text, llm, CFG)
    assert backend.prompts == []
