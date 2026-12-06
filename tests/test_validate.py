from pathlib import Path

import pytest

from app.config import load_config
from app.models import Bullet, Rewrite, RewriteSummary
from app.pipeline.validate import validate
from app.profile import load_profile

ROOT = Path(__file__).resolve().parent.parent
CFG = load_config()
PROFILE = load_profile(ROOT / "fixtures" / "profile.sample.json")

CLEAN = (
    "Built REST endpoints for an internal inventory service, cutting stock lookups from "
    "15 minutes to under 1 minute by using FastAPI and PostgreSQL."
)


def b(text, bid="b1", entry="acme-intern", facts=("acme-intern-1",)):
    return Bullet(id=bid, entry_id=entry, fact_ids=list(facts), text=text)


def run(*bullets, summary=None):
    return validate(Rewrite(bullets=list(bullets), summary=summary), PROFILE, CFG)


def codes(report, bullet_id=None):
    return [f.code for f in report.flags if bullet_id in (None, f.bullet_id)]


# ---------------------------------------------------------------- clean + shape


def test_clean_bullet_has_no_flags_and_no_rejects():
    r = run(b(CLEAN))
    assert r.flags == [] and r.rejects == []


def test_every_flag_has_code_severity_bullet_id_and_message():
    r = run(b("Built things with Kubernetes and 77 servers"))
    assert r.flags
    for f in r.flags:
        assert f.code and f.severity and f.bullet_id == "b1" and f.message


def test_severity_table_matches_guardrails():
    r = run(
        b("Built a thing [ADD METRIC] by using Kubernetes and 77 servers"),
        b("Built another thing", bid="b2", facts=("acme-intern-3",)),
        b("Built " + "very " * 60 + "long things by using FastAPI in 15 minutes.", bid="b3"),
    )
    sev = {f.code: f.severity for f in r.flags}
    assert sev["NOT_IN_SOURCE"] == "danger"
    for code in ("NO_METRIC", "TOO_LONG", "BAD_FORMAT", "DUPLICATE_VERB"):
        assert sev[code] == "warning"


# ---------------------------------------------------------------- rejects (check 1)


def test_uncited_bullet_is_rejected():
    r = run(b(CLEAN, facts=()))
    assert [x.reason for x in r.rejects] == ["uncited"]
    assert r.flags == []  # rejected bullets get no further checks


def test_unknown_fact_id_is_rejected():
    assert run(b(CLEAN, facts=("nope-1",))).rejects[0].reason == "unknown_fact"


def test_fact_from_another_entry_is_rejected():
    r = run(b(CLEAN, facts=("taskboard-1",)))
    assert r.rejects[0].reason == "wrong_entry"
    assert "taskboard" in r.rejects[0].message


def test_one_bad_fact_among_good_ones_rejects_the_bullet():
    assert run(b(CLEAN, facts=("acme-intern-1", "campus-it-1"))).rejects[0].reason == "wrong_entry"


def test_unknown_entry_is_rejected():
    assert run(b(CLEAN, entry="ghost")).rejects[0].reason == "unknown_entry"


# ---------------------------------------------------------------- NOT_IN_SOURCE: numbers


def number_flag(text, **kw):
    r = run(b(text, **kw))
    return [f for f in r.flags if f.code == "NOT_IN_SOURCE" and "Number" in f.message]


def test_number_not_in_facts_is_flagged():
    flags = number_flag("Built REST endpoints, cutting lookups by 92% by using FastAPI.")
    assert flags and "92" in flags[0].items


def test_number_from_an_uncited_fact_is_flagged():
    # 85 is in acme-intern-2, but this bullet cites only acme-intern-1
    assert number_flag("Built REST endpoints, raising coverage to 85% by using FastAPI.")


@pytest.mark.parametrize(
    "text",
    [
        "Built REST endpoints serving 1,000 users by using FastAPI.",
        "Built REST endpoints serving 10k users by using FastAPI.",
        "Built REST endpoints, running 3x faster by using FastAPI.",
        "Built REST endpoints serving ten users by using FastAPI.",
        "Built REST endpoints for twenty-five users by using FastAPI.",
    ],
)
def test_number_format_loopholes_are_caught(text):
    assert number_flag(text)


def test_numbers_match_by_value_not_spelling():
    assert not number_flag(
        "Built endpoints, cutting lookups from fifteen minutes to under 1 minute by using FastAPI."
    )
    assert not number_flag(
        "Built endpoints, cutting lookups from 15.0 minutes to under 1 minute by using FastAPI."
    )


def test_digits_inside_tech_names_are_not_numbers():
    assert not number_flag(
        "Built endpoints, cutting lookups from 15 minutes to 1 by using FastAPI on S3 and Python3."
    )


def test_number_from_readme_only_is_flagged():
    # The validator never reads READMEs; a number absent from the cited facts is unsourced.
    r = run(
        b(
            "Built a kanban app used by 99 classmates by using React.",
            "b9",
            "taskboard",
            ("taskboard-1",),
        )
    )
    assert any("99" in f.items for f in r.flags if f.code == "NOT_IN_SOURCE")


# ---------------------------------------------------------------- NOT_IN_SOURCE: tools


def tool_flag(text, **kw):
    r = run(b(text, **kw))
    return [f for f in r.flags if f.code == "NOT_IN_SOURCE" and "Tool" in f.message]


def test_unknown_capitalised_tool_is_flagged():
    flags = tool_flag(
        "Built REST endpoints, cutting lookups from 15 minutes to 1 minute by using Kubernetes."
    )
    assert flags and "Kubernetes" in flags[0].items


def test_tool_from_another_entry_is_flagged_even_in_lowercase():
    flags = tool_flag(
        "Built REST endpoints, cutting lookups from 15 minutes to 1 minute by using sqlite."
    )
    assert flags and "SQLite" in flags[0].items


def test_skill_in_profile_skills_is_allowed_anywhere():
    assert not tool_flag(
        "Built REST endpoints, cutting lookups from 15 minutes to 1 minute by using Docker."
    )


def test_tool_check_is_case_insensitive():
    assert not tool_flag(
        "Built REST endpoints, cutting lookups from 15 minutes to 1 minute by using fastapi."
    )


def test_entry_tech_is_allowed():
    assert not tool_flag(
        "Built REST endpoints, cutting lookups from 15 minutes to 1 minute by using Python."
    )


def test_first_word_and_ordinary_words_are_not_tools():
    assert not tool_flag(
        "Built REST endpoints, cutting lookups from 15 minutes to 1 minute by using FastAPI."
    )


# ---------------------------------------------------------------- NO_METRIC, TOO_LONG


def test_placeholder_text_is_bad_format_and_the_facts_without_a_number_give_no_metric():
    r = run(
        b(
            "Fixed export bugs, cutting tickets by [ADD METRIC] by using FastAPI.",
            "b2",
            "acme-intern",
            ("acme-intern-3",),
        )
    )
    assert set(codes(r)) == {"BAD_FORMAT", "NO_METRIC"}  # (two 'by's also make it a G6 run-on)
    assert any("placeholder" in f.message for f in r.flags if f.code == "BAD_FORMAT")


def test_too_long_uses_the_configured_limit():
    text = CLEAN[:-1] + " " + "and more words " * 20 + "."
    assert len(text) > CFG.content.max_bullet_chars
    assert "TOO_LONG" in codes(run(b(text)))
    assert "TOO_LONG" not in codes(run(b(CLEAN)))


# ---------------------------------------------------------------- BAD_FORMAT


def bad(text, **kw):
    return [f for f in run(b(text, **kw)).flags if f.code == "BAD_FORMAT"]


def test_missing_period():
    assert any("period" in f.message for f in bad(CLEAN[:-1]))


def test_no_action_verb():
    assert any(
        "action verb" in f.message
        for f in bad(
            "The endpoints were built to cut lookups from 15 minutes to 1 minute by using FastAPI."
        )
    )


def test_present_participle_start_is_not_a_verb():
    assert bad(
        "Building REST endpoints, cutting lookups from 15 minutes to 1 minute by using FastAPI."
    )


def test_present_tense_rejected_in_past_role_allowed_in_current_role():
    text = "Build ticket guides that cut waits from 15 minutes to 1 minute by using FastAPI."
    assert any("past-tense" in f.message for f in bad(text))
    current = b(text.replace("Build", "Resolve"), "c1", "campus-it", ("campus-it-1",))
    r = run(current)
    assert not [f for f in r.flags if f.code == "BAD_FORMAT" and "past-tense" in f.message]


def test_a_bullet_with_no_number_and_no_method_clause_is_fine_format_wise():
    """XYZ is a guide, not wording (F3): no metric clause and no 'by ...' is not BAD_FORMAT."""
    assert bad("Built REST endpoints for an inventory service.") == []


def test_first_person_is_flagged():
    assert any(
        "first-person" in f.message
        for f in bad(
            "Built endpoints that I designed, cutting lookups from 15 minutes to 1 minute by using FastAPI."
        )
    )


# ---------------------------------------------------------------- DUPLICATE_VERB


def test_duplicate_starting_verb_in_same_entry():
    r = run(b(CLEAN), b(CLEAN.replace("REST endpoints", "REST reports"), bid="b2"))
    dup = [f for f in r.flags if f.code == "DUPLICATE_VERB"]
    assert [f.bullet_id for f in dup] == ["b2"]
    assert "b1" in dup[0].message


def test_same_verb_in_different_entries_is_fine():
    other = b(
        "Built a kanban app used by 25 classmates by using React.",
        "b2",
        "taskboard",
        ("taskboard-1",),
    )
    assert "DUPLICATE_VERB" not in codes(run(b(CLEAN), other))


# ---------------------------------------------------------------- summary


def summary(text, facts=("acme-intern-1",)):
    return run(summary=RewriteSummary(text=text, fact_ids=list(facts)))


def test_clean_summary_has_no_flags():
    assert summary("Software engineering intern who built REST endpoints with FastAPI.").flags == []


def test_summary_without_citations_or_with_unknown_fact_is_rejected():
    assert summary("Built things.", facts=()).rejects[0].bullet_id == "summary"
    assert summary("Built things.", facts=("nope",)).rejects[0].reason == "unknown_fact"


def test_summary_number_and_tool_are_checked():
    r = summary("Engineer who cut lookups by 92% using Kubernetes.")
    assert [f.code for f in r.flags] == ["NOT_IN_SOURCE", "NOT_IN_SOURCE"]
    assert all(f.bullet_id == "summary" for f in r.flags)


def test_summary_filler_words_and_placeholder():
    r = summary("Passionate engineer with [ADD METRIC] results.")
    assert set(codes(r)) == {"BAD_FORMAT"}


def test_summary_may_cite_facts_from_several_entries():
    r = summary(
        "Engineer with backend and support experience.", facts=("acme-intern-1", "campus-it-1")
    )
    assert r.rejects == []


def test_report_never_contains_contact_details():
    raw = PROFILE.basics
    secrets = [raw.email, raw.phone, *[link.url for link in raw.links]]
    r = run(
        b("Built things with Kubernetes and 77 servers"),
        b(CLEAN, bid="b2", facts=("taskboard-1",)),
        summary=RewriteSummary(text="Engineer using Kubernetes.", fact_ids=["acme-intern-1"]),
    )
    dumped = r.model_dump_json()
    assert r.flags and r.rejects
    for secret in secrets:
        assert secret and secret not in dumped


# ---------------------------------------------------------------- bypasses found by the audit


@pytest.mark.parametrize(
    "text",
    [
        "Built REST endpoints, cutting latency from 15 minutes to 200ms by using FastAPI.",
        "Built REST endpoints, cutting lookups from 15 minutes to 1 minute over 5yrs by using FastAPI.",
        "Built REST endpoints for 50GB of data, cutting lookups from 15 minutes to 1 minute by using FastAPI.",
        "Built REST endpoints serving 1,5 users, cutting lookups from 15 minutes to 1 minute by using FastAPI.",
        "Built REST endpoints for twenty one users, cutting lookups from 15 minutes to 1 minute by using FastAPI.",
        "Built REST endpoints that doubled throughput, cutting lookups from 15 minutes to 1 minute by using FastAPI.",
        "Built REST endpoints twice as fast, cutting lookups from 15 minutes to 1 minute by using FastAPI.",
    ],
)
def test_glued_units_odd_commas_and_quantity_words_are_caught(text):
    assert number_flag(text)


def test_quantity_word_is_fine_when_the_fact_says_it():
    # taskboard-1 says "kanban web app"; extend with a fact that really says "doubled"
    from app.models import Fact

    exp = PROFILE.experience[0]
    fact = Fact(id="acme-intern-9", did="Doubled the import speed.", result="")
    profile = PROFILE.model_copy(
        update={
            "experience": [
                exp.model_copy(update={"facts": [*exp.facts, fact]}),
                *PROFILE.experience[1:],
            ]
        }
    )
    bullet = b(
        "Doubled import speed, cutting lookups to 1 minute by using FastAPI.",
        facts=("acme-intern-9",),
    )
    flags = validate(Rewrite(bullets=[bullet]), profile, CFG).flags
    assert not [f for f in flags if f.code == "NOT_IN_SOURCE" and "quantity" in f.message]


def test_lowercase_placeholder_is_still_a_placeholder():
    r = run(
        b(
            "Fixed export bugs, cutting tickets by [add metric] by using FastAPI.",
            "b2",
            "acme-intern",
            ("acme-intern-3",),
        )
    )
    assert set(codes(r)) == {"BAD_FORMAT", "NO_METRIC"}


def test_lowercase_unknown_tool_after_using_or_via_is_flagged():
    for word in ("kubernetes", "terraform", "mongodb"):
        flags = tool_flag(
            f"Built REST endpoints, cutting lookups from 15 minutes to 1 minute by using {word}."
        )
        assert flags and word in flags[0].items, word
    assert tool_flag(
        "Built REST endpoints, cutting lookups from 15 minutes to 1 minute via the redis cache."
    )


def test_tool_as_first_word_is_flagged_but_verbs_are_not():
    flags = tool_flag(
        "Kubernetes endpoints built, cutting lookups from 15 minutes to 1 minute by using FastAPI."
    )
    assert flags and "Kubernetes" in flags[0].items
    assert not tool_flag(CLEAN)


def test_current_role_base_form_verb_is_not_mistaken_for_a_tool():
    r = run(
        b("Resolve about 30 tickets per week by using Docker.", "c1", "campus-it", ("campus-it-1",))
    )
    assert not [f for f in r.flags if f.code == "NOT_IN_SOURCE"]


def test_not_in_source_stays_danger_alongside_other_flags():
    r = run(b("Built things with Kubernetes and 77 servers [ADD METRIC]"))
    assert {f.severity for f in r.flags if f.code == "NOT_IN_SOURCE"} == {"danger"}
    assert {f.severity for f in r.flags if f.code != "NOT_IN_SOURCE"} == {"warning"}


def test_percentage_invented_from_a_sourced_plain_number_is_flagged():
    r = run(b("Built REST endpoints, cutting lookups by 15% by using FastAPI."))
    flags = [f for f in r.flags if f.code == "NOT_IN_SOURCE"]
    assert flags and flags[0].severity == "danger" and "15%" in flags[0].items
    assert "Percentage" in flags[0].message


def test_percentage_in_the_facts_is_fine():
    # acme-intern-2 says 40% to 85%
    ok = b(
        "Raised coverage from 40% to 85% by writing Pytest tests.",
        "b2",
        "acme-intern",
        ("acme-intern-2",),
    )
    assert not [f for f in run(ok).flags if f.code == "NOT_IN_SOURCE"]


# ---- documented limits: these pass today. If one starts failing, update docs/state.md "Known limits".


@pytest.mark.parametrize(
    "text",
    [
        "Built REST endpoints, cutting lookups from 15 hours to 1 minute by using FastAPI.",  # units
        "Built REST endpoints, cutting lookups from 15 minutes to 1 minute with docker containers.",
    ],
)
def test_documented_limits_unit_mismatch_and_lowercase_midsentence_tool(text):
    r = run(b(text))
    assert not [f for f in r.flags if f.code == "NOT_IN_SOURCE"]


def test_only_active_projects_may_use_present_tense():
    from app.pipeline.validate import validate as run_validate

    text = "Build ticket guides that cut waits from 15 minutes to 1 minute by using FastAPI."
    for status, tense_flag in (("active", False), ("paused", True), ("complete", True)):
        projects = [
            p.model_copy(update={"status": status, "end": None, "in_progress": True})
            if p.id == "taskboard"
            else p
            for p in PROFILE.projects
        ]
        profile = PROFILE.model_copy(update={"projects": projects})
        bullet = b(text.replace("Build", "Resolve"), "t1", "taskboard", ("taskboard-1",))
        report = run_validate(Rewrite(bullets=[bullet], summary=None), profile, CFG)
        past = [f for f in report.flags if f.code == "BAD_FORMAT" and "past-tense" in f.message]
        assert bool(past) == tense_flag, status
