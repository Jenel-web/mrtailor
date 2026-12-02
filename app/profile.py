"""Profile loading, validation and contact stripping (implemented in T02)."""

from __future__ import annotations

from pathlib import Path

from app.models import Profile

__all__ = ["ProfileError", "load_profile", "read_readme", "strip_contact"]


class ProfileError(ValueError):
    def __init__(self, path: str | Path, field: str, message: str = ""):
        self.path = path
        self.field = field
        super().__init__(f"{path}: {field} {message}".strip())


def load_profile(path: str | Path) -> Profile:
    raise NotImplementedError("T02")


def strip_contact(profile: Profile) -> Profile:
    raise NotImplementedError("T02")


def read_readme(project: object) -> str:
    raise NotImplementedError("T02")
