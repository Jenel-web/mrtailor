"""Pydantic data types shared by all layers. Data only, no logic.

T01 placeholders: later tickets fill in the fields (T02 Profile, T05 Flag, ...).
"""

from __future__ import annotations

from pydantic import BaseModel


class Profile(BaseModel):
    pass


class ParsedJD(BaseModel):
    pass


class Ranking(BaseModel):
    pass


class Selection(BaseModel):
    pass


class Rewrite(BaseModel):
    pass


class Bullet(BaseModel):
    pass


class Flag(BaseModel):
    pass


class ValidationReport(BaseModel):
    pass


class ResumeContent(BaseModel):
    pass


class Rendered(BaseModel):
    pass


class FitResult(BaseModel):
    pass


class RunResult(BaseModel):
    pass
