"""No phone, email or link from the profile may reach a prompt (specs/TESTS.md, Privacy)."""

import json
from pathlib import Path

import pytest

from app.config import load_config
from app.llm import LLMClient
from app.models import Basics, Link
from app.pipeline.rank import rank
from app.pipeline.rewrite import rewrite
from app.profile import (
    PrivacyError,
    assert_no_contact,
    load_profile,
    read_readme,
    scrub_contact_text,
)
from tests.jd_sample import parsed_jd
from tests.test_rewrite import GOOD, reply, sel

CFG = load_config()
ROOT = Path(__file__).resolve().parent.parent
PROFILE = load_profile(ROOT / "fixtures" / "profile.sample.json", CFG)
JD = parsed_jd()


class Spy:
    def __init__(self, response):
        self.response = response
        self.prompts = []

    def generate(self, model, prompt, schema, temperature, timeout):
        self.prompts.append(prompt)
        return json.dumps(self.response)

    @staticmethod
    def is_transient(exc):
        return False


def llm_with(spy):
    return LLMClient(CFG, backend=spy, sleep=lambda s: None)


def with_fact_text(profile, entry_id, extra):
    """Copy of the profile with `extra` appended to the first fact of an entry."""
    entries = []
    for e in profile.experience:
        if e.id == entry_id:
            facts = [e.facts[0].model_copy(update={"did": e.facts[0].did + " " + extra})]
            e = e.model_copy(update={"facts": facts + e.facts[1:]})
        entries.append(e)
    return profile.model_copy(update={"experience": entries})


# ---- the assertion itself ----------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        ("Call me on 555-010-0142 today", "phone"),
        ("Call (555) 010 0142", "phone"),
        ("+1 555.010.0142", "phone"),
        ("write to ALEX.RIVERA@example.com", "email"),
        ("see https://linkedin.example.com/in/alex-rivera-sample", "link"),
        ("see linkedin.example.com/in/alex-rivera-sample/", "link"),
        ("repo github.example.com/alex-rivera-sample/taskboard", "link"),
        ("HTTPS://GITHUB.EXAMPLE.COM/ALEX-RIVERA-SAMPLE", "link"),
        ("call 555/010/0142", "phone"),
        ("call ５５５-０１０-０１４２", "phone"),
        ("mail alex.rivera＠example.com", "email"),
        ("mail alex.rivera @ example.com", "email"),
        ("mail alex.rivera[at]example[.]com", "email"),
        ("mail alex.rivera\u200b@exam\u200bple.com", "email"),
        ("see github[.]example[.]com/alex-rivera-sample", "link"),
    ],
)
def test_planted_contact_details_are_caught(text, kind):
    with pytest.raises(PrivacyError) as e:
        assert_no_contact(text, PROFILE, "rewrite")
    assert kind in str(e.value) and e.value.stage == "rewrite"


def test_the_error_does_not_repeat_the_secret():
    with pytest.raises(PrivacyError) as e:
        assert_no_contact("mail alex.rivera@example.com", PROFILE, "rank")
    assert "alex.rivera" not in str(e.value)


def test_ordinary_numbers_and_text_pass():
    assert_no_contact(
        "Cut lookups from 15 minutes to 1 minute; raised coverage 40% to 85%.", PROFILE
    )
    assert_no_contact("Handled about 30 tickets per week in 2022 and 2024.", PROFILE)


def test_a_profile_without_contact_details_never_fails():
    bare = PROFILE.model_copy(update={"basics": Basics(name="x", location="y")})
    assert_no_contact("anything at all 555-010-0142", bare)


def test_scrub_removes_emails_and_links_from_free_text():
    out = scrub_contact_text("Mail me@site.org or see https://x.example/y and www.z.example now")
    assert "@" not in out and "http" not in out and "www" not in out and "[removed]" in out


def test_readme_text_is_scrubbed(tmp_path):
    readme = tmp_path / "r.md"
    readme.write_text(
        "# P\n\n## Overview\nSee https://github.example.com/me/p or mail me@site.org.\n"
    )
    project = PROFILE.projects[0].model_copy(update={"readme_path": str(readme)})
    text = read_readme(project, CFG)
    assert "github.example.com" not in text and "me@site.org" not in text


# ---- every stage that sends profile text -------------------------------------------


def test_rank_prompt_is_clean_and_a_planted_leak_stops_it_before_the_call():
    from tests.test_rank import ALL_COVERED  # noqa: F401
    from tests.test_rank import reply as rank_reply

    spy = Spy(rank_reply())
    rank(JD, PROFILE, llm_with(spy), CFG)
    assert_no_contact(spy.prompts[0], PROFILE)  # clean

    leaky = with_fact_text(PROFILE, "acme-intern", "Contact alex.rivera@example.com for details.")
    spy = Spy(rank_reply())
    with pytest.raises(PrivacyError):
        rank(JD, leaky, llm_with(spy), CFG)
    assert spy.prompts == []  # nothing was sent


def test_rewrite_prompt_is_clean_and_a_planted_leak_stops_it_before_the_call():
    spy = Spy(reply(GOOD))
    rewrite(sel(), JD, PROFILE, llm_with(spy), CFG)
    assert_no_contact(spy.prompts[0], PROFILE)

    leaky = with_fact_text(PROFILE, "acme-intern", "Reach me on 555-010-0142.")
    spy = Spy(reply(GOOD))
    with pytest.raises(PrivacyError):
        rewrite(sel(), JD, leaky, llm_with(spy), CFG)
    assert spy.prompts == []


def test_a_link_inside_a_fact_is_caught_even_when_the_link_is_the_users_own():
    leaky = with_fact_text(PROFILE, "acme-intern", "Code at github.example.com/alex-rivera-sample.")
    with pytest.raises(PrivacyError):
        rewrite(sel(), JD, leaky, llm_with(Spy(reply(GOOD))), CFG)


def test_the_retry_prompt_is_checked_too():
    spy = Spy(reply([GOOD[0], {**GOOD[1], "fact_ids": []}]))
    rewrite(sel(), JD, PROFILE, llm_with(spy), CFG)
    assert len(spy.prompts) == 2
    for prompt in spy.prompts:
        assert_no_contact(prompt, PROFILE)


def test_links_on_the_profile_are_covered_by_the_check():
    profile = PROFILE.model_copy(
        update={
            "basics": PROFILE.basics.model_copy(
                update={"links": [Link(label="Site", url="https://me.example.org/")]}
            )
        }
    )
    with pytest.raises(PrivacyError):
        assert_no_contact("visit me.example.org", profile)
