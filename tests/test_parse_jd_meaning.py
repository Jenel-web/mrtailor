"""G2: the JD is read by meaning: role type, weighted requirements, related concepts.
Related concepts steer matching only; they never reach the writing stages."""

import json

from app.config import load_config
from app.llm import LLMClient
from app.models import ParsedJD
from app.pipeline.parse_jd import parse_jd
from app.pipeline.rewrite import rewrite
from tests.jd_sample import JD_TEXT
from tests.test_parse_jd import REPLY, fake_llm
from tests.test_rewrite import GOOD, PROFILE, FakeBackend, reply, sel

CFG = load_config()


def with_extras(**changes):
    return json.dumps({**REPLY, **changes})


def test_role_type_and_requirements_are_parsed():
    llm, _ = fake_llm(json.dumps(REPLY))
    jd = parse_jd(JD_TEXT, llm, CFG)
    assert jd.role_type == "software_engineering"
    req = jd.requirements[0]
    assert (req.text, req.kind, req.category, req.weight) == ("Python", "required", "backend", 3)
    assert req.related_concepts == ["FastAPI", "scripting"]


def test_prompt_asks_for_meaning_with_the_guardrails_and_evaluation_examples():
    llm, backend = fake_llm(json.dumps(REPLY))
    parse_jd(JD_TEXT, llm, CFG)
    p = backend.prompts[0]
    assert "role_type" in p and "related_concepts" in p
    assert "PII scrubbing" in p and "held-out test sets" in p and "anomaly detection" in p
    assert "never added to the candidate's resume" in p


def test_unknown_role_type_bad_weight_and_blank_items_are_repaired():
    reqs = [
        {"text": " ", "kind": "required", "category": "x", "weight": 3, "related_concepts": []},
        {
            "text": "SQL",
            "kind": "required",
            "category": "",
            "weight": 9,
            "related_concepts": [" joins ", "joins", ""],
        },
        {"text": "Docs", "kind": "preferred", "category": "c", "weight": 0, "related_concepts": []},
    ]
    llm, _ = fake_llm(with_extras(requirements=reqs))
    jd = parse_jd(JD_TEXT, llm, CFG)
    assert [r.text for r in jd.requirements] == ["SQL", "Docs"]
    sql, docs = jd.requirements
    assert sql.kind == "required" and sql.weight == 3 and sql.category == "general"
    assert sql.related_concepts == ["joins"]
    assert docs.kind == "preferred" and docs.weight == 1


def test_clean_repairs_a_role_type_or_kind_the_schema_did_not_catch():
    from app.pipeline.parse_jd import _clean

    out = _clean({**REPLY, "role_type": "astronaut", "requirements": [{"text": "A", "kind": "x"}]})
    assert out["role_type"] == "other"
    assert out["requirements"][0]["kind"] == "required" and out["requirements"][0]["weight"] == 2


def test_a_reply_without_the_new_fields_still_loads_into_the_model():
    old = {k: v for k, v in REPLY.items() if k not in ("role_type", "requirements")}
    jd = ParsedJD.model_validate(old)
    assert jd.role_type == "other" and jd.requirements == []


def test_related_concepts_never_reach_the_writing_prompt():
    jd = ParsedJD.model_validate(
        {
            **REPLY,
            "requirements": [
                {
                    "text": "LLM guardrails",
                    "kind": "required",
                    "category": "ML/LLM",
                    "weight": 3,
                    "related_concepts": ["zebra-grounding", "quokka-validation"],
                }
            ],
        }
    )
    assert "zebra-grounding" not in json.dumps(jd.for_writing())
    backend = FakeBackend(reply(GOOD))
    llm = LLMClient(CFG, backend=backend, sleep=lambda s: None)
    rewrite(sel(), jd, PROFILE, llm, CFG)
    prompt = backend.prompts[0]
    assert "LLM guardrails" in prompt  # the requirement itself may be seen
    assert "zebra-grounding" not in prompt and "quokka-validation" not in prompt
