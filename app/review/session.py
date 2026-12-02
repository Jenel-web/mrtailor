"""Review session: actions, undo, re-fit, export (implemented in T10 and T11)."""

from __future__ import annotations

from typing import Any

from app.models import RunResult


class ReviewSession:
    @classmethod
    def from_run(cls, run: RunResult) -> ReviewSession:
        raise NotImplementedError("T10")

    def accept(self, bullet_id: str) -> None:
        raise NotImplementedError("T10")

    def edit(self, bullet_id: str, text: str) -> None:
        raise NotImplementedError("T10")

    def swap(self, bullet_id: str) -> None:
        raise NotImplementedError("T10")

    def remove(self, bullet_id: str) -> None:
        raise NotImplementedError("T10")

    def undo(self, bullet_id: str) -> None:
        raise NotImplementedError("T10")

    def state(self) -> dict[str, Any]:
        raise NotImplementedError("T10")

    def preview(self) -> bytes:
        raise NotImplementedError("T10")

    def export(self, confirm: bool) -> str:
        raise NotImplementedError("T11")
