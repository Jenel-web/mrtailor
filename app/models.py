"""Pydantic data types shared by all layers. Data only, no logic.

T01 placeholders: later tickets fill in the fields (T02 Profile, T05 Flag, ...).
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Link(_Strict):
    label: str
    url: str


class Basics(_Strict):
    name: str
    location: str
    email: str | None = None
    phone: str | None = None
    links: list[Link] = []


class Fact(_Strict):
    id: str
    did: str
    result: str = ""
    tech: list[str] = []


class Education(_Strict):
    id: str
    institution: str
    location: str = ""
    degree: str
    start: str | None = None
    end: str | None = None
    expected: bool = False
    coursework: list[str] = []
    facts: list[Fact] = []


class SkillGroup(_Strict):
    category: str
    items: list[str]


class Experience(_Strict):
    id: str
    organization: str
    location: str = ""
    role: str
    start: str
    end: str | None = None
    tech: list[str] = []
    tags: list[str] = []
    facts: list[Fact]


class Project(_Strict):
    id: str
    name: str
    repo_url: str | None = None
    start: str | None = None
    end: str | None = None
    in_progress: bool = False
    tech: list[str]
    tags: list[str] = []
    readme_path: str | None = None  # absolute after load_profile resolves it
    facts: list[Fact]


class Profile(_Strict):
    basics: Basics
    education: list[Education]
    skills: list[SkillGroup] = []
    experience: list[Experience] = []
    projects: list[Project] = []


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
