"""Runs the stages in order and writes the run log.

parse_jd -> rank + select -> rewrite -> build pool -> render + fit. State passes between stages
as saved JSON in `output/runs/<timestamp>/`. The pasted JD is written to `jd.txt` before anything
else runs, so a failure never loses it. A failing stage raises `StageError` naming the stage;
`cancel()` is checked before each step and raises `PipelineCancelled`.

The fit pool comes from one wide rewrite: the starting selection plus `selection.reserve_entries`
more entries per section. The page starts with the starting selection's bullets, and the fit loop
may add the reserve ones. Nothing here writes or edits bullet text.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from app.config import Config
from app.llm import LLMClient
from app.models import (
    FitPool,
    ParsedJD,
    PoolBullet,
    PoolEntry,
    Profile,
    Ranking,
    ResumeBullet,
    ResumeContent,
    ResumeEntry,
    ResumeSection,
    RewriteResult,
    RunResult,
    Selection,
    ValidationReport,
)
from app.pipeline.coverage import build_report, fact_covers
from app.pipeline.parse_jd import parse_jd
from app.pipeline.rank import rank, select
from app.pipeline.render import fit, render, summary_lines
from app.pipeline.rewrite import rewrite
from app.pipeline.skills import drop_least_relevant, order_tech, tailor_skills
from app.pipeline.summary import check_summary, write_summary
from app.pipeline.validate import check_verbs
from app.runs import RUN_FILE, RunStore

__all__ = ["STEP_NAMES", "PipelineCancelled", "StageError", "run_pipeline"]

STEP_NAMES = (
    "Reading job description",
    "Selecting entries",
    "Rewriting bullets",
    "Rendering PDF",
    "Writing summary",
)


class StageError(Exception):
    """A stage failed. Carries the stage name and the pasted JD so nothing is lost."""

    def __init__(self, stage: str, cause: BaseException, jd_text: str, run_dir: str = ""):
        self.stage = stage
        self.cause = cause
        self.jd_text = jd_text
        self.run_dir = run_dir
        kept = f" Your job description is saved in {run_dir}." if run_dir else ""
        super().__init__(f"Stage '{stage}' failed: {cause}{kept}")


class PipelineCancelled(Exception):
    """cancel() returned True between two steps."""

    def __init__(self, before: str):
        self.before = before
        super().__init__(f"Run cancelled before '{before}'.")


# ---- building the starting content and the fit pool --------------------------------


def _entry_header(
    section: str, entry: Any, jd: ParsedJD | None = None, cfg: Config | None = None
) -> ResumeEntry:
    """Header fields of an entry, copied from the profile by code. With a JD, a project's tech line
    is ordered by relevance and leaves out generic items the JD does not name."""
    if section == "education":
        degree = entry.degree
        if entry.expected and "expected" not in degree.lower():
            degree += " (Expected)"
        return ResumeEntry(
            id=entry.id,
            title=entry.institution,
            location=entry.location,
            start=entry.start,
            end=entry.end,
            subtitle=degree,
        )
    if section == "experience":
        return ResumeEntry(
            id=entry.id,
            title=entry.organization,
            location=entry.location,
            start=entry.start,
            end=entry.end or "present",
            subtitle=entry.role,
        )
    return ResumeEntry(
        id=entry.id,
        title=entry.name,
        start=entry.start,
        end=entry.end or ("present" if entry.in_progress else None),
        subtitle=", ".join(order_tech(entry.tech, jd, cfg) if jd and cfg else entry.tech),
        repo_url=entry.repo_url,
    )


def _slot_text(cfg: Config) -> str:
    return ("Placeholder " * cfg.content.max_summary_chars)[: cfg.content.max_summary_chars].strip()


def _with_summary(content: ResumeContent, text: str | None) -> ResumeContent:
    """The page with the summary section's text replaced, or the section removed if no text."""
    sections = []
    for s in content.sections:
        if s.kind != "summary":
            sections.append(s)
        elif text:
            sections.append(s.model_copy(update={"text": text}))
    return content.model_copy(update={"sections": sections})


def _make_room_with_skills(fitted: Any, pool: FitPool, jd: ParsedJD, cfg: Config) -> Any:
    """Last resort when the fit loop still ends over the page (every required minimum kept):
    drop the least relevant skill items one at a time until the page fits, then fit again.
    Skills are otherwise never dropped."""
    if fitted.rendered.fill <= cfg.fit.fill_max:
        return fitted
    content = fitted.content
    section = next((s for s in content.sections if s.kind == "skills" and s.skills), None)
    if section is None:
        return fitted
    skills, fill = section.skills, fitted.rendered.fill
    while fill > cfg.fit.fill_max:
        fewer = drop_least_relevant(skills, jd, cfg)
        if fewer is None:
            break
        skills = fewer
        content = _with_skills(content, skills)
        fill = render(content, cfg, entry_spacing_pt=fitted.spacing_pt).fill
    if skills == section.skills:
        return fitted
    return fit(content, pool, cfg)


def _with_skills(content: ResumeContent, skills: list) -> ResumeContent:
    sections = [
        s.model_copy(update={"skills": skills}) if s.kind == "skills" else s
        for s in content.sections
    ]
    return content.model_copy(update={"sections": sections})


def _build_content(
    profile: Profile,
    ranking: Ranking,
    start: Selection,
    wide: Selection,
    result: RewriteResult,
    cfg: Config,
    jd: ParsedJD,
) -> tuple[ResumeContent, FitPool]:
    entries = {
        e.id: (section, e)
        for section, items in (
            ("education", profile.education),
            ("experience", profile.experience),
            ("projects", profile.projects),
        )
        for e in items
    }
    fact_score = {f.id: f.score for f in ranking.facts}
    entry_score = {e.id: e.score for e in ranking.entries}
    start_facts = {se.entry_id: set(se.fact_ids) for s in start.sections for se in s.entries}
    by_entry: dict[str, list] = {}
    for b in result.rewrite.bullets:
        by_entry.setdefault(b.entry_id, []).append(b)

    pool_entries: list[PoolEntry] = []
    start_bullets: dict[str, list[ResumeBullet]] = {}
    for sec in wide.sections:
        for se in sec.entries:
            section, entry = entries[se.entry_id]
            bullets = []
            starting = []
            for b in by_entry.get(se.entry_id, []):
                rb = ResumeBullet(
                    id=b.id, text=b.text, bold_phrases=b.bold_phrases, fact_ids=b.fact_ids
                )
                score = max((fact_score.get(f, 0.0) for f in b.fact_ids), default=0.0)
                bullets.append(PoolBullet(bullet=rb, score=score))
                if se.entry_id in start_facts and set(b.fact_ids) <= start_facts[se.entry_id]:
                    starting.append(rb)
            pool_entries.append(
                PoolEntry(
                    section=section,
                    entry=_entry_header(section, entry, jd, cfg),
                    score=entry_score.get(se.entry_id, 0.0),
                    bullets=bullets,
                )
            )
            start_bullets[se.entry_id] = starting
    pool = FitPool(entries=pool_entries)

    sections: list[ResumeSection] = []
    for sec in start.sections:
        if sec.kind == "summary":
            # Stand-in that takes the room of a full-length summary while the page is fitted.
            # The real summary is written last from the final page and replaces it.
            sections.append(ResumeSection(kind="summary", text=_slot_text(cfg)))
        elif sec.kind == "skills":
            sections.append(
                ResumeSection(kind="skills", skills=tailor_skills(profile.skills, jd, cfg))
            )
        else:
            chosen = []
            for se in sec.entries:
                header = _entry_header(sec.kind, entries[se.entry_id][1], jd, cfg)
                bullets = start_bullets.get(se.entry_id, [])
                if bullets or sec.kind == "education":
                    chosen.append(header.model_copy(update={"bullets": bullets}))
            if chosen:
                sections.append(ResumeSection(kind=sec.kind, entries=chosen))
    return ResumeContent(basics=profile.basics, sections=sections), pool


# ---- the run -----------------------------------------------------------------------


def run_pipeline(
    jd_text: str,
    profile: Profile,
    llm: LLMClient,
    cfg: Config,
    on_step: Callable[[str], None] | None = None,
    cancel: Callable[[], bool] | None = None,
    store: RunStore | None = None,
) -> RunResult:
    """Pasted JD in, fitted one-page resume out. Raises StageError or PipelineCancelled."""
    if not jd_text or not jd_text.strip():
        raise ValueError("The job description is empty.")
    store = store or RunStore(cfg.paths.runs_dir)
    run_id = store.create()
    run_dir = str(store.current_dir)
    store.save("jd.txt", jd_text)  # first, so a failure never loses it

    def step(index: int) -> None:
        if cancel is not None and cancel():
            raise PipelineCancelled(STEP_NAMES[index])
        if on_step is not None:
            on_step(STEP_NAMES[index])

    def stage(name: str, fn: Callable[[], Any]) -> Any:
        try:
            return fn()
        except Exception as exc:
            raise StageError(name, exc, jd_text, run_dir) from exc

    step(0)
    jd = stage("parse_jd", lambda: parse_jd(jd_text, llm, cfg))
    store.save("parsed_jd.json", jd)

    step(1)
    ranking = stage("rank", lambda: rank(jd, profile, llm, cfg))
    start = select(ranking, profile, cfg)
    wide = select(ranking, profile, cfg, reserve=True)
    store.save("ranking.json", ranking)
    store.save(
        "selection.json", {"starting": start.model_dump(), "with_reserve": wide.model_dump()}
    )

    step(2)
    result = stage("rewrite", lambda: rewrite(wide, jd, profile, llm, cfg))
    store.save("rewrite.json", result.rewrite)
    store.save(
        "validation.json",
        {**result.report.model_dump(), "notes": result.notes},
    )

    step(3)

    def render_stage() -> tuple[ResumeContent, FitPool, Any]:
        content, pool = _build_content(profile, ranking, start, wide, result, cfg, jd)
        return content, pool, fit(content, pool, cfg)

    _, pool, fitted = stage("render", render_stage)
    fitted = stage("skills", lambda: _make_room_with_skills(fitted, pool, jd, cfg))

    # ---- stage 3b: the summary, written last from the final page only
    step(4)
    slot = any(s.kind == "summary" for s in fitted.content.sections)
    if slot:

        def measure(text: str) -> int:
            return summary_lines(text, profile.basics, cfg)

        def summary_stage() -> tuple[Any, Any, list[str]]:
            sres = write_summary(fitted.content, jd, profile, llm, cfg, measure)
            summary, notes = sres.summary, list(sres.notes)
            report = sres.report
            final = fitted
            for _ in range(2):  # a re-fit may change the page; re-check the summary against it
                final = fit(
                    _with_summary(final.content, summary.text if summary else None), pool, cfg
                )
                if summary is None:
                    break
                again = check_summary(summary, final.content, profile, cfg, measure)
                if not again.rejects:
                    report = again
                    break
                notes.append("The page changed after the summary was written; dropped it.")
                summary, report = None, ValidationReport()
            return summary, (final, report), notes

        summary, (fitted, srep), snotes = stage("summary", summary_stage)
        result = result.model_copy(
            update={
                "rewrite": result.rewrite.model_copy(update={"summary": summary}),
                "report": result.report.model_copy(
                    update={"flags": [*result.report.flags, *srep.flags]}
                ),
                "notes": [*result.notes, *snotes],
            }
        )
        store.save("rewrite.json", result.rewrite)
        store.save("validation.json", {**result.report.model_dump(), "notes": result.notes})
    # An opening verb may start only `validation.verb_max_uses` bullets on the finished page.
    page_bullets = [
        (b.id, b.text) for s in fitted.content.sections for e in s.entries for b in e.bullets
    ]
    have = {(f.bullet_id, f.code) for f in result.report.flags}
    extra = [f for f in check_verbs(page_bullets, cfg) if (f.bullet_id, f.code) not in have]
    if extra:
        result = result.model_copy(
            update={
                "report": result.report.model_copy(update={"flags": [*result.report.flags, *extra]})
            }
        )
        store.save("validation.json", {**result.report.model_dump(), "notes": result.notes})
    store.save("resume.html", fitted.rendered.html)
    pdf_path = store.save("resume.pdf", fitted.rendered.pdf)
    html_path = store.current_dir / "resume.html"

    # coverage.json: which bullets on the final page cover each JD requirement (F5)
    report = build_report(
        ranking.coverage,
        fact_covers(profile, ranking.coverage, cfg),
        [
            (b.id, b.fact_ids)
            for s in fitted.content.sections
            if s.kind in ("experience", "projects")
            for e in s.entries
            for b in e.bullets
        ],
    )
    store.save("coverage.json", report)
    warnings = [f"{f.code}: {f.message}" for f in ranking.flags] + list(fitted.warnings)
    if report.uncovered:
        warnings.append(
            "UNCOVERED: no bullet on this page covers " + ", ".join(report.uncovered) + "."
        )
    run = RunResult(
        run_id=run_id,
        run_dir=run_dir,
        jd_text=jd_text,
        jd=jd,
        ranking=ranking,
        selection=start,
        rewrite=result,
        pool=pool,
        content=fitted.content,
        fill=fitted.rendered.fill,
        pages=fitted.rendered.pages,
        spacing_pt=fitted.spacing_pt,
        iterations=fitted.iterations,
        changes=fitted.changes,
        flags=list(ranking.flags),
        warnings=warnings,
        html_path=str(html_path),
        pdf_path=str(pdf_path),
    )
    store.save(RUN_FILE, run)
    return run
