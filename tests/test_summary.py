"""Stage 3b: the summary is written last, from the final page only (F2)."""

import json
from pathlib import Path

import pytest

from app.config import load_config
from app.llm import LLMClient
from app.models import ResumeBullet, ResumeContent, ResumeEntry, ResumeSection, SkillGroup
from app.pipeline.render import summary_lines
from app.pipeline.summary import check_summary, page_facts, write_summary
from app.profile import PrivacyError, load_profile
from tests.jd_sample import parsed_jd
from tests.test_rank import FakeBackend

CFG = load_config()
ROOT = Path(__file__).resolve().parent.parent
PROFILE = load_profile(ROOT / "fixtures" / "profile.sample.json", CFG)
JD = parsed_jd()


def page(extra_bullet: bool = True) -> ResumeContent:
    """A final page: one experience entry (Python, FastAPI, tests) and one project."""
    bullets = [
        ResumeBullet(
            id="acme-intern-b1",
            text="Built REST endpoints for an inventory service using FastAPI.",
            fact_ids=["acme-intern-1"],
        )
    ]
    if extra_bullet:
        bullets.append(
            ResumeBullet(
                id="acme-intern-b2",
                text="Wrote automated tests for the order API, raising coverage from 40% to 85%.",
                fact_ids=["acme-intern-2"],
            )
        )
    return ResumeContent(
        basics=PROFILE.basics,
        sections=[
            ResumeSection(
                kind="skills", skills=[SkillGroup(category="Languages", items=["Python", "SQL"])]
            ),
            ResumeSection(
                kind="experience",
                entries=[
                    ResumeEntry(
                        id="acme-intern",
                        title="Acme Software",
                        subtitle="Software Engineering Intern",
                        bullets=bullets,
                    )
                ],
            ),
        ],
    )


GOOD = {
    "text": "Software Engineering Intern with Python and FastAPI experience who built REST endpoints and wrote automated tests.",
    "fact_ids": ["acme-intern-1", "acme-intern-2"],
}


def go(*replies, content=None, measure=None):
    backend = FakeBackend(*replies)
    llm = LLMClient(CFG, backend=backend, sleep=lambda s: None)
    result = write_summary(content or page(), JD, PROFILE, llm, CFG, measure)
    return result, backend


def test_a_summary_the_page_supports_is_kept_with_no_flags():
    result, backend = go(GOOD)
    assert result.summary is not None and result.summary.fact_ids == GOOD["fact_ids"]
    assert result.report.rejects == [] and result.report.flags == []
    assert len(backend.prompts) == 1


@pytest.mark.parametrize("term", ["mobile", "vector databases"])
def test_a_term_the_page_does_not_show_is_flagged_rejected_and_regenerated(term):
    bad = {**GOOD, "text": f"Engineer with {term} experience and Python skills."}
    result, backend = go(bad, GOOD)
    assert result.summary is not None and result.summary.text == GOOD["text"]
    assert len(backend.prompts) == 2
    assert "SECOND TRY" in backend.prompts[1] and term.split()[0] in backend.prompts[1]


def test_not_in_source_flag_and_reject_on_the_first_attempt():
    bad = {**GOOD, "text": "Engineer with mobile experience."}
    c = page()
    from app.pipeline.summary import RewriteSummary

    report = check_summary(RewriteSummary(**bad), c, PROFILE, CFG)
    assert any(f.code == "NOT_IN_SOURCE" and "mobile" in f.items for f in report.flags)
    assert [r.reason for r in report.rejects] == ["not_on_page"]
    assert all(f.bullet_id == "summary" for f in report.flags)


def test_a_term_only_in_the_profile_but_not_on_the_page_is_rejected():
    """Page-only rule: Docker is a datawatch skill in the profile, but this page does not show it."""
    bad = {**GOOD, "text": "Software engineering intern with Docker experience."}
    result, _ = go(bad, bad)
    assert result.summary is None
    assert any("still rejected" in n for n in result.notes)


@pytest.mark.parametrize("word", ["expertise", "expert", "proven", "passionate"])
def test_banned_words_are_rejected(word):
    bad = {**GOOD, "text": f"Software engineering intern with {word} in Python."}
    result, backend = go(bad, GOOD)
    assert result.summary is not None and result.summary.text == GOOD["text"]
    assert len(backend.prompts) == 2


def test_two_lines_is_the_limit_and_is_measured_not_counted_in_characters():
    long = {**GOOD, "text": "Software engineering intern with Python experience. " * 3}
    result, backend = go(long, GOOD, measure=lambda t: 3 if t == long["text"].strip() else 2)
    assert result.summary is not None and result.summary.text == GOOD["text"]
    assert "3 lines" in backend.prompts[1]


def test_summary_lines_measures_the_real_layout():
    short = "Software engineering intern with Python experience."
    assert summary_lines(short, PROFILE.basics, CFG) == 1
    assert summary_lines(short * 6, PROFILE.basics, CFG) >= 3


def test_a_summary_that_fits_the_configured_character_ask_fits_two_lines():
    ask = ("Software engineering intern with Python experience building tested services. " * 4)[
        : CFG.content.max_summary_chars
    ].rstrip()
    assert summary_lines(ask, PROFILE.basics, CFG) <= CFG.content.max_summary_lines


def test_a_number_the_cited_facts_do_not_have_is_rejected():
    bad = {**GOOD, "text": "Software engineering intern who raised coverage to 99%."}
    result, _ = go(bad, GOOD)
    assert result.summary is not None and result.summary.text == GOOD["text"]


def test_citing_a_fact_of_an_entry_that_is_not_on_the_page_is_rejected():
    bad = {**GOOD, "fact_ids": ["taskboard-1"]}
    result, _ = go(bad, GOOD)
    assert result.summary is not None and result.summary.fact_ids == GOOD["fact_ids"]
    assert page_facts(page(), PROFILE) == {
        "acme-intern-1",
        "acme-intern-2",
    }  # only what bullets cite


def test_no_citation_is_rejected():
    result, _ = go({**GOOD, "fact_ids": []}, {**GOOD, "fact_ids": []})
    assert result.summary is None


def test_the_prompt_is_built_from_the_final_page_only():
    only_first = page(extra_bullet=False)
    _, backend = go(GOOD, content=only_first)
    prompt = backend.prompts[0]
    assert "Built REST endpoints" in prompt
    assert "Wrote automated tests" not in prompt  # a bullet the fit loop dropped is not shown
    assert "taskboard" not in prompt.lower()
    assert "Do not mention any skill" in prompt


def test_contact_details_never_reach_the_prompt_and_the_privacy_check_runs():
    _, backend = go(GOOD)
    prompt = backend.prompts[0]
    for secret in (PROFILE.basics.email, PROFILE.basics.phone):
        assert secret and secret not in prompt
    planted = PROFILE.model_copy(deep=True)
    planted.experience[0].facts[0].did += f" Contact {planted.basics.email}."
    content = page()
    content.sections[1].entries[0].subtitle = f"Intern, {planted.basics.email}"
    llm = LLMClient(CFG, backend=FakeBackend(GOOD), sleep=lambda s: None)
    with pytest.raises(PrivacyError):
        write_summary(content, JD, planted, llm, CFG)


def test_an_empty_page_gets_no_summary_and_no_model_call():
    empty = ResumeContent(basics=PROFILE.basics, sections=[])
    result, backend = go(content=empty)
    assert result.summary is None and backend.prompts == []


def test_the_summary_json_reply_shape():
    _, backend = go(GOOD)
    assert json.loads(json.dumps(GOOD))
    assert "fact_ids" in backend.prompts[0]


def rejected(text, facts=("acme-intern-1",), content=None):
    from app.models import RewriteSummary

    return check_summary(
        RewriteSummary(text=text, fact_ids=list(facts)), content or page(), PROFILE, CFG
    )


@pytest.mark.parametrize("claim", ["ml", "ai", "go", "qa", "ui"])
def test_short_lowercase_claims_are_checked_too(claim):
    r = rejected(f"Software Engineering Intern with Python and {claim} experience.")
    assert {x.reason for x in r.rejects} == {"not_on_page"}  # a second reject for the same claim is fine


def test_words_that_only_share_a_start_do_not_support_each_other():
    """'leaderboard' on the page must not support a claim of 'leadership'."""
    c = page()
    c.sections[1].entries[0].bullets[
        0
    ].text = "Built a leaderboard for an inventory service using FastAPI."
    r = rejected("Software Engineering Intern with leadership experience.", content=c)
    assert any(f.code == "NOT_IN_SOURCE" and "leadership" in f.items for f in r.flags)


@pytest.mark.parametrize("word", ["student", "team", "strong", "worked", "projects", "solid"])
def test_qualitative_claims_must_be_on_the_page_too(word):
    r = rejected(f"Software Engineering Intern with {word} Python experience.")
    assert any(f.code == "NOT_IN_SOURCE" and word in f.items for f in r.flags)


def test_inflections_of_page_words_are_accepted():
    r = rejected("Software Engineering Intern: testing FastAPI endpoints and services.")
    assert [f for f in r.flags if f.code == "NOT_IN_SOURCE"] == []


def test_a_number_from_a_fact_the_page_does_not_show_is_rejected():
    """Fact 2 is cited but only fact 1's bullet is on the page: 85% is not visible."""
    only_first = page(extra_bullet=False)
    r = rejected(
        "Software Engineering Intern who raised coverage to 85%.",
        facts=("acme-intern-2",),
        content=only_first,
    )
    assert r.rejects  # fact not cited by a bullet on the page


def test_a_number_not_written_on_the_page_is_rejected_even_when_a_fact_has_it():
    c = page()
    c.sections[1].entries[0].bullets[1].text = "Wrote automated tests for the order API."
    r = rejected(
        "Software Engineering Intern who raised test coverage to 85%.",
        facts=("acme-intern-2",),
        content=c,
    )
    assert r.rejects and any("85%" in f.items for f in r.flags)


def test_the_placeholder_text_is_rejected_in_a_summary():
    r = rejected("Software Engineering Intern with [ADD METRIC] results in Python.")
    assert any(x.reason == "banned_word" for x in r.rejects)


@pytest.mark.parametrize(
    "text",
    [
        "Software Engineering Intern who built 85 REST endpoints.",  # 85 is the coverage figure
        "Software Engineering Intern who raised coverage from $40 to 85%.",  # $ marker swapped in
        "Software Engineering Intern with ten years of Python.",
        "Software Engineering Intern with forty percent faster tests.",
        "Software Engineering Intern with 1,000 tests.",
        "Software Engineering Intern with 40k users.",
    ],
)
def test_a_number_attached_to_the_wrong_noun_or_marker_or_format_is_rejected(text):
    assert rejected(text, facts=("acme-intern-2", "acme-intern-1")).rejects


def test_a_number_with_the_noun_the_page_gives_it_is_accepted():
    r = rejected(
        "Software Engineering Intern who raised test coverage to 85%.", facts=("acme-intern-2",)
    )
    assert r.rejects == [] and r.flags == []


@pytest.mark.parametrize(
    "text",
    [
        "Software Engineering Intern who cut latency by 85.",  # no counted word after the number
        "Software Engineering Intern who shipped 3x services.",  # suffix glued to the number
        "Software Engineering Intern who led 85+ engineers.",
        "Software Engineering Intern with 40k tests.",
        "Software Engineering Intern with 85 and more tests.",  # generic word must not hide the check
    ],
)
def test_numbers_with_suffixes_or_no_counted_word_are_rejected(text):
    assert rejected(text, facts=("acme-intern-2", "acme-intern-1")).rejects


def test_a_range_on_the_page_is_accepted_as_the_page_writes_it():
    r = rejected(
        "Software Engineering Intern who raised coverage from 40% to 85%.",
        facts=("acme-intern-2",),
    )
    assert r.rejects == []


@pytest.mark.parametrize(
    "text",
    [
        "Software Engineering Intern with 85%+ coverage.",
        "Software Engineering Intern with 85%+ test coverage.",
    ],
)
def test_a_plus_after_a_percent_is_not_dropped(text):
    assert rejected(text, facts=("acme-intern-2",)).rejects
