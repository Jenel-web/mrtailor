"""LLM client (Gemini), plus doubles for tests.

- `LLMClient.generate_json(stage, prompt, schema)` calls Gemini with the model that
  config.yaml names for the stage, asks for JSON that follows `schema`, retries bad JSON,
  and retries timeouts, rate limits and server errors with backoff.
- `RecordedLLM` replays saved replies from the recorded folder and never touches the network.
- `RecordingLLM` wraps a real client and saves each reply, for `pytest -m live`.

The API key is read from the environment variable named in config (`llm.api_key_env`), or
from a git-ignored `.env` file next to config.yaml. It is never logged or put in an error.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from app.config import Config

__all__ = [
    "LLMBadResponse",
    "LLMClient",
    "LLMError",
    "LLMNoKey",
    "LLMUnavailable",
    "RecordedLLM",
    "RecordingLLM",
    "RecordingNotFound",
]


class LLMError(Exception):
    """Base error. Carries the prompt so the caller never loses the user's pasted input."""

    def __init__(self, stage: str, message: str, prompt: str = ""):
        self.stage = stage
        self.prompt = prompt
        super().__init__(f"[{stage}] {message}")


class LLMNoKey(LLMError):
    """No API key is set."""


class LLMUnavailable(LLMError):
    """Timeout, rate limit or server error that did not clear after the retries."""


class LLMBadResponse(LLMError):
    """The model did not return valid JSON that follows the schema, even after the retry."""


class RecordingNotFound(LLMError):
    """RecordedLLM has no saved reply for this stage and input."""


def input_hash(stage: str, prompt: str, schema: dict[str, Any]) -> str:
    """Stable key for a call: stage, prompt and schema."""
    blob = json.dumps({"stage": stage, "prompt": prompt, "schema": schema}, sort_keys=True)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def recording_path(recorded_dir: Path, stage: str, prompt: str, schema: dict[str, Any]) -> Path:
    return recorded_dir / f"{stage}-{input_hash(stage, prompt, schema)}.json"


def _parse_and_check(raw: str, schema: dict[str, Any]) -> dict[str, Any]:
    """Raise ValueError (or TypeError for a non-object) unless `raw` follows the schema."""
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError) as exc:
        raise ValueError(f"not valid JSON ({exc})") from exc
    errors = sorted(Draft202012Validator(schema).iter_errors(data), key=lambda e: list(e.path))
    if errors:
        where = ".".join(str(p) for p in errors[0].path) or "<root>"
        raise ValueError(f"does not follow the schema at '{where}': {errors[0].message}")
    if not isinstance(data, dict):
        raise TypeError("is not a JSON object")
    return data


def _describe(exc: Exception) -> str:
    """Error type plus the API's own status and message (these never contain the key)."""
    code = getattr(exc, "code", None)
    message = getattr(exc, "message", None)
    if isinstance(code, int) and isinstance(message, str) and message:
        return f"{type(exc).__name__} {code}: {message[:300]}"
    return type(exc).__name__


def _read_env_file(path: Path) -> dict[str, str]:
    """Minimal KEY=VALUE reader for a .env file (no export, no interpolation)."""
    values: dict[str, str] = {}
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return values
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        values[key.strip()] = value.strip().strip("'\"")
    return values


class _GeminiBackend:
    """The only place that talks to the Gemini SDK. Imported lazily so tests need no key."""

    def __init__(self, api_key: str):
        self._api_key = api_key
        self._client = None

    def generate(
        self, model: str, prompt: str, schema: dict[str, Any], temperature: float, timeout: float
    ) -> str:
        from google import genai
        from google.genai import types

        if self._client is None:
            self._client = genai.Client(api_key=self._api_key)
        response = self._client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=temperature,
                response_mime_type="application/json",
                response_json_schema=schema,
                http_options=types.HttpOptions(timeout=int(timeout * 1000)),
            ),
        )
        return response.text or ""

    @staticmethod
    def is_transient(exc: Exception) -> bool:
        """Timeouts, rate limits (429) and server errors (5xx) are worth retrying."""
        import httpx
        from google.genai import errors

        if isinstance(exc, (httpx.TimeoutException, TimeoutError, ConnectionError)):
            return True
        if isinstance(exc, errors.APIError):
            return exc.code == 429 or exc.code >= 500
        return False


class LLMClient:
    def __init__(
        self,
        cfg: Config,
        backend: Any = None,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self._cfg = cfg
        self._backend = backend
        self._sleep = sleep

    # -- config lookups -------------------------------------------------------------
    def _model_for(self, stage: str) -> str:
        kind = self._cfg.llm.stage_models.get(stage)
        if kind is None:
            raise LLMError(stage, f"no model is configured for stage '{stage}' (llm.stage_models)")
        return self._cfg.llm.model_fast if kind == "fast" else self._cfg.llm.model_strong

    def _api_key(self, stage: str, prompt: str) -> str:
        name = self._cfg.llm.api_key_env
        key = os.environ.get(name)
        if not key:
            env_file = self._cfg.paths.profile_schema.parent.parent / ".env"
            key = _read_env_file(env_file).get(name)
        if not key:
            raise LLMNoKey(
                stage,
                f"no API key found. Set the {name} environment variable, or put "
                f"{name}=... in the .env file next to config.yaml.",
                prompt,
            )
        return key

    def _get_backend(self, stage: str, prompt: str) -> Any:
        if self._backend is None:
            self._backend = _GeminiBackend(self._api_key(stage, prompt))
        return self._backend

    # -- the call -------------------------------------------------------------------
    def generate_json(self, stage: str, prompt: str, schema: dict[str, Any]) -> dict[str, Any]:
        model = self._model_for(stage)
        backend = self._get_backend(stage, prompt)
        llm = self._cfg.llm
        bad_json_left = llm.max_retries
        transient_left = llm.timeout_retries
        attempt = 0
        while True:
            try:
                raw = backend.generate(model, prompt, schema, llm.temperature, llm.timeout_seconds)
            except Exception as exc:
                transient = getattr(backend, "is_transient", None)
                if transient is None or not transient(exc):
                    raise LLMError(stage, f"request failed ({_describe(exc)})", prompt) from exc
                if transient_left <= 0:
                    raise LLMUnavailable(
                        stage,
                        f"the model did not answer after {llm.timeout_retries + 1} tries "
                        f"({type(exc).__name__}). Your input is kept; try again in a minute.",
                        prompt,
                    ) from exc
                transient_left -= 1
                attempt += 1
                self._sleep(llm.backoff_seconds * attempt)
                continue
            try:
                return _parse_and_check(raw, schema)
            except (ValueError, TypeError) as exc:
                if bad_json_left <= 0:
                    raise LLMBadResponse(
                        stage,
                        f"the model's answer {exc}, even after a retry. Your input is kept.",
                        prompt,
                    ) from exc
                bad_json_left -= 1


class RecordedLLM(LLMClient):
    """Replays saved replies. Never touches the network and needs no key."""

    def __init__(self, recorded_dir: Path):
        self._dir = Path(recorded_dir)

    def generate_json(self, stage: str, prompt: str, schema: dict[str, Any]) -> dict[str, Any]:
        path = recording_path(self._dir, stage, prompt, schema)
        if not path.is_file():
            raise RecordingNotFound(
                stage,
                f"no recorded reply at {path.name}. Record it with `pytest -m live` "
                "(needs a Gemini key) or save a reply file by hand.",
                prompt,
            )
        saved = json.loads(path.read_text(encoding="utf-8"))
        return saved["response"]


class RecordingLLM(LLMClient):
    """Calls a real client and saves each reply where RecordedLLM will find it."""

    def __init__(self, inner: LLMClient, recorded_dir: Path):
        self._inner = inner
        self._dir = Path(recorded_dir)

    def generate_json(self, stage: str, prompt: str, schema: dict[str, Any]) -> dict[str, Any]:
        response = self._inner.generate_json(stage, prompt, schema)
        path = recording_path(self._dir, stage, prompt, schema)
        path.parent.mkdir(parents=True, exist_ok=True)
        saved = {
            "stage": stage,
            "input_hash": input_hash(stage, prompt, schema),
            "response": response,
        }
        path.write_text(json.dumps(saved, indent=2), encoding="utf-8")
        return response
