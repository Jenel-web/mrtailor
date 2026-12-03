import json

import httpx
import pytest
from google.genai import errors as genai_errors

from app.config import load_config
from app.llm import (
    LLMBadResponse,
    LLMClient,
    LLMError,
    LLMNoKey,
    LLMUnavailable,
    RecordedLLM,
    RecordingLLM,
    RecordingNotFound,
    _GeminiBackend,
    input_hash,
    recording_path,
)

CFG = load_config()
SCHEMA = {
    "type": "object",
    "required": ["answer"],
    "additionalProperties": False,
    "properties": {"answer": {"type": "string"}},
}
PROMPT = "Please summarize this pasted job description: build APIs."


class Transient(Exception):
    pass


class FakeBackend:
    """Stands in for Gemini. `script` items are returned (str) or raised (Exception)."""

    def __init__(self, *script):
        self.script = list(script)
        self.calls = []

    def generate(self, model, prompt, schema, temperature, timeout):
        self.calls.append(
            {
                "model": model,
                "prompt": prompt,
                "schema": schema,
                "temperature": temperature,
                "timeout": timeout,
            }
        )
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    @staticmethod
    def is_transient(exc):
        return isinstance(exc, Transient)


def client(*script):
    sleeps = []
    backend = FakeBackend(*script)
    return LLMClient(CFG, backend=backend, sleep=sleeps.append), backend, sleeps


GOOD = json.dumps({"answer": "ok"})


# ---------------------------------------------------------------- model, schema, settings


def test_uses_the_model_config_names_for_the_stage():
    c, backend, _ = client(GOOD, GOOD)
    c.generate_json("parse_jd", PROMPT, SCHEMA)
    c.generate_json("rewrite", PROMPT, SCHEMA)
    assert backend.calls[0]["model"] == CFG.llm.model_fast
    assert backend.calls[1]["model"] == CFG.llm.model_strong


def test_passes_schema_temperature_and_timeout_from_config():
    c, backend, _ = client(GOOD)
    c.generate_json("parse_jd", PROMPT, SCHEMA)
    call = backend.calls[0]
    assert call["schema"] == SCHEMA and call["prompt"] == PROMPT
    assert call["temperature"] == CFG.llm.temperature
    assert call["timeout"] == CFG.llm.timeout_seconds


def test_unknown_stage_is_a_clear_error():
    c, backend, _ = client()
    with pytest.raises(LLMError, match="stage 'nope'"):
        c.generate_json("nope", PROMPT, SCHEMA)
    assert backend.calls == []


# ---------------------------------------------------------------- bad JSON


def test_returns_parsed_dict():
    c, _, _ = client(GOOD)
    assert c.generate_json("parse_jd", PROMPT, SCHEMA) == {"answer": "ok"}


def test_retries_once_on_invalid_json_then_succeeds():
    c, backend, sleeps = client("not json {", GOOD)
    assert c.generate_json("parse_jd", PROMPT, SCHEMA) == {"answer": "ok"}
    assert len(backend.calls) == 2 and sleeps == []


def test_invalid_json_twice_raises_a_clear_error_that_keeps_the_input():
    c, backend, _ = client("not json {", "still { not json")
    with pytest.raises(LLMBadResponse) as e:
        c.generate_json("parse_jd", PROMPT, SCHEMA)
    assert len(backend.calls) == CFG.llm.max_retries + 1
    assert e.value.prompt == PROMPT
    assert "not valid JSON" in str(e.value) and "input is kept" in str(e.value)


def test_json_that_breaks_the_schema_counts_as_bad_and_is_retried():
    c, backend, _ = client(json.dumps({"wrong": 1}), GOOD)
    assert c.generate_json("parse_jd", PROMPT, SCHEMA) == {"answer": "ok"}
    assert len(backend.calls) == 2


def test_schema_failure_twice_names_the_problem():
    c, _, _ = client(json.dumps({"wrong": 1}), json.dumps({"wrong": 2}))
    with pytest.raises(LLMBadResponse, match="schema"):
        c.generate_json("parse_jd", PROMPT, SCHEMA)


def test_a_json_list_is_rejected():
    c, _, _ = client("[1, 2]", "[1, 2]")
    with pytest.raises(LLMBadResponse):
        c.generate_json("parse_jd", PROMPT, {"type": "array"})


# ---------------------------------------------------------------- timeouts and rate limits


def test_retries_timeouts_with_growing_backoff_then_succeeds():
    c, backend, sleeps = client(Transient(), Transient(), GOOD)
    assert c.generate_json("parse_jd", PROMPT, SCHEMA) == {"answer": "ok"}
    assert len(backend.calls) == 3
    assert sleeps == [CFG.llm.backoff_seconds * 1, CFG.llm.backoff_seconds * 2]


def test_gives_up_after_the_configured_retries_and_keeps_the_input():
    c, backend, sleeps = client(*[Transient() for _ in range(CFG.llm.timeout_retries + 1)])
    with pytest.raises(LLMUnavailable) as e:
        c.generate_json("parse_jd", PROMPT, SCHEMA)
    assert len(backend.calls) == CFG.llm.timeout_retries + 1
    assert len(sleeps) == CFG.llm.timeout_retries
    assert e.value.prompt == PROMPT and "input is kept" in str(e.value)


def test_other_errors_are_not_retried():
    c, backend, sleeps = client(ValueError("bad request"))
    with pytest.raises(LLMError) as e:
        c.generate_json("parse_jd", PROMPT, SCHEMA)
    assert len(backend.calls) == 1 and sleeps == []
    assert e.value.prompt == PROMPT


def test_gemini_error_classification():
    t = _GeminiBackend.is_transient
    assert t(genai_errors.APIError(429, {}))
    assert t(genai_errors.APIError(503, {}))
    assert t(httpx.ReadTimeout("slow"))
    assert not t(genai_errors.APIError(400, {}))
    assert not t(genai_errors.APIError(401, {}))
    assert not t(ValueError("x"))


# ---------------------------------------------------------------- API key


def _cfg_in(tmp_path):
    (tmp_path / "specs").mkdir()
    paths = CFG.paths.model_copy(update={"profile_schema": tmp_path / "specs" / "s.json"})
    return CFG.model_copy(update={"paths": paths})


def test_missing_key_names_the_variable_not_a_value(monkeypatch, tmp_path):
    monkeypatch.delenv(CFG.llm.api_key_env, raising=False)
    c = LLMClient(_cfg_in(tmp_path))
    with pytest.raises(LLMNoKey) as e:
        c.generate_json("parse_jd", PROMPT, SCHEMA)
    assert CFG.llm.api_key_env in str(e.value) and e.value.prompt == PROMPT


def test_key_comes_from_the_environment(monkeypatch, tmp_path):
    monkeypatch.setenv(CFG.llm.api_key_env, "env-key")
    assert LLMClient(_cfg_in(tmp_path))._api_key("parse_jd", PROMPT) == "env-key"


def test_key_can_come_from_a_dotenv_file_and_env_wins(monkeypatch, tmp_path):
    cfg = _cfg_in(tmp_path)
    (tmp_path / ".env").write_text(
        f"# comment\n{CFG.llm.api_key_env}='file-key'\nOTHER=1\n", encoding="utf-8"
    )
    monkeypatch.delenv(CFG.llm.api_key_env, raising=False)
    assert LLMClient(cfg)._api_key("parse_jd", PROMPT) == "file-key"
    monkeypatch.setenv(CFG.llm.api_key_env, "env-key")
    assert LLMClient(cfg)._api_key("parse_jd", PROMPT) == "env-key"


def test_key_never_appears_in_errors(monkeypatch, tmp_path):
    secret = "SECRET-KEY-VALUE-123"
    monkeypatch.setenv(CFG.llm.api_key_env, secret)
    c = LLMClient(_cfg_in(tmp_path), backend=FakeBackend(ValueError(f"oops {secret}")))
    with pytest.raises(LLMError) as e:
        c.generate_json("parse_jd", PROMPT, SCHEMA)
    assert secret not in str(e.value)


def test_building_the_client_needs_no_key_or_network(monkeypatch, tmp_path):
    monkeypatch.delenv(CFG.llm.api_key_env, raising=False)
    LLMClient(_cfg_in(tmp_path))  # no error until a call is made


# ---------------------------------------------------------------- recorded replies


def test_recorded_llm_replays_by_stage_and_input_hash(tmp_path):
    path = recording_path(tmp_path, "parse_jd", PROMPT, SCHEMA)
    path.write_text(json.dumps({"response": {"answer": "saved"}}), encoding="utf-8")
    assert RecordedLLM(tmp_path).generate_json("parse_jd", PROMPT, SCHEMA) == {"answer": "saved"}


def test_recorded_llm_missing_reply_says_how_to_record(tmp_path):
    with pytest.raises(RecordingNotFound) as e:
        RecordedLLM(tmp_path).generate_json("parse_jd", PROMPT, SCHEMA)
    assert "pytest -m live" in str(e.value) and e.value.prompt == PROMPT


def test_recording_key_depends_on_stage_prompt_and_schema():
    base = input_hash("parse_jd", PROMPT, SCHEMA)
    assert base == input_hash("parse_jd", PROMPT, SCHEMA)
    assert base != input_hash("rank", PROMPT, SCHEMA)
    assert base != input_hash("parse_jd", PROMPT + " ", SCHEMA)
    assert base != input_hash("parse_jd", PROMPT, {**SCHEMA, "required": []})


def test_recording_llm_saves_replies_that_recorded_llm_can_replay(tmp_path):
    c, _, _ = client(GOOD)
    rec = RecordingLLM(c, tmp_path)
    assert rec.generate_json("parse_jd", PROMPT, SCHEMA) == {"answer": "ok"}
    saved = json.loads(recording_path(tmp_path, "parse_jd", PROMPT, SCHEMA).read_text("utf-8"))
    assert saved["response"] == {"answer": "ok"} and "prompt" not in saved
    assert RecordedLLM(tmp_path).generate_json("parse_jd", PROMPT, SCHEMA) == {"answer": "ok"}


def test_api_errors_show_the_status_and_message_but_not_the_key(monkeypatch, tmp_path):
    secret = "SECRET-KEY-VALUE-123"
    monkeypatch.setenv(CFG.llm.api_key_env, secret)
    api_error = genai_errors.APIError(
        404, {"error": {"code": 404, "message": "This model is no longer available."}}
    )
    c = LLMClient(_cfg_in(tmp_path), backend=FakeBackend(api_error))
    with pytest.raises(LLMError) as e:
        c.generate_json("parse_jd", PROMPT, SCHEMA)
    assert "404" in str(e.value) and "no longer available" in str(e.value)
    assert secret not in str(e.value)
