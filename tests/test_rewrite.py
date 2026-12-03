"""Stage 3 tests: rewrite() with fake and recorded model replies. No network."""

import json
from pathlib import Path

import pytest

from app.config import load_config
from app.llm import LLMClient, RecordedLLM, recording_path
from app.models import RewriteResult, SelectedEntry, SelectedSection, Selection
from app.pipeline.rewrite import rewrite
from app.profile import load_profile
from tests.jd_sample import parsed_jd

CFG = load_config()
ROOT = Path(__file__).resolve().parent.parent
PROFILE = load_profile(ROOT / "fixtures" / "profile.sample.json", CFG)
JD = parsed_jd()

B1 = (
    "Built REST endpoints for an internal inventory service, cutting stock lookups from "
    "15 minutes to under 1 minute by using FastAPI and PostgreSQL."
)
B2 = "Wrote automated tests for the order API, raising test coverage from 40% to 85% by using Pytest."
B3 = "Fixed bugs reported by the support team in the invoice export by tracing each report to its cause."
T1 = (
    "Built a kanban web app with drag-and-drop cards and user accounts, used by 25 classmates "
    "during one semester by using React and Flask."
)


def sel(include_summary=False):
    """acme-intern facts 1-3, taskboard facts 1-2, education fact 1."""
    return Selection(
        include_summary=include_summary,
        sections=[
            SelectedSection(
                kind="experience",
                reason="r",
                entries=[
                    SelectedEntry(
                        entry_id="acme-intern",
                        section="experience",
                        score=0.9,
                        fact_ids=["acme-intern-1", "acme-intern-2", "acme-intern-3"],
                    )
                ],
            ),
            SelectedSection(
                kind="projects",
                reason="r",
                entries=[
                    SelectedEntry(
                        entry_id="taskboard",
                        section="projects",
                        score=0.7,
                        fact_ids=["taskboard-1", "taskboard-2"],
                    )
                ],
            ),
            SelectedSection(
                kind="education",
                reason="r",
                entries=[
                    SelectedEntry(
                        entry_id="edu-state-u",
                        section="education",
                        score=0.5,
                        fact_ids=["edu-state-u-1"],
                    )
                ],
            ),
        ],
    )


def bullet(entry, facts, text, bold=()):
    return {"entry_id": entry, "fact_ids": list(facts), "text": text, "bold_phrases": list(bold)}


GOOD = [
    bullet("acme-intern", ["acme-intern-1"], B1, ["15 minutes"]),
    bullet("acme-intern", ["acme-intern-2"], B2, ["85%"]),
    bullet("taskboard", ["taskboard-1"], T1, ["25 classmates"]),
]


def reply(bullets=GOOD, summary=None, suggestions=()):
    data = {"bullets": list(bullets), "suggestions": list(suggestions)}
    if summary is not None:
        data["summary"] = summary
    return data


class FakeBackend:
    def __init__(self, *script):
        self.script = list(script)
        self.prompts = []
        self.schemas = []

    def generate(self, model, prompt, schema, temperature, timeout):
        self.prompts.append(prompt)
        self.schemas.append(schema)
        return json.dumps(self.script.pop(0))

    @staticmethod
    def is_transient(exc):
        return False


def run(*script, selection=None, profile=PROFILE):
    backend = FakeBackend(*script)
    llm = LLMClient(CFG, backend=backend, sleep=lambda s: None)
    return rewrite(selection or sel(), JD, profile, llm, CFG), backend


def codes(result, bullet_id=None):
    return [f.code for f in result.report.flags if bullet_id in (None, f.bullet_id)]


# ---- shape -------------------------------------------------------------------------


def test_returns_cited_bullets_with_ids_and_the_validator_report():
    result, backend = run(reply())
    assert isinstance(result, RewriteResult)
    ids = [b.id for b in result.rewrite.bullets]
    assert ids == ["acme-intern-b1", "acme-intern-b2", "taskboard-b1"]
    first = result.rewrite.bullets[0]
    assert first.entry_id == "acme-intern" and first.fact_ids == ["acme-intern-1"]
    assert first.text == B1 and first.bold_phrases == ["15 minutes"]
    assert result.report.rejects == [] and codes(result) == []
    assert len(backend.prompts) == 1  # nothing to regenerate


def test_suggestions_are_returned_not_put_in_bullets():
    result, _ = run(reply(suggestions=["Mention the on-call rota if you can source it."]))
    assert result.rewrite.suggestions == ["Mention the on-call rota if you can source it."]


def test_summary_only_when_the_selection_asks_for_one():
    summary = {
        "text": "Backend-focused student who built REST endpoints.",
        "fact_ids": ["acme-intern-1"],
    }
    on, backend = run(reply(summary=summary), selection=sel(include_summary=True))
    assert on.rewrite.summary is not None and on.rewrite.summary.fact_ids == ["acme-intern-1"]
    assert "SUMMARY" in backend.prompts[0]
    off, backend = run(reply(summary=summary))
    assert off.rewrite.summary is None
    assert any("summary" in n for n in off.notes)
    assert "Do not write a summary" in backend.prompts[0]


def test_summary_citing_an_unselected_fact_is_regenerated_then_dropped():
    bad = {"text": "Built REST endpoints.", "fact_ids": ["campus-it-1"]}  # real fact, not selected
    result, backend = run(reply(summary=bad), reply(summary=bad), selection=sel(True))
    assert result.rewrite.summary is None
    assert len(backend.prompts) == 2
    assert any("summary" in n.lower() for n in result.notes)


# ---- the prompt --------------------------------------------------------------------


def test_prompt_has_only_selected_facts_the_jd_and_the_rules():
    _, backend = run(reply())
    prompt = backend.prompts[0]
    assert "Built REST endpoints for an internal inventory service." in prompt  # selected fact
    assert "Resolved walk-in and phone tickets" not in prompt  # campus-it was not selected
    assert "Fixed bugs reported by the support team" in prompt
    assert "Backend Engineer" in prompt and "FastAPI or Flask" in prompt  # parsed JD
    for rule in (
        CFG.content.placeholder,
        "past-tense action verb",
        "No first person",
        "Never invent a number",
        "only where it truthfully",
        "suggestions",
        "the fact wins",
    ):
        assert rule in prompt
    assert str(CFG.content.max_bullet_chars) in prompt


def test_prompt_includes_trimmed_readme_for_projects_only():
    _, backend = run(reply())
    prompt = backend.prompts[0]
    assert "A kanban board web app for student teams." in prompt
    assert "npm install" not in prompt  # the trimmer drops the install section


def test_prompt_has_no_contact_details():
    _, backend = run(reply())
    prompt = backend.prompts[0]
    for secret in (PROFILE.basics.phone, PROFILE.basics.email, "example.com", "http", "@"):
        assert secret not in prompt


# ---- the model invents things (never silently kept) --------------------------------


def invented(text):
    return reply([bullet("acme-intern", ["acme-intern-1"], text)])


def test_invented_number_is_flagged_not_in_source_from_a_recorded_reply(tmp_path):
    """Record a reply that invents '92 servers', then replay it through RecordedLLM."""
    bad = invented(
        "Built REST endpoints for an inventory service across 92 servers by using FastAPI."
    )
    _, backend = run(bad)  # capture the real prompt and schema
    path = recording_path(tmp_path, "rewrite", backend.prompts[0], backend.schemas[0])
    path.write_text(json.dumps({"stage": "rewrite", "response": bad}), encoding="utf-8")

    result = rewrite(sel(), JD, PROFILE, RecordedLLM(tmp_path), CFG)
    flags = [f for f in result.report.flags if f.code == "NOT_IN_SOURCE"]
    assert flags and flags[0].severity == "danger" and "92" in flags[0].items
    assert "92 servers" in result.rewrite.bullets[0].text  # kept and shown, not silently fixed


def test_invented_tool_is_flagged():
    result, _ = run(invented("Built REST endpoints for an inventory service by using Kubernetes."))
    assert "NOT_IN_SOURCE" in codes(result)


def test_missing_metric_placeholder_is_flagged_no_metric():
    text = (
        "Fixed bugs reported by the support team by tracing each report, saving [ADD METRIC] hours."
    )
    result, _ = run(reply([bullet("acme-intern", ["acme-intern-3"], text)]))
    assert "NO_METRIC" in codes(result)


# ---- rejected bullets: regenerate once ---------------------------------------------


def test_uncited_bullet_is_regenerated_once_and_replaced():
    first = reply([GOOD[0], bullet("acme-intern", [], B2), GOOD[2]])
    second = reply([GOOD[1]])
    result, backend = run(first, second)
    assert len(backend.prompts) == 2
    assert "SECOND TRY" in backend.prompts[1]
    assert "Resolved walk-in" not in backend.prompts[1]
    assert [b.id for b in result.rewrite.bullets] == [
        "acme-intern-b1",
        "acme-intern-b2",
        "taskboard-b1",
    ]
    assert result.rewrite.bullets[1].fact_ids == ["acme-intern-2"]
    assert result.report.rejects == []
    assert any("regenerated once" in n for n in result.notes)


def test_still_rejected_after_one_retry_is_dropped_never_a_third_call():
    bad = bullet("acme-intern", [], B2)
    result, backend = run(reply([GOOD[0], bad]), reply([bad]))
    assert len(backend.prompts) == 2
    assert [b.id for b in result.rewrite.bullets] == ["acme-intern-b1"]
    assert result.report.rejects == []
    assert any("dropped" in n for n in result.notes)


def test_fact_of_another_entry_is_rejected_and_regenerated():
    wrong = bullet("acme-intern", ["taskboard-1"], B1)
    result, backend = run(reply([wrong]), reply([GOOD[0]]))
    assert len(backend.prompts) == 2
    assert result.rewrite.bullets[0].fact_ids == ["acme-intern-1"]


def test_citing_a_real_fact_that_was_not_selected_is_rejected():
    outside = bullet(
        "campus-it", ["campus-it-1"], "Resolved tickets for students by using the help desk queue."
    )
    result, _ = run(reply([GOOD[0], outside]), reply([]))
    assert "campus-it" not in [b.entry_id for b in result.rewrite.bullets]
    assert any("not selected" in n for n in result.notes)


def test_unknown_fact_id_is_rejected_not_kept():
    ghost = bullet("acme-intern", ["acme-intern-99"], B1)
    result, _ = run(reply([ghost]), reply([]))
    assert result.rewrite.bullets == []


def test_regeneration_failure_keeps_the_first_answer():
    from app.llm import LLMBadResponse

    class Failing(FakeBackend):
        def generate(self, *a):
            if self.script:
                return super().generate(*a)
            raise ValueError("boom")

    backend = Failing(reply([GOOD[0], bullet("acme-intern", [], B2)]))
    llm = LLMClient(CFG, backend=backend, sleep=lambda s: None)
    try:
        result = rewrite(sel(), JD, PROFILE, llm, CFG)
    except LLMBadResponse:  # pragma: no cover
        pytest.fail("a failed retry must not lose the first answer")
    assert [b.id for b in result.rewrite.bullets] == ["acme-intern-b1"]
    assert any("Regeneration failed" in n for n in result.notes)


# ---- limits ------------------------------------------------------------------------


def test_more_bullets_than_selected_facts_are_cut():
    many = [bullet("taskboard", ["taskboard-1"], T1)] * 5
    result, _ = run(reply(GOOD[:2] + many))
    assert len([b for b in result.rewrite.bullets if b.entry_id == "taskboard"]) == 2
    assert any("taskboard" in n for n in result.notes)


def test_bold_phrases_are_capped_by_config():
    b = bullet(
        "acme-intern", ["acme-intern-1"], B1, ["15 minutes", "1 minute", "FastAPI", "PostgreSQL"]
    )
    result, _ = run(reply([b]))
    assert len(result.rewrite.bullets[0].bold_phrases) == CFG.content.max_bold_phrases_per_bullet


def test_an_empty_selection_makes_no_model_call():
    backend = FakeBackend()
    llm = LLMClient(CFG, backend=backend, sleep=lambda s: None)
    result = rewrite(Selection(sections=[], include_summary=False), JD, PROFILE, llm, CFG)
    assert result.rewrite.bullets == [] and backend.prompts == []


# ---- a saved real reply ------------------------------------------------------------


def test_rewrite_from_a_recorded_reply_works_alone():
    """Uses the saved reply in tests/recorded/; no key, no network."""
    result = rewrite(
        sel(include_summary=True), JD, PROFILE, RecordedLLM(CFG.paths.recorded_dir), CFG
    )
    assert result.rewrite.bullets
    assert all(b.fact_ids and b.id for b in result.rewrite.bullets)
    assert result.report.rejects == []


# ---- the report always describes the final bullets ---------------------------------


def test_report_equals_a_fresh_validate_of_the_final_bullets():
    from app.pipeline.validate import validate

    bad = bullet("acme-intern", [], B2)
    cases = [run(reply())[0], run(reply([GOOD[0], bad]), reply([bad]))[0]]  # clean, retry+drop
    for result in cases:
        assert result.report == validate(result.rewrite, PROFILE, CFG)


def test_a_regenerated_bullet_that_invents_a_number_is_still_flagged():
    first = reply([GOOD[0], bullet("acme-intern", [], B2)])
    second = reply(
        [
            bullet(
                "acme-intern",
                ["acme-intern-2"],
                "Wrote automated tests for the order API, raising coverage to 99% by using Pytest.",
            )
        ]
    )
    result, backend = run(first, second)
    assert len(backend.prompts) == 2
    flags = [f for f in result.report.flags if f.code == "NOT_IN_SOURCE"]
    assert flags and flags[0].bullet_id == "acme-intern-b2"


def test_a_summary_with_an_invented_number_is_flagged_and_kept_visible():
    summary = {
        "text": "Engineer who built services used by 500 teams.",
        "fact_ids": ["acme-intern-1"],
    }
    result, _ = run(reply(summary=summary), selection=sel(True))
    assert result.rewrite.summary is not None
    assert any(f.code == "NOT_IN_SOURCE" and f.bullet_id == "summary" for f in result.report.flags)


def test_a_summary_rejected_once_and_valid_on_the_retry_is_kept():
    bad = {"text": "Built REST endpoints.", "fact_ids": []}
    good = {
        "text": "Student who built REST endpoints for an inventory service.",
        "fact_ids": ["acme-intern-1"],
    }
    result, backend = run(reply(summary=bad), reply([], summary=good), selection=sel(True))
    assert len(backend.prompts) == 2
    assert result.rewrite.summary is not None and result.rewrite.summary.fact_ids == [
        "acme-intern-1"
    ]


def test_a_bullet_for_an_unselected_entry_is_dropped_with_no_extra_call():
    stray = bullet(
        "campus-it", ["campus-it-1"], "Resolved tickets for students by using the help desk queue."
    )
    result, backend = run(reply(GOOD + [stray]))
    assert len(backend.prompts) == 1
    assert "campus-it" not in [b.entry_id for b in result.rewrite.bullets]
    assert any("campus-it" in n for n in result.notes)


def test_a_selected_summary_the_model_did_not_write_is_noted():
    result, _ = run(reply(), selection=sel(include_summary=True))
    assert result.rewrite.summary is None
    assert any("wrote none" in n for n in result.notes)
