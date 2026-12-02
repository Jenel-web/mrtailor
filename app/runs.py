"""Run folders under output/runs/<timestamp>/ (implemented in T09)."""

from __future__ import annotations

from typing import Any

__all__ = ["RunStore"]


class RunStore:
    def create(self) -> str:
        raise NotImplementedError("T09")

    def save(self, name: str, obj: Any) -> None:
        raise NotImplementedError("T09")

    def load(self, run_id: str) -> Any:
        raise NotImplementedError("T09")
