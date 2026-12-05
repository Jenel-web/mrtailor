"""G3: facts are judged against each requirement and its related concepts by meaning
(score 0-3 with a reason). Code derives the verdict; coverage.json keeps the reasons."""

from app.models import Coverage, Evidence, ParsedJD, RequirementCoverage
from app.pipeline.coverage import build_report, fact_covers, pick_order
from tests.test_rank import CFG, FACT_SCORES, PROFILE, reply, run_rank

JD_AI = ParsedJD.model_validate(
    {
        "role": "AI Intern",
        "required_skills": ["LLMs"],
        "preferred_skills": [],
        "keywords": [],
        "responsibilities": [],
        "role_type": "ai_ml",
        "requirements": [
            {
                "text": "LLM guardrails",
                "kind": "required",
                "category": "ML/LLM",
                "weight": 3,
                "related_concepts": ["output validation", "PII scrubbing", "grounding", "quokka-audit"],
            },
            {
                "text": "Evaluation",
                "kind": "preferred",
                "category": "ML/LLM",
                "weight": 2,
                "related_concepts": ["benchmarks", "held-out test sets"],
            },
        ],
    }
)


def cov(*rows):
    return [{"requirement": t, "covered": False, "fact_ids": [], "reason": "r", **r} for t, r in rows]


def ev(fact_id, score, reason="why"):
    return {"fact_id": fact_id, "score": score, "reason": reason}


def test_the_prompt_gives_requirements_with_concepts_and_asks_for_meaning():
    _, backend = run_rank(reply(coverage=[]), JD_AI)
    p = backend.prompts[0]
    assert "PII scrubbing" in p and "held-out test sets" in p  # concepts reach the rank stage
    assert "Judge by MEANING" in p
    assert '"weight": 3' in p
    assert "evidence" in p and "impact" in p
    assert p.count("quokka-audit") == 1  # listed once, not again in the JOB json


def test_score_two_or_three_covers_and_one_does_not():
    data = reply(
        coverage=cov(
            ("LLM guardrails", {"evidence": [ev("acme-intern-1", 2), ev("acme-intern-2", 1)]}),
            ("Evaluation", {"evidence": [ev("acme-intern-3", 1)]}),
        )
    )
    ranking, _ = run_rank(data, JD_AI)
    g, e = ranking.coverage.items
    assert g.covered and g.fact_ids == ["acme-intern-1"]
    assert [x.fact_id for x in g.evidence] == ["acme-intern-1", "acme-intern-2"]  # best first
    assert not e.covered and e.fact_ids == [] and e.evidence[0].score == 1


def test_the_models_own_covered_flag_cannot_override_the_scores():
    row = {"covered": True, "fact_ids": ["acme-intern-1"], "evidence": [ev("acme-intern-1", 1)]}
    ranking, _ = run_rank(reply(coverage=cov(("LLM guardrails", row), ("Evaluation", {}))), JD_AI)
    assert not ranking.coverage.items[0].covered


def test_unknown_fact_ids_are_dropped_and_scores_clamped():
    data = reply(
        coverage=cov(
            (
                "LLM guardrails",
                {"evidence": [ev("ghost-1", 3), ev("acme-intern-1", 9), ev("acme-intern-2", -4)]},
            ),
            ("Evaluation", {"evidence": []}),
        )
    )
    ranking, _ = run_rank(data, JD_AI)
    item = ranking.coverage.items[0]
    assert [(x.fact_id, x.score) for x in item.evidence] == [
        ("acme-intern-1", 3),
        ("acme-intern-2", 0),
    ]
    assert any("ghost-1" in n for n in ranking.notes)


def test_requirement_weight_and_text_come_from_the_parsed_jd():
    ranking, _ = run_rank(reply(coverage=cov(("LLM guardrails", {}), ("Evaluation", {}))), JD_AI)
    assert [(i.requirement, i.kind, i.weight) for i in ranking.coverage.items] == [
        ("LLM guardrails", "required", 3),
        ("Evaluation", "preferred", 2),
    ]


def test_fact_impact_is_kept():
    facts = [
        {"id": k, "score": v, "reason": "r", "impact": "scale" if k == "acme-intern-1" else "outcome"}
        for k, v in FACT_SCORES.items()
    ]
    ranking, _ = run_rank(reply(facts=facts, coverage=[]), JD_AI)
    impact = {i.id: i.impact for i in ranking.facts}
    assert impact["acme-intern-1"] == "scale" and impact["acme-intern-2"] == "outcome"


def test_an_impact_outside_the_schema_never_gets_through():
    import pytest

    from app.llm import LLMError

    facts = [{"id": k, "score": v, "reason": "r", "impact": "huge"} for k, v in FACT_SCORES.items()]
    with pytest.raises((LLMError, IndexError)):
        run_rank(reply(facts=facts, coverage=[]), JD_AI)


def test_a_missing_impact_defaults_to_other():
    ranking, _ = run_rank(reply(coverage=[]), JD_AI)
    assert {i.impact for i in ranking.facts} == {"other"}


def test_coverage_report_keeps_each_fact_reason_and_hides_score_zero():
    items = [
        RequirementCoverage(
            requirement="LLM guardrails",
            kind="required",
            covered=True,
            fact_ids=["acme-intern-1"],
            weight=3,
            evidence=[
                Evidence(fact_id="acme-intern-1", score=3, reason="guardrails around local LLMs"),
                Evidence(fact_id="acme-intern-2", score=0, reason="unrelated"),
            ],
        )
    ]
    cover = Coverage(items=items)
    covers = fact_covers(PROFILE, cover, CFG)
    report = build_report(cover, covers, [("acme-intern-b1", ["acme-intern-1"])])
    got = report.items[0]
    assert got.bullet_ids == ["acme-intern-b1"]
    assert [(e.fact_id, e.score, e.reason) for e in got.evidence] == [
        ("acme-intern-1", 3, "guardrails around local LLMs")
    ]


def test_a_score_three_fact_is_picked_before_a_score_two_fact_for_the_same_requirement():
    items = [
        RequirementCoverage(
            requirement="LLM guardrails",
            kind="required",
            covered=True,
            fact_ids=["acme-intern-2", "acme-intern-1"],
            weight=3,
            evidence=[
                Evidence(fact_id="acme-intern-2", score=2, reason="b"),
                Evidence(fact_id="acme-intern-1", score=3, reason="a"),
            ],
        )
    ]
    cover = Coverage(items=items)
    covers = fact_covers(PROFILE, cover, CFG)
    facts = {f.id: f for e in PROFILE.experience for f in e.facts}
    cand = [("acme-intern", facts["acme-intern-2"]), ("acme-intern", facts["acme-intern-1"])]
    order = pick_order(cand, cover, covers, CFG, {}, set(), set())
    assert order[0] == "acme-intern-1"
