"""F3: natural bullet wording, no placeholder text, honest numbers, verb quality."""

import json
from pathlib import Path

import pytest

import tests.test_orchestrator as orch
from app.config import load_config
from app.llm import LLMClient
from app.models import Bullet, ResumeBullet, ResumeContent, ResumeEntry, ResumeSection, Rewrite
from app.pipeline.render import render
from app.pipeline.rewrite import rewrite
from app.pipeline.validate import check_verbs, validate
from app.profile import load_profile
from tests.jd_sample import parsed_jd
from tests.test_orchestrator import FIXTURE_JDS, ScriptedBackend, cfg_in, go
from tests.test_rank import FakeBackend
from tests.test_rewrite import GOOD, reply, sel

CFG = load_config()
ROOT = Path(__file__).resolve().parent.parent
PROFILE = load_profile(ROOT / "fixtures" / "profile.sample.json", CFG)


def b(text, bid="b1", facts=("acme-intern-1",), entry="acme-intern"):
    return Bullet(id=bid, entry_id=entry, fact_ids=list(facts), text=text)


def flags_for(text, facts=("acme-intern-1",), profile=PROFILE, cfg=CFG):
    return validate(Rewrite(bullets=[b(text, facts=facts)]), profile, cfg).flags


def codes(flags):
    return [f.code for f in flags]


def with_bracket_fact():
    """The sample profile where fact acme-intern-1 holds an unconfirmed number, [15]."""
    profile = PROFILE.model_copy(deep=True)
    fact = profile.experience[0].facts[0]
    assert fact.id == "acme-intern-1"
    fact.result = "Cut manual stock lookups from [15] minutes to under 1 minute."
    return profile


# ---- phrases and verbs -------------------------------------------------------------


@pytest.mark.parametrize("phrase", ["as measured by", "By Doing", "by doing"])
def test_banned_phrases_are_bad_format(phrase):
    text = f"Built REST endpoints for an inventory service, {phrase} careful design."
    f = next(f for f in flags_for(text, facts=("acme-intern-3",)) if f.code == "BAD_FORMAT")
    assert phrase.lower() in f.message.lower()


@pytest.mark.parametrize("verb", ["Executed", "Utilized", "Leveraged"])
def test_banned_opening_verbs_are_bad_format(verb):
    f = next(
        f
        for f in flags_for(f"{verb} FastAPI to build an inventory service.")
        if f.code == "BAD_FORMAT"
    )
    assert "banned verb" in f.message


def test_responsible_for_is_bad_format():
    flags = flags_for("Responsible for building REST endpoints for an inventory service.")
    assert any(f.code == "BAD_FORMAT" for f in flags)


def test_the_word_lists_come_from_config():
    from app.config import ValidationConfig

    base = CFG.validation.model_dump()
    custom = ValidationConfig(
        **{**base, "banned_verbs": ("forged",), "banned_phrases": ("via magic",)}
    )
    cfg = CFG.model_copy(update={"validation": custom})
    assert any(
        "banned verb" in f.message
        for f in flags_for("Forged an inventory service.", cfg=cfg)
        if f.code == "BAD_FORMAT"
    )
    assert any(
        "via magic" in f.message
        for f in flags_for("Built an inventory service via magic.", cfg=cfg)
        if f.code == "BAD_FORMAT"
    )
    assert not any(
        f.code == "BAD_FORMAT" for f in flags_for("Utilized an inventory service.", cfg=cfg)
    )


def test_the_target_style_has_no_format_flag_and_needs_no_by_clause():
    target = (
        "Monitored 100+ concurrent students across 2 live exams by delivering a Chrome extension."
    )
    def format_problems(text):  # BAD_FORMAT other than the G6 wording checks (the test fact is generic)
        return [
            f
            for f in flags_for(text)
            if f.code == "BAD_FORMAT" and not any(i.startswith("g6:") for i in f.items)
        ]

    assert format_problems(target) == []
    natural = "Built REST endpoints for an internal inventory service."
    assert "BAD_FORMAT" not in codes(flags_for(natural))


def test_the_same_opening_verb_may_open_two_bullets_on_the_page_but_not_three():
    flags = check_verbs(
        [("a", "Built a thing."), ("b", "Built another."), ("c", "built more."), ("d", "Wrote.")],
        CFG,
    )
    assert [(f.code, f.bullet_id, f.items) for f in flags] == [("DUPLICATE_VERB", "c", ["built"])]
    assert flags[0].severity == "warning"


def test_the_verb_limit_comes_from_config():
    from app.config import ValidationConfig

    custom = ValidationConfig(**{**CFG.validation.model_dump(), "verb_max_uses": 1})
    cfg = CFG.model_copy(update={"validation": custom})
    assert [f.bullet_id for f in check_verbs([("a", "Built x."), ("b", "Built y.")], cfg)] == ["b"]


# ---- NO_METRIC ---------------------------------------------------------------------


def test_a_fact_with_no_number_gives_no_metric_and_a_fact_with_one_does_not():
    no_number = flags_for("Wrote automated tests for the order API.", facts=("acme-intern-3",))
    assert "NO_METRIC" in codes(no_number)
    assert next(f for f in no_number if f.code == "NO_METRIC").severity == "warning"
    with_number = flags_for("Cut manual stock lookups from 15 minutes to under 1 minute.")
    assert "NO_METRIC" not in codes(with_number)


def test_a_bullet_without_a_metric_clause_has_no_placeholder_text():
    flags = flags_for("Wrote automated tests for the order API.", facts=("acme-intern-3",))
    assert "BAD_FORMAT" not in codes(flags)  # no metric clause is fine; the flag is NO_METRIC


def test_placeholder_text_in_a_bullet_is_bad_format():
    flags = flags_for("Cut stock lookups by [ADD METRIC] using FastAPI.", facts=("acme-intern-3",))
    assert any("placeholder" in f.message for f in flags if f.code == "BAD_FORMAT")


# ---- UNCONFIRMED_NUMBER ------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "Cut manual stock lookups from [15] minutes to under 1 minute.",
        "Cut manual stock lookups from 15 minutes to under 1 minute.",
    ],
)
def test_using_a_bracketed_number_is_unconfirmed_number_danger(text):
    flags = flags_for(text, profile=with_bracket_fact())
    f = next(f for f in flags if f.code == "UNCONFIRMED_NUMBER")
    assert f.severity == "danger" and f.bullet_id == "b1" and "[15]" in f.items
    assert "NOT_IN_SOURCE" not in codes(flags)  # the number is in the fact


def test_a_bullet_that_does_not_use_the_bracketed_number_is_not_flagged():
    text = "Built REST endpoints for an internal inventory service."
    assert "UNCONFIRMED_NUMBER" not in codes(flags_for(text, profile=with_bracket_fact()))


def test_a_bracketed_number_typed_into_the_text_is_flagged_even_if_no_fact_has_it():
    flags = flags_for("Cut lookups from [30] minutes to 1 minute.")
    assert "UNCONFIRMED_NUMBER" in codes(flags)


def test_confirmed_numbers_never_raise_unconfirmed_number():
    flags = flags_for("Cut manual stock lookups from 15 minutes to under 1 minute.")
    assert "UNCONFIRMED_NUMBER" not in codes(flags)


# ---- the prompt --------------------------------------------------------------------


def test_the_prompt_teaches_the_target_style_and_forbids_placeholders_and_bad_phrases():
    backend = FakeBackend(reply(GOOD))
    llm = LLMClient(CFG, backend=backend, sleep=lambda s: None)
    rewrite(sel(), parsed_jd(), PROFILE, llm, CFG)
    p = backend.prompts[0]
    assert "Monitored 100+ concurrent students across 2 live exams" in p
    assert "*" not in p.split("JOB:")[0]  # G1: the example never teaches asterisks
    assert 'never write the phrases "as measured by", "by doing"' in p
    assert "WITHOUT a metric clause" in p
    assert "Never write a\n  placeholder such as [ADD METRIC]" in p
    assert "write [ADD METRIC] where" not in p
    assert "executed, utilized, leveraged" in p
    assert "at most 2 times" in p


# ---- the preview shows unconfirmed numbers; the PDF carries only plain text --------


def one_bullet_resume(text):
    entry = ResumeEntry(
        id="e", title="Acme", bullets=[ResumeBullet(id="e-b1", text=text, fact_ids=["x-1"])]
    )
    return ResumeContent(
        basics=PROFILE.basics, sections=[ResumeSection(kind="experience", entries=[entry])]
    )


def test_bracketed_numbers_are_highlighted_in_the_preview_only():
    r = render(one_bullet_resume("Cut lookups from [15] minutes to 1 minute."), CFG, preview=True)
    assert '<span class="placeholder">[15]</span>' in r.html
    plain = render(one_bullet_resume("Cut lookups from [15] minutes to 1 minute."), CFG)
    assert "placeholder" not in plain.html.split("</style>")[1]


# ---- pipeline level: no placeholder text unless it is flagged ----------------------


def page_bullets(run):
    return [b for s in run.content.sections for e in s.entries for b in e.bullets]


def test_no_add_metric_text_in_any_fixture_run(tmp_path):
    for jd in FIXTURE_JDS:
        cfg = cfg_in(tmp_path)
        llm = LLMClient(cfg, backend=ScriptedBackend(), sleep=lambda s: None)
        from app.pipeline.orchestrator import run_pipeline
        from app.runs import RunStore

        run = run_pipeline(
            jd.read_text("utf-8"), PROFILE, llm, cfg, store=RunStore(cfg.paths.runs_dir)
        )
        assert "ADD METRIC" not in Path(run.html_path).read_text("utf-8")
        assert not any("as measured by" in b.text.lower() for b in page_bullets(run))
        assert not any("by doing" in b.text.lower() for b in page_bullets(run))


def test_every_bracketed_number_on_the_page_has_a_danger_flag(tmp_path):
    profile = with_bracket_fact()
    run, _, _ = go(tmp_path, profile=profile)
    shown = [b for b in page_bullets(run) if "[15]" in b.text]
    assert shown, "the scripted rewrite copies the fact, so [15] reaches the page"
    flagged = {f.bullet_id for f in run.rewrite.report.flags if f.code == "UNCONFIRMED_NUMBER"}
    assert {b.id for b in shown} <= flagged
    assert all(
        f.severity == "danger" for f in run.rewrite.report.flags if f.code == "UNCONFIRMED_NUMBER"
    )
    saved = json.loads(Path(run.run_dir, "validation.json").read_text("utf-8"))
    assert any(f["code"] == "UNCONFIRMED_NUMBER" for f in saved["flags"])


def test_a_page_without_unconfirmed_numbers_has_no_such_flag(tmp_path):
    run, _, _ = go(tmp_path)
    assert not any(f.code == "UNCONFIRMED_NUMBER" for f in run.rewrite.report.flags)
    assert not any("[" in b.text for b in page_bullets(run))


class SameVerb(ScriptedBackend):
    @staticmethod
    def _rewrite(prompt):
        data = ScriptedBackend._rewrite(prompt)
        for item in data["bullets"]:
            rest = item["text"].split(" ", 1)[1] if " " in item["text"] else item["text"]
            item["text"] = "Built " + rest
        return data


def test_the_page_wide_verb_limit_flags_the_third_bullet_with_the_same_opening_verb(tmp_path):
    run, _, _ = go(tmp_path, backend=SameVerb())
    ids = [b.id for b in page_bullets(run)]
    flagged = [
        f.bullet_id
        for f in run.rewrite.report.flags
        if f.code == "DUPLICATE_VERB" and "on the page" in f.message
    ]
    assert len(ids) > 2 and flagged
    assert set(flagged) <= set(ids[2:])
    assert not set(flagged) & set(ids[:2])


def test_orchestrator_module_is_the_one_under_test():
    assert orch.ScriptedBackend is ScriptedBackend


def with_fact_result(result: str):
    profile = PROFILE.model_copy(deep=True)
    profile.experience[0].facts[0].result = result
    return profile


@pytest.mark.parametrize(
    "bracket", ["[15 to 20]", "[15-20]", "[15 min]", "[$15]", "[15+]", "[ten]", "[fifteen]", "[2x]"]
)
def test_any_bracket_holding_a_number_is_unconfirmed_whatever_its_shape(bracket):
    profile = with_fact_result(f"Cut checking time by {bracket}.")
    value = "ten" if "ten" in bracket else "fifteen" if "fifteen" in bracket else "15"
    text = f"Cut checking time by {value}." if "2x" not in bracket else "Cut checking time by 2x."
    flags = flags_for(text, profile=profile)
    f = next(f for f in flags if f.code == "UNCONFIRMED_NUMBER")
    assert f.severity == "danger"


def test_two_bracketed_numbers_in_one_fact_are_both_listed_when_used():
    profile = with_fact_result("Cut time from [30] minutes to [15] minutes.")
    f = next(
        f
        for f in flags_for("Cut time from 30 minutes to 15 minutes.", profile=profile)
        if f.code == "UNCONFIRMED_NUMBER"
    )
    assert f.items == ["[30]", "[15]"]
    only_one = next(
        f
        for f in flags_for("Cut time to 15 minutes.", profile=profile)
        if f.code == "UNCONFIRMED_NUMBER"
    )
    assert only_one.items == ["[15]"]


@pytest.mark.parametrize("suffix", ["%", "k", "x"])
def test_a_suffix_on_a_bracketed_number_is_still_unconfirmed(suffix):
    profile = with_fact_result(f"Improved speed by [15{suffix}].")
    flags = flags_for(f"Improved speed by [15{suffix}].", profile=profile)
    assert "UNCONFIRMED_NUMBER" in codes(flags)


def test_spaced_brackets_in_the_text_are_caught():
    assert "UNCONFIRMED_NUMBER" in codes(flags_for("Cut lookups from [ 15 ] minutes to 1 minute."))


def test_a_summary_citing_a_bracketed_fact_gets_unconfirmed_number_but_no_no_metric():
    from app.models import RewriteSummary

    profile = with_bracket_fact()
    summary = RewriteSummary(
        text="Engineer who cut stock lookups from [15] minutes.", fact_ids=["acme-intern-1"]
    )
    flags = validate(Rewrite(bullets=[], summary=summary), profile, CFG).flags
    assert "UNCONFIRMED_NUMBER" in codes(flags) and "NO_METRIC" not in codes(flags)
    assert all(f.bullet_id == "summary" for f in flags)


def test_the_preview_highlights_any_bracketed_number_shape():
    r = render(one_bullet_resume("Cut time by [15 to 20] minutes."), CFG, preview=True)
    assert '<span class="placeholder">[15 to 20]</span>' in r.html
