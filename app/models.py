"""Pydantic data types shared by all layers. Data only, no logic.

T01 placeholders: later tickets fill in the fields (T02 Profile, T05 Flag, ...).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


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
    in_progress: bool = False  # legacy shorthand for status "active"; ignored when status is set
    status: Literal["active", "paused", "complete"] | None = None
    tech: list[str]
    tags: list[str] = []
    readme_path: str | None = None  # absolute after load_profile resolves it
    facts: list[Fact]

    @property
    def is_current(self) -> bool:
        """Still being worked on: present-tense bullets are allowed."""
        if self.status is not None:
            return self.status == "active"
        return self.end == "present" or self.in_progress

    @property
    def display_end(self) -> str | None:
        """The end of the date range as printed ("present" or YYYY-MM), or None for a start date
        only. A paused or complete project never prints Present, whatever its end says."""
        if self.status in ("paused", "complete"):
            return None if self.end in (None, "present") else self.end
        return self.end or ("present" if self.is_current else None)


class Profile(_Strict):
    basics: Basics
    education: list[Education]
    skills: list[SkillGroup] = []
    experience: list[Experience] = []
    projects: list[Project] = []


ROLE_TYPES = ("ai_ml", "software_engineering", "qa", "data", "other")


class Requirement(_Strict):
    """One thing the job asks for, with the concepts a recruiter would accept as evidence of it.
    `related_concepts` are for matching and ranking only; they are never resume text."""

    text: str
    kind: Literal["required", "preferred"]
    category: str = "general"  # for example ML/LLM, backend, QA, communication
    weight: int = Field(default=2, ge=1, le=3)
    related_concepts: list[str] = []


class ParsedJD(_Strict):
    role: str
    company: str | None = None
    seniority: str | None = None
    required_skills: list[str]
    preferred_skills: list[str]
    keywords: list[str]
    responsibilities: list[str]
    role_type: Literal["ai_ml", "software_engineering", "qa", "data", "other"] = "other"
    requirements: list[Requirement] = []

    def for_writing(self) -> dict:
        """The JD as the writing stages may see it: no related concepts, which are matching
        hints only and must never turn into resume words."""
        data = self.model_dump(exclude_none=True)
        for r in data.get("requirements", []):
            r.pop("related_concepts", None)
        return data


IMPACT_CLASSES = ("scale", "outcome", "reliability", "other")


class ScoreItem(_Strict):
    """Relevance of one entry or fact: 0 (unrelated) to 1 (strong match), plus why.
    `impact` (facts only) says what kind of result the fact shows: scale (users or volume),
    outcome (time saved, errors prevented), reliability (security, tests) or other."""

    id: str
    score: float
    reason: str
    impact: Literal["scale", "outcome", "reliability", "other"] = "other"


class Evidence(_Strict):
    """How strongly one fact shows one requirement, judged by meaning: 0 none, 1 loosely related,
    2 clearly shows it, 3 directly shows it. Score 2 or more counts as covering."""

    fact_id: str
    score: int = Field(ge=0, le=3)
    reason: str = ""


class SectionPlacement(_Strict):
    section: Literal["summary", "education", "skills", "experience", "projects"]
    reason: str


class RequirementCoverage(_Strict):
    requirement: str
    kind: Literal["required", "preferred"]
    covered: bool
    fact_ids: list[str] = []  # the facts that back a "covered" verdict (evidence score 2 or 3)
    reason: str = ""
    weight: int = Field(default=2, ge=1, le=3)  # from the parsed JD requirement
    evidence: list[Evidence] = []  # every fact the model judged, with score and one-line reason


class Coverage(_Strict):
    items: list[RequirementCoverage]
    ratio: float | None = None  # weighted share covered; None when the JD lists no requirements
    required_ratio: float | None = None  # share of required skills covered
    missing: list[str] = []  # requirements not covered, required first


class CoverageReportItem(_Strict):
    requirement: str
    kind: Literal["required", "preferred"]
    bullet_ids: list[str] = []  # bullets on the final page that cover it
    evidence: list[Evidence] = []  # why: each judged fact with its 0-3 score and reason
    in_profile: bool = False  # some profile fact covers it, on the page or not


class CoverageReport(_Strict):
    """coverage.json: each JD requirement with the page bullets covering it, and what is left."""

    items: list[CoverageReportItem]
    uncovered: list[str] = []  # required first; never filled with invented content


class Ranking(_Strict):
    entries: list[ScoreItem]
    facts: list[ScoreItem]
    section_order: list[SectionPlacement]
    include_summary: bool
    summary_reason: str
    coverage: Coverage
    flags: list[Flag] = []  # run-level, e.g. WEAK_COVERAGE
    notes: list[str] = []  # things code fixed or dropped (unknown ids, missing scores)


class SelectedEntry(_Strict):
    entry_id: str
    section: Literal["education", "experience", "projects"]
    score: float
    fact_ids: list[str]  # best first


class SelectedSection(_Strict):
    kind: Literal["summary", "education", "skills", "experience", "projects"]
    reason: str
    entries: list[SelectedEntry] = []  # reverse-chronological; empty for summary and skills


class Selection(_Strict):
    """What goes on the resume, in display order. Facts only: bullet text comes from rewrite."""

    sections: list[SelectedSection]
    include_summary: bool
    flags: list[Flag] = []
    notes: list[str] = []


class Bullet(_Strict):
    """One rewritten bullet. `id` is assigned by code, not by the model."""

    id: str
    entry_id: str
    fact_ids: list[str]
    text: str
    bold_phrases: list[str] = []


class RewriteSummary(_Strict):
    text: str
    fact_ids: list[str]


def plain_text(text: str) -> str:
    """Resume text as it prints: markdown bold markers removed. The validator and the renderer
    both read text through this, so they always see the same words and numbers."""
    return text.replace("**", "")


class Rewrite(_Strict):
    bullets: list[Bullet]
    summary: RewriteSummary | None = None
    suggestions: list[str] = []  # things the model wanted to say but could not source


class Flag(_Strict):
    code: Literal[
        "NO_METRIC",
        "UNCONFIRMED_NUMBER",
        "NOT_IN_SOURCE",
        "TOO_LONG",
        "BAD_FORMAT",
        "DUPLICATE_VERB",
        "WEAK_COVERAGE",
    ]
    severity: Literal["warning", "danger"]
    bullet_id: str | None = None  # "summary" for the summary, None for run-level flags
    message: str
    items: list[str] = []  # the offending numbers, tools or words


class Reject(_Strict):
    """A bullet that cannot be trusted at all; the caller regenerates it."""

    bullet_id: str
    reason: Literal[
        "uncited",
        "unknown_fact",
        "wrong_entry",
        "unknown_entry",
        "not_on_page",  # summary: a term, number or tool the final page does not show
        "banned_word",  # summary: expertise, expert, proven, passionate
        "too_many_lines",  # summary: more rendered lines than content.max_summary_lines
    ]
    message: str


class ValidationReport(_Strict):
    flags: list[Flag] = []
    rejects: list[Reject] = []


class RewriteResult(_Strict):
    """What the rewrite stage hands on: the bullets, their validator report, and what code did."""

    rewrite: Rewrite
    report: ValidationReport
    notes: list[str] = []  # bullets regenerated or dropped, citations outside the selection, ...


class SummaryResult(_Strict):
    """Stage 3b: the summary (or None), its validator report and what code did."""

    summary: RewriteSummary | None = None
    report: ValidationReport = ValidationReport()
    notes: list[str] = []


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


class RunResult(_Strict):
    """Everything one pipeline run produced. JSON round-trips (the PDF bytes live in the run
    folder, not here), so the review session can reload it."""

    run_id: str
    run_dir: str
    jd_text: str
    jd: ParsedJD
    ranking: Ranking
    selection: Selection  # the starting selection (without the reserve)
    rewrite: RewriteResult  # covers the starting selection plus the reserve
    pool: FitPool  # every rewritten bullet and entry, scored, for the fit loop and the review
    content: ResumeContent  # the fitted resume
    fill: float | None = None
    pages: int = 1
    spacing_pt: float = 0.0
    iterations: int = 0
    changes: list[FitChange] = []
    flags: list[Flag] = []  # run-level flags, e.g. WEAK_COVERAGE
    warnings: list[str] = []  # flags as text plus the fit warnings (UNDER_FILLED, OVER_FULL)
    html_path: str = ""
    pdf_path: str = ""


# ---- review session (T10) ------------------------------------------------------------
# Rebuilt from how app/review/session.py and tests/test_review.py use them, after an accidental
# revert of the original definitions on 2026-12-05.

ReviewStatus = Literal["unreviewed", "accepted", "edited", "swapped"]
ReviewAction = Literal["accept", "edit", "swap", "remove", "undo"]


class SourceFact(_Strict):
    """A profile fact a bullet cites, as plain text (did, then result)."""

    id: str
    text: str


class ReviewBullet(_Strict):
    id: str
    entry_id: str
    text: str
    rewrite_text: str  # the text the rewrite stage wrote, before any edit
    source_facts: list[SourceFact] = []
    status: ReviewStatus = "unreviewed"
    flags: list[Flag] = []


class ReviewEntry(_Strict):
    id: str
    title: str
    bullets: list[ReviewBullet] = []


class ReviewSection(_Strict):
    kind: Literal["education", "experience", "projects"]
    reason: str = ""
    entries: list[ReviewEntry] = []


class ReviewCounts(_Strict):
    bullets: int
    flagged: int
    accepted: int
    unreviewed: int


class ReviewSummary(_Strict):
    text: str | None = None
    reason: str = ""
    flags: list[Flag] = []


class ActionResult(_Strict):
    action: ReviewAction
    bullet_id: str
    fit_changes: list[FitChange] = []
    messages: list[str] = []  # what the fit loop added or dropped, and a dropped summary
    summary_dropped: bool = False


class ReviewState(_Strict):
    sections: list[ReviewSection]
    counts: ReviewCounts
    summary: ReviewSummary
    suggestions: list[str] = []
    warnings: list[str] = []
    fill: float | None = None
    pages: int
    overflows: bool
    can_undo: bool
    last_action: ActionResult | None = None


class Alternative(_Strict):
    """A bullet that could replace another in the same entry: an already rewritten bullet that is
    not on the page (`source` "rewrite") or an unused profile fact as plain text ("profile")."""

    id: str
    entry_id: str
    fact_ids: list[str]
    text: str
    source: Literal["rewrite", "profile"]
    flags: list[Flag] = []


class Decision(_Strict):
    """One entry in the review log. Undo is logged too, with `undone` = the decision it reversed."""

    n: int
    at: str
    action: ReviewAction
    bullet_id: str
    entry_id: str
    before: str | None = None
    after: str | None = None
    alternative_id: str | None = None
    fit_changes: list[FitChange] = []
    undone: int | None = None


# ---- export (T11) -----------------------------------------------------------------------


class ExportItem(_Strict):
    """One thing the user must confirm before exporting."""

    kind: Literal["danger_flag", "unconfirmed_number", "placeholder"]
    bullet_id: str | None = None  # "summary" for the summary
    code: str | None = None  # the flag code, when it comes from a flag
    message: str
    text: str = ""  # the bullet text, so the dialog can show it


class ExportCheck(_Strict):
    items: list[ExportItem]
    draft: bool  # an unconfirmed number or placeholder remains: the file name gets _DRAFT
    overflows: bool  # the page is over one page: export is refused whatever the answer
    needs_confirmation: bool
    file_name: str


class ExportResult(_Strict):
    status: Literal["exported", "needs_confirmation", "refused"]
    check: ExportCheck
    file_name: str | None = None  # set only when exported
    path: str | None = None
    decisions_path: str | None = None
    message: str = ""
