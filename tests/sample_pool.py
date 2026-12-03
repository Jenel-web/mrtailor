"""A hard-coded, fictional fit pool: ranked entries with ranked bullets."""

from app.models import (
    FitPool,
    PoolBullet,
    PoolEntry,
    ResumeBullet,
    ResumeContent,
    ResumeEntry,
)
from tests.sample_resume import make_resume

_LONG = (
    "Built and documented a service that handled requests for the whole team, as measured by "
    "fewer manual steps, by writing clear code and tests for every endpoint {n}."
)
_SHORT = "Wrote automated tests for module number {n}."


def _bullets(prefix: str, count: int, top_score: float) -> list[PoolBullet]:
    return [
        PoolBullet(
            bullet=ResumeBullet(
                id=f"{prefix}-b{i}",
                text=(_SHORT if i % 4 == 0 else _LONG).format(n=i),
                fact_ids=[f"{prefix}-{i}"],
            ),
            score=round(top_score - i * 0.02, 3),
        )
        for i in range(1, count + 1)
    ]


def _entry(eid, section, title, score, n_bullets, **kw) -> PoolEntry:
    return PoolEntry(
        section=section,
        entry=ResumeEntry(id=eid, title=title, **kw),
        score=score,
        bullets=_bullets(eid, n_bullets, score),
    )


def make_pool(many: bool = True) -> FitPool:
    entries = [
        _entry(
            "edu",
            "education",
            "Sample State University",
            1.0,
            0,
            location="Austin, TX",
            start="2021-08",
            end="2025-05",
            subtitle="B.S. in Computer Science",
        ),
        _entry(
            "acme",
            "experience",
            "Acme Software",
            0.9,
            6 if many else 3,
            location="Austin, TX",
            start="2024-06",
            end="2024-08",
            subtitle="Software Engineering Intern",
        ),
        _entry(
            "helpdesk",
            "experience",
            "IT Help Desk",
            0.6,
            4 if many else 2,
            location="Austin, TX",
            start="2022-09",
            end="present",
            subtitle="Help Desk Assistant",
        ),
        _entry(
            "taskboard",
            "projects",
            "TaskBoard",
            0.8,
            4 if many else 2,
            start="2024-01",
            end="2024-04",
            subtitle="React, Flask, SQLite",
        ),
        _entry(
            "datawatch",
            "projects",
            "DataWatch",
            0.5,
            4 if many else 2,
            start="2024-09",
            end="present",
            subtitle="Python, Pandas, Docker",
        ),
        _entry(
            "quizbot",
            "projects",
            "QuizBot",
            0.4,
            3 if many else 2,
            start="2023-03",
            end="2023-05",
            subtitle="Python, SQLite",
        ),
    ]
    return FitPool(entries=entries)


def content_from_pool(pool: FitPool, per_entry: dict[str, int]) -> ResumeContent:
    """Starting content: the top `per_entry[id]` bullets (by score) of the listed entries."""
    base = make_resume()
    sections = {s.kind: s for s in base.sections if s.kind in ("skills",)}
    out = [sections["skills"]]
    for kind in ("education", "experience", "projects"):
        entries = []
        for pe in pool.entries:
            if pe.section != kind or pe.entry.id not in per_entry:
                continue
            top = sorted(pe.bullets, key=lambda b: -b.score)[: per_entry[pe.entry.id]]
            keep = {b.bullet.id for b in top}
            entries.append(
                pe.entry.model_copy(
                    update={"bullets": [b.bullet for b in pe.bullets if b.bullet.id in keep]}
                )
            )
        if entries:
            out.append(base.sections[0].model_copy(update={"kind": kind, "entries": entries}))
    return base.model_copy(update={"sections": out})
