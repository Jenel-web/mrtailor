"""LLM client (Gemini) and a recorded replacement for tests (implemented in T06)."""

from __future__ import annotations

from typing import Any

__all__ = ["LLMClient", "RecordedLLM"]


class LLMClient:
    def generate_json(self, stage: str, prompt: str, schema: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError("T06")


class RecordedLLM(LLMClient):
    """Replays saved responses. Never touches the network."""

    def generate_json(self, stage: str, prompt: str, schema: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError("T06")
