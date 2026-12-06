"""F2 at pipeline level: the summary is the last model call and replaces a stand-in on the page."""


import pytest

import tests.test_orchestrator as orch
from tests.test_orchestrator import ScriptedBackend
from tests.test_rank import reply

WITH_SUMMARY = reply(
    include_summary=True,
    section_order=[
        {"section": "summary", "reason": "first"},
        {"section": "skills", "reason": "tools"},
        {"section": "experience", "reason": "match"},
        {"section": "projects", "reason": "support"},
        {"section": "education", "reason": "degree"},
    ],
)


@pytest.fixture
def summary_on(monkeypatch):
    monkeypatch.setattr(orch, "rank_reply", lambda: WITH_SUMMARY)


def summary_section(run):
    return next((s for s in run.content.sections if s.kind == "summary"), None)


class BadSummary(ScriptedBackend):
    @staticmethod
    def _summary(prompt):
        return {
            "text": "Engineer with mobile and vector databases experience.",
            "fact_ids": ["acme-intern-1"],
        }

