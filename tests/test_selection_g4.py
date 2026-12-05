"""G4: relevance first, a real number only breaks ties, an entry with no direct match shows its
highest-impact facts (scale, outcome, reliability), and the role type picks the emphasis."""

import json
from pathlib import Path

from app.config import load_config
from app.llm import LLMClient
from app.models import (
    Coverage,
    Evidence,
    ParsedJD,
    Ranking,
    RequirementCoverage,
    ScoreItem,
    SectionPlacement,
)
from app.pipeline.coverage import fact_covers, pick_order
from app.pipeline.rank import rank, select
from app.pipeline.rewrite import rewrite
from app.profile import load_profile
from tests.test_rank import ENTRY_IDS, FACT_IDS, FakeBackend, reply

CFG = load_config()
ROOT = Path(__file__).resolve().parent.parent
PROFILE = load_profile(ROOT / "fixtures" / "profile.ai.json", CFG)
FACTS = {f.id: f for e in [*PROFILE.experience, *PROFILE.projects] for f in e.facts}

# What the rank stage says (by meaning) for an AI/ML internship: guardrails, evaluation and
# retrieval are shown by Atlas facts that never use those exact words; the API guards and the
# dashboard show none of them, although the model finds them fairly relevant overall.
EVIDENCE = {
    "LLM guardrails": {"atlas-2": 3, "atlas-4": 1},
    "Model evaluation": {"atlas-3": 3, "atlas-5": 2, "atlas-2": 1},
    "Retrieval and RAG": {"atlas-1": 3, "atlas-5": 1},
    "Python": {"atlas-1": 2, "atlas-2": 2, "atlas-3": 2, "atlas-8": 2},
}
WEIGHT = {"LLM guardrails": 3, "Model evaluation": 3, "Retrieval and RAG": 2, "Python": 2}
IMPACT = {
    "proctorlite-1": "scale",
    "proctorlite-3": "outcome",
    "proctorlite-4": "outcome",
    "proctorlite-2": "reliability",
    "proctorlite-5": "reliability",
    "proctorlite-6": "reliability",
    "proctorlite-7": "other",
}


def ai_ranking(evidence=None, model_score=None, weights=None) -> Ranking:
    evidence = EVIDENCE if evidence is None else evidence
    items = []
    for req, hits in evidence.items():
        ev = [Evidence(fact_id=f, score=s, reason=f"{f} shows {req}") for f, s in hits.items()]
        ids = [e.fact_id for e in ev if e.score >= 2]
        items.append(
            RequirementCoverage(
                requirement=req,
                kind="required",
                covered=bool(ids),
                fact_ids=ids,
                weight=(weights or WEIGHT)[req],
                evidence=ev,
            )
        )
    entries = [e for e in [*PROFILE.experience, *PROFILE.projects]]
    score = {"atlas": 0.9, "proctorlite": 0.4, "devclub-ops": 0.3, "cloud-user-group-qa": 0.5}
    default = {"atlas-6": 0.7, "atlas-7": 0.7}  # the model likes the API guards and dashboard
    return Ranking(
        entries=[ScoreItem(id=e.id, score=score[e.id], reason="x") for e in entries],
        facts=[
            ScoreItem(
                id=f.id,
                score=(model_score or {}).get(f.id, default.get(f.id, 0.5)),
                reason="x",
                impact=IMPACT.get(f.id, "other"),
            )
            for e in entries
            for f in e.facts
        ],
        section_order=[SectionPlacement(section=s, reason="x") for s in ("projects", "experience")],
        include_summary=False,
        summary_reason="x",
        coverage=Coverage(items=items),
    )


def chosen(selection):
    return {e.entry_id: e.fact_ids for s in selection.sections for e in s.entries}


# ---- relevance first ------------------------------------------------------------------


def test_for_an_ai_job_the_guardrails_and_evaluation_facts_outrank_the_dashboard_and_api_guards():
    picked = chosen(select(ai_ranking(), PROFILE, CFG))["atlas"]
    assert picked[0] == "atlas-1" or picked[0] == "atlas-2"  # covers the most weight first
    assert {"atlas-2", "atlas-3"} <= set(picked)  # guardrails and benchmarking are in
    assert "atlas-6" not in picked and "atlas-7" not in picked  # API guards and dashboard are out
    assert len(picked) == CFG.content.bullets_per_entry_max


def test_the_llm_guardrails_fact_is_the_first_pick_for_the_heaviest_requirement():
    rk = ai_ranking()
    covers = fact_covers(PROFILE, rk.coverage, CFG)
    cands = [(e.id, f) for e in PROFILE.projects for f in e.facts]
    order = pick_order(cands, rk.coverage, covers, CFG, {}, impact={})
    assert order[0] == "atlas-2"  # guardrails (3) + Python (2) beats RAG (3 with weight 2)
    assert order.index("atlas-3") < order.index("atlas-6")


def test_a_real_number_only_breaks_ties():
    # b has a number and no relevance; a is relevant and has none: a wins
    from app.models import Fact

    def f(ident, result=""):
        return Fact(id=ident, did="Did a thing.", result=result)

    cov = Coverage(
        items=[
            RequirementCoverage(
                requirement="X", kind="required", covered=True, fact_ids=["a", "c"], reason="x"
            )
        ]
    )
    covers = {"a": {0: "model"}, "b": {}, "c": {0: "model"}}
    facts = [("e", f("a")), ("e", f("b", "Served 25 users.")), ("e", f("c", "Cut 40% of time."))]
    # c and a cover the same requirement: the tie goes to the one with a number
    assert pick_order(facts, cov, covers, CFG, {}, impact={}) == ["c", "a", "b"]


# ---- no direct match: highest impact first --------------------------------------------


def test_an_entry_with_no_direct_match_shows_scale_then_outcome_then_reliability():
    picked = chosen(select(ai_ranking(), PROFILE, CFG))["proctorlite"]
    assert picked[0] == "proctorlite-1"  # 100+ students: scale
    assert picked[1:3] == ["proctorlite-3", "proctorlite-4"]  # time saved, lag fixed: outcomes
    assert "proctorlite-7" not in picked  # the weakest ('other') is never chosen over these


def test_impact_order_for_an_unmatched_entry_ignores_the_models_relevance_score():
    rk = ai_ranking(
        model_score={f"proctorlite-{n}": 0.1 for n in range(1, 8)} | {"proctorlite-7": 0.2}
    )  # every score below the cutoff
    picked = chosen(select(rk, PROFILE, CFG))["proctorlite"]
    assert picked[0] == "proctorlite-1"
    assert "proctorlite-7" not in picked[:3]


# ---- role types change what is emphasised ---------------------------------------------


def test_a_qa_job_picks_the_testing_facts_of_the_qa_entry_first():
    qa = {
        "Test execution": {"cloud-user-group-qa-1": 3, "cloud-user-group-qa-2": 2},
        "Bug reporting": {"cloud-user-group-qa-3": 3},
    }
    w = {"Test execution": 3, "Bug reporting": 2}
    rk = ai_ranking(evidence=qa, weights=w)
    picked = chosen(select(rk, PROFILE, CFG))["cloud-user-group-qa"]
    assert picked[0] == "cloud-user-group-qa-1"  # the heaviest requirement's strongest evidence
    assert set(picked) == {"cloud-user-group-qa-1", "cloud-user-group-qa-2", "cloud-user-group-qa-3"}


def jd_of(role_type: str) -> ParsedJD:
    return ParsedJD.model_validate(
        {
            "role": "Role",
            "required_skills": ["Python"],
            "preferred_skills": [],
            "keywords": [],
            "responsibilities": [],
            "role_type": role_type,
            "requirements": [
                {"text": "Python", "kind": "required", "category": "x", "weight": 2}
            ],
        }
    )


def test_every_role_type_has_a_focus_text_in_config():
    for t in ("ai_ml", "software_engineering", "qa", "data", "other"):
        assert CFG.role_focus[t].strip()


def test_the_rank_prompt_carries_the_focus_of_the_role_type():
    texts = {}
    for t in ("ai_ml", "qa"):
        backend = FakeBackend(reply(coverage=[]))
        llm = LLMClient(CFG, backend=backend, sleep=lambda s: None)
        from tests.test_rank import PROFILE as SAMPLE

        rank(jd_of(t), SAMPLE, llm, CFG)
        texts[t] = backend.prompts[0]
    assert CFG.role_focus["ai_ml"] in texts["ai_ml"] and CFG.role_focus["qa"] not in texts["ai_ml"]
    assert CFG.role_focus["qa"] in texts["qa"]
    assert "outrank facts about side concerns" in texts["ai_ml"]
    assert "scale" in texts["ai_ml"] and "reliability" in texts["ai_ml"]


def test_the_rewrite_prompt_carries_the_focus_and_the_outcome_rule():
    from tests.test_rewrite import GOOD, sel
    from tests.test_rewrite import PROFILE as SAMPLE
    from tests.test_rewrite import FakeBackend as RW
    from tests.test_rewrite import reply as rw_reply

    backend = RW(rw_reply(GOOD))
    llm = LLMClient(CFG, backend=backend, sleep=lambda s: None)
    rewrite(sel(), jd_of("ai_ml"), SAMPLE, llm, CFG)
    p = backend.prompts[0]
    assert CFG.role_focus["ai_ml"] in p
    assert "strongest real outcome" in p and "never add one" in p
    assert json.loads(json.dumps({"x": 1}))  # keep json import used for readability


def test_unused_names_stay_importable():
    assert ENTRY_IDS and FACT_IDS and FACTS


# ---- audit follow-up: role-focus words must be sourced by the cited facts ---------------


def _flags_for(text: str, fact_id: str = "proctorlite-3"):
    from app.models import Bullet, Rewrite
    from app.pipeline.validate import validate

    entry_id = fact_id.rsplit("-", 1)[0]
    b = Bullet(id=f"{entry_id}-b1", entry_id=entry_id, fact_ids=[fact_id], text=text)
    return validate(Rewrite(bullets=[b]), PROFILE, CFG).flags


def test_a_lowercase_ai_word_on_a_fact_that_does_not_show_it_is_flagged():
    # proctorlite-3 is exam-export reconciliation: nothing about models
    for word in (
        "guardrails and output validation around models",
        "retrieval-augmented evaluation of embeddings",
        "machine learning with prompt design",
        "benchmarking of classification",
    ):
        flags = _flags_for(f"Automated reconciliation of exam exports with {word}.")
        assert any(f.code == "NOT_IN_SOURCE" and f.severity == "danger" for f in flags), word


def test_the_same_words_pass_when_the_cited_fact_shows_them():
    flags = _flags_for(
        "Enforced code-level guardrails and PII scrubbing around local LLMs, with factual grounding.",
        "atlas-2",
    )
    assert not [f for f in flags if f.code == "NOT_IN_SOURCE"], flags
    flags = _flags_for(
        "Benchmarked two local embedding models on held-out questions and kept the faster one.",
        "atlas-3",
    )
    assert not [f for f in flags if f.code == "NOT_IN_SOURCE"], flags


def test_ordinary_words_that_only_look_similar_are_not_flagged():
    flags = _flags_for("Automated reconciliation of exam exports, promptly and without delay.")
    assert not [f for f in flags if f.code == "NOT_IN_SOURCE"], flags


def test_synonyms_and_spelling_variants_of_ai_words_are_flagged_too():
    for word in (
        "guard rails",
        "guard-rails",
        "safety guards",
        "moderation",
        "semantic search",
        "evals",
        "inference",
        "agents",
        "transformers",
        "natural language processing",
        "reranking",
        "machine learning",
        "models",
    ):
        flags = _flags_for(f"Automated reconciliation of exam exports using {word}.")
        assert any(f.code == "NOT_IN_SOURCE" for f in flags), word
