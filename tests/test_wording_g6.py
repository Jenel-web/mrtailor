"""G6: one clear sentence per bullet and an opening verb the cited facts support."""

from pathlib import Path

from app.config import load_config
from app.llm import LLMClient
from app.models import Bullet, Rewrite
from app.pipeline.rewrite import rewrite
from app.pipeline.validate import WORDING_PREFIX, validate
from app.profile import load_profile
from tests.test_rewrite import FakeBackend, bullet
from tests.test_selection_g4 import jd_of

CFG = load_config()
ROOT = Path(__file__).resolve().parent.parent
PROFILE = load_profile(ROOT / "fixtures" / "profile.ai.json", CFG)

QA1 = "cloud-user-group-qa-1"  # executed test cases from runbooks: regression testing
ATLAS8 = "atlas-8"  # a Python engine that parses browser forms


def wording(text: str, fact_id: str = QA1):
    entry = fact_id.rsplit("-", 1)[0]
    b = Bullet(id="b1", entry_id=entry, fact_ids=[fact_id], text=text)
    report = validate(Rewrite(bullets=[b]), PROFILE, CFG)
    kinds = [
        i.removeprefix(WORDING_PREFIX)
        for f in report.flags
        if f.code == "BAD_FORMAT"
        for i in f.items
        if i.startswith(WORDING_PREFIX)
    ]
    return kinds, report


def test_tested_is_honest_for_test_execution_but_audited_is_not():
    ok, _ = wording("Tested 2 staging web applications by running 10+ test cases from runbooks.")
    assert "verb" not in ok
    bad, report = wording("Audited 2 staging web applications with 10+ test cases from runbooks.")
    assert "verb" in bad
    msg = next(f.message for f in report.flags if "audited" in f.message)
    assert "do not show that action" in msg and "use the verb the facts support" in msg


def test_a_verb_the_facts_support_is_not_flagged():
    kinds, _ = wording("Benchmarked two local embedding models on held-out questions.", "atlas-3")
    assert kinds == []
    kinds, _ = wording("Secured violation logs against client tampering.", "proctorlite-2")
    assert kinds == []


def test_a_verb_with_no_support_in_the_facts_is_flagged_for_several_verbs():
    for verb in ("Secured", "Monitored", "Benchmarked", "Deployed", "Indexed", "Optimized"):
        kinds, _ = wording(f"{verb} the engine that parses browser forms.", ATLAS8)
        assert "verb" in kinds, verb


def test_a_verb_that_is_not_in_the_map_is_never_flagged_for_its_verb():
    kinds, _ = wording("Wrote a Python engine that parses browser forms.", ATLAS8)
    assert "verb" not in kinds


def test_two_sentences_in_one_bullet_are_flagged():
    kinds, _ = wording("Tested 2 applications. Filed 10+ issues from the runbooks.")
    assert "two_sentences" in kinds


def test_a_run_on_is_flagged_by_commas_ands_or_bys():
    commas = "Tested 2 applications, ran 10+ test cases, filed issues, and logged results."
    ands = "Tested 2 applications and ran 10+ test cases and filed issues and logged results."
    bys = "Tested 2 applications by running 10+ test cases by using runbooks."
    for text in (commas, ands, bys):
        kinds, _ = wording(text)
        assert "run_on" in kinds, text


def test_a_clean_single_sentence_has_no_wording_flag():
    kinds, _ = wording("Tested 2 staging web applications by running 10+ test cases from runbooks.")
    assert kinds == []


def test_garbled_phrases_are_flagged():
    for phrase in (
        "consisting of runbooks",
        "featuring regression tests",
        "as well as smoke tests",
    ):
        kinds, _ = wording(f"Tested 2 staging applications {phrase}.")
        assert "garbled" in kinds, phrase


def test_the_user_examples_from_the_qima_run_are_caught():
    # "Delivered ... with 25 shared components and no raw hex values built from a written design
    # system with shared tokens." (garbled run-on) and an unsupported "Audited" for QA testing.
    kinds, _ = wording(
        "Delivered a Next.js dashboard with 25 shared components and no raw hex values built "
        "from a written design system with shared tokens.",
        "atlas-7",
    )
    assert "garbled" in kinds
    kinds, _ = wording("Audited staging applications by running 10+ test cases.")
    assert "verb" in kinds


# ---- the rewrite stage asks once more for a better sentence ----------------------------


GOOD_QA = "Tested 2 staging web applications by running 10+ test cases from runbooks."
BAD_QA = "Audited 2 staging web applications with 10+ test cases from runbooks."


def run_rewrite(*script):
    from app.models import SelectedEntry, SelectedSection, Selection

    sel = Selection(
        include_summary=False,
        sections=[
            SelectedSection(
                kind="experience",
                reason="r",
                entries=[
                    SelectedEntry(
                        entry_id="cloud-user-group-qa",
                        section="experience",
                        score=0.9,
                        fact_ids=[QA1],
                    )
                ],
            )
        ],
    )
    backend = FakeBackend(*script)
    llm = LLMClient(CFG, backend=backend, sleep=lambda s: None)
    return rewrite(sel, jd_of("qa"), PROFILE, llm, CFG), backend


def reply_of(text):
    return {"bullets": [bullet("cloud-user-group-qa", [QA1], text)], "suggestions": []}


def test_the_prompt_asks_for_one_clear_sentence_and_an_honest_verb():
    _, backend = run_rewrite(reply_of(GOOD_QA))
    p = backend.prompts[0]
    assert "ONE clear sentence" in p
    assert "Tested" in p and "Audited" in p  # the verb example
    assert "at most 2 commas" in p


def test_a_bullet_with_a_dishonest_verb_is_rewritten_once_and_the_better_one_is_kept():
    result, backend = run_rewrite(reply_of(BAD_QA), reply_of(GOOD_QA))
    assert [b.text for b in result.rewrite.bullets] == [GOOD_QA]
    assert len(backend.prompts) == 2
    assert "SECOND TRY" in backend.prompts[1] and "audited" in backend.prompts[1].lower()
    assert not [f for f in result.report.flags if f.code == "BAD_FORMAT"]
    assert any("wording" in n for n in result.notes)


def test_if_the_second_try_is_no_better_the_first_bullet_is_kept_with_its_flag():
    result, backend = run_rewrite(reply_of(BAD_QA), reply_of(BAD_QA))
    assert [b.text for b in result.rewrite.bullets] == [BAD_QA]
    assert len(backend.prompts) == 2  # never a third call
    assert any(f.code == "BAD_FORMAT" for f in result.report.flags)


def test_a_clean_bullet_costs_no_second_call():
    _, backend = run_rewrite(reply_of(GOOD_QA))
    assert len(backend.prompts) == 1


# ---- audit follow-up: the second try can never make a bullet worse ----------------------


def kept_after(second_text, fact_ids=(QA1,)):
    second = {"bullets": [bullet("cloud-user-group-qa", list(fact_ids), second_text)]}
    result, backend = run_rewrite(reply_of(BAD_QA), second)
    return result, backend


def test_a_second_try_with_an_invented_number_is_not_swapped_in():
    result, _ = kept_after("Tested 2 staging web applications by running 77 test cases.")
    assert [b.text for b in result.rewrite.bullets] == [BAD_QA]


def test_a_second_try_with_an_invented_tool_is_not_swapped_in():
    result, _ = kept_after("Tested 2 staging web applications by running Selenium suites.")
    assert [b.text for b in result.rewrite.bullets] == [BAD_QA]


def test_a_second_try_with_empty_text_is_not_swapped_in():
    for text in ("", "   "):
        result, _ = kept_after(text)
        assert [b.text for b in result.rewrite.bullets] == [BAD_QA]


def test_a_second_try_citing_other_facts_is_not_swapped_in():
    result, _ = kept_after(GOOD_QA, fact_ids=("cloud-user-group-qa-2",))
    assert [b.text for b in result.rewrite.bullets] == [BAD_QA]


def test_a_second_try_citing_a_fact_outside_the_selection_is_not_swapped_in():
    result, _ = kept_after(GOOD_QA, fact_ids=("atlas-1",))
    assert [b.text for b in result.rewrite.bullets] == [BAD_QA]


def test_a_failing_second_try_keeps_the_first_bullet():
    from app.llm import LLMError

    class Failing(FakeBackend):
        def generate(self, *a, **k):
            if len(self.prompts) >= 1:
                self.prompts.append("x")
                raise LLMError("rewrite", "down", "p")
            return super().generate(*a, **k)

    from app.models import SelectedEntry, SelectedSection, Selection

    sel = Selection(
        include_summary=False,
        sections=[
            SelectedSection(
                kind="experience",
                reason="r",
                entries=[
                    SelectedEntry(
                        entry_id="cloud-user-group-qa",
                        section="experience",
                        score=0.9,
                        fact_ids=[QA1],
                    )
                ],
            )
        ],
    )
    backend = Failing(reply_of(BAD_QA))
    llm = LLMClient(CFG, backend=backend, sleep=lambda s: None)
    result = rewrite(sel, jd_of("qa"), PROFILE, llm, CFG)
    assert [b.text for b in result.rewrite.bullets] == [BAD_QA]
    assert any("Wording retry failed" in n for n in result.notes)
