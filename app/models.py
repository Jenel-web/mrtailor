"""Pydantic data types shared by all layers. Data only, no logic.

T01 placeholders: later tickets fill in the fields (T02 Profile, T05 Flag, ...).
"""

from __future__ import annotations

from typing import Literal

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


class ResumeBullet(_Strict):
    id: str = ""  # stable id; required for bullets that take part in fit()
    text: str
    bold_phrases: list[str] = []
    fact_ids: list[str] = []


class ResumeEntry(_Strict):
    """One entry in education, experience or projects."""

    id: str = ""  # stable id; required for entries that take part in fit()
    title: str  # organization, institution or project name
    location: str = ""
    start: str | None = None  # YYYY-MM
    end: str | None = None  # YYYY-MM or "present"
    subtitle: str = ""  # role, degree or tech stack (italic)
    repo_url: str | None = None  # projects only; shown as "| GitHub"
    bullets: list[ResumeBullet] = []


class ResumeSection(_Strict):
    kind: Literal["summary", "education", "skills", "experience", "projects"]
    text: str = ""  # summary only
    skills: list[SkillGroup] = []  # skills only
    entries: list[ResumeEntry] = []


class ResumeContent(_Strict):
    """Everything the renderer needs. `basics` holds contact details and is filled
    from the profile by code, never from model output."""

    basics: Basics
    sections: list[ResumeSection]  # in display order


class Rendered(BaseModel):
    html: str
    pdf: bytes
    pages: int
    fill: float | None = None  # measured in T04


class PoolBullet(_Strict):
    bullet: ResumeBullet  # needs a non-empty id
    score: float  # higher = more relevant


class PoolEntry(_Strict):
    section: Literal["education", "experience", "projects"]
    entry: ResumeEntry  # header fields; its own `bullets` are ignored (see `bullets`)
    score: float
    bullets: list[PoolBullet]  # every candidate bullet, in display order


class FitPool(_Strict):
    """All candidate entries and bullets with scores, entries in display order
    (reverse-chronological within each section)."""

    entries: list[PoolEntry]


class FitChange(_Strict):
    action: Literal["added", "dropped"]
    kind: Literal["bullet", "entry"]
    id: str
    entry_id: str


class FitResult(_Strict):
    content: ResumeContent
    rendered: Rendered
    spacing_pt: float
    iterations: int
    changes: list[FitChange] = []
    warnings: list[str] = []


class RunResult(BaseModel):
    pass
