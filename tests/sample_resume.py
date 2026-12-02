"""A hard-coded, fictional ResumeContent for render tests."""

from app.models import (
    Basics,
    Link,
    ResumeBullet,
    ResumeContent,
    ResumeEntry,
    ResumeSection,
    SkillGroup,
)


def make_resume(extra_bullets: int = 0) -> ResumeContent:
    exp_bullets = [
        ResumeBullet(
            text="Built REST endpoints for an internal inventory service, as measured by "
            "lookup time falling from 15 minutes to under 1 minute, using FastAPI.",
            bold_phrases=["15 minutes", "under 1 minute", "FastAPI"],
        ),
        ResumeBullet(
            text="Raised test coverage from 40% to 85% by writing Pytest suites for the order API.",
            bold_phrases=["85%"],
        ),
        ResumeBullet(
            text="Fixed invoice export bugs reported by support, with [ADD METRIC] fewer tickets.",
        ),
    ]
    exp_bullets += [
        ResumeBullet(text=f"Extra bullet number {i} written for fit testing.")
        for i in range(extra_bullets)
    ]
    return ResumeContent(
        basics=Basics(
            name="Alex Rivera",
            location="Austin, TX",
            phone="555-010-0142",
            email="alex.rivera@example.com",
            links=[
                Link(label="LinkedIn", url="https://linkedin.example.com/in/alex-sample"),
                Link(label="GitHub", url="https://github.example.com/alex-sample"),
            ],
        ),
        sections=[
            ResumeSection(
                kind="education",
                entries=[
                    ResumeEntry(
                        title="Sample State University",
                        location="Austin, TX",
                        start="2021-08",
                        end="2025-05",
                        subtitle="B.S. in Computer Science",
                    )
                ],
            ),
            ResumeSection(
                kind="skills",
                skills=[
                    SkillGroup(category="Languages", items=["Python", "JavaScript", "SQL"]),
                    SkillGroup(category="Tools", items=["Git", "Docker", "PostgreSQL"]),
                ],
            ),
            ResumeSection(
                kind="experience",
                entries=[
                    ResumeEntry(
                        title="Acme Software",
                        location="Austin, TX",
                        start="2024-06",
                        end="2024-08",
                        subtitle="Software Engineering Intern",
                        bullets=exp_bullets,
                    ),
                    ResumeEntry(
                        title="Sample State University IT Help Desk",
                        location="Austin, TX",
                        start="2022-09",
                        end="present",
                        subtitle="Help Desk Assistant",
                        bullets=[ResumeBullet(text="Resolved walk-in and phone tickets.")],
                    ),
                ],
            ),
            ResumeSection(
                kind="projects",
                entries=[
                    ResumeEntry(
                        title="TaskBoard",
                        start="2024-01",
                        end="2024-04",
                        subtitle="React, Flask, SQLite",
                        repo_url="https://github.example.com/alex-sample/taskboard",
                        bullets=[
                            ResumeBullet(
                                text="Built a kanban web app used by 25 classmates.",
                                bold_phrases=["25 classmates", "not present", "kanban", "web"],
                            )
                        ],
                    )
                ],
            ),
        ],
    )
