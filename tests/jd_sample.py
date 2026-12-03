"""A short fictional job description for tests."""

JD_TEXT = """Backend Engineer, Orbit Labs (mid-level)

About the role
You will build and maintain the REST APIs behind our scheduling product.

Responsibilities
- Design and build REST endpoints in Python.
- Write automated tests and review code.
- Work with the support team to fix customer-reported bugs.

Requirements
- 2+ years of Python
- Experience with FastAPI or Flask
- Strong SQL skills (PostgreSQL)

Nice to have
- Docker
- Experience with Kubernetes
"""


def parsed_jd():
    """What parse_jd returns for JD_TEXT, written out so rank tests do not depend on stage 1."""
    from app.models import ParsedJD

    return ParsedJD(
        role="Backend Engineer",
        company="Orbit Labs",
        seniority="mid-level",
        required_skills=["Python", "FastAPI or Flask", "SQL (PostgreSQL)"],
        preferred_skills=["Docker", "Kubernetes"],
        keywords=["REST", "automated tests", "Python"],
        responsibilities=["Build REST endpoints", "Write automated tests", "Fix customer bugs"],
    )
