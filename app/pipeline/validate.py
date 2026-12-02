"""Stage 4: validate rewritten content against the profile (implemented in T05)."""

from __future__ import annotations

from app.config import Config
from app.models import Profile, Rewrite, ValidationReport


def validate(rewrite: Rewrite, profile: Profile, cfg: Config) -> ValidationReport:
    raise NotImplementedError("T05")
