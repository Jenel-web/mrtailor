"""G7: the three job types of the QIMA problem, end to end on the fictional AI profile.

Each run is the real pipeline (selection, rewrite checks, fit loop, Chromium, PDF) with scripted
model replies: the replies are what a model that judges BY MEANING would say for that job (G2-G3).
So these tests check what the code does with such a judgement: pick, order, validate, render. They
do NOT prove the live model judges that way; test_rank_live.py and the manual steps in docs/state.md do.

Fill: fixtures/profile.ai.json is small, so each run must be 95-100% full OR carry the honest
UNDER_FILLED warning. A pass through the warning is not a verified 95% fill.
"""

import json
import re
from pathlib import Path

import fitz
import pytest

from app.config import load_config
from app.llm import LLMClient
from app.models import ParsedJD
from app.pipeline.orchestrator import run_pipeline
from app.profile import load_profile
from app.runs import RunStore
from tests.test_orchestrator import ScriptedBackend

CFG = load_config()
ROOT = Path(__file__).resolve().parent.parent
PROFILE = load_profile(ROOT / "fixtures" / "profile.ai.json", CFG)
JDS = ROOT / "fixtures" / "jds"
FACTS = {f.id: f for e in [*PROFILE.experience, *PROFILE.projects] for f in e.facts}
ENTRY_OF = {f.id: e.id for e in [*PROFILE.experience, *PROFILE.projects] for f in e.facts}
ENTRIES = [*PROFILE.experience, *PROFILE.projects]

# fact ids that show an AI concept (LLM, guardrails, evaluation, retrieval) by meaning
AI_FACTS = {"atlas-1", "atlas-2", "atlas-3", "atlas-5"}
GUARDRAILS_FACT = "atlas-2"


def req(text, kind, category, weight, related):
    return {
        "text": text,
        "kind": kind,
        "category": category,
        "weight": weight,
        "related_concepts": related,
    }


PARSED = {
    "aiml_qima": {
        "role": "AI/ML Intern",
        "company": "QIMA",
        "role_type": "ai_ml",
        "required_skills": ["Python", "LLM agents", "Machine learning"],
        "preferred_skills": ["Evaluation frameworks"],
        "keywords": ["AI agents", "guardrails", "evaluation", "retrieval"],
        "responsibilities": ["Build AI agents", "Evaluate AI solutions"],
        "requirements": [
            req("Python", "required", "programming", 2, ["scripting"]),
            req("LLM guardrails", "required", "ML/LLM", 3, ["PII scrubbing", "output validation"]),
            req("Model evaluation", "required", "ML/LLM", 3, ["benchmarks", "held-out tests"]),
            req("Retrieval and RAG", "preferred", "ML/LLM", 2, ["vector search", "embeddings"]),
        ],
    },
    "softwareeng_manulife": {
        "role": "Software Engineer Intern",
        "company": "Manulife",
        "role_type": "software_engineering",
        "required_skills": ["Java", "Python", "React JS", "Testing and Automation"],
        "preferred_skills": ["Agile", "API-driven development"],
        "keywords": ["API", "testing", "CI"],
        "responsibilities": ["Build features", "Write tests"],
        "requirements": [
            req("Java", "required", "backend", 2, []),
            req("Python", "required", "backend", 2, []),
            req("React JS", "required", "frontend", 2, ["TypeScript"]),
            req("Testing and Automation", "required", "QA", 2, ["end-to-end tests"]),
            req("API-driven development", "preferred", "backend", 2, ["REST", "FastAPI"]),
        ],
    },
    "qa_ops_harborline": {
        "role": "QA and Release Operations Intern",
        "company": "Harborline Systems",
        "role_type": "qa",
        "required_skills": ["Test execution", "Bug reporting", "Scripting in Python or JavaScript"],
        "preferred_skills": ["Postman", "GitHub issues", "Event coordination"],
        "keywords": ["regression", "runbooks", "sign-off"],
        "responsibilities": ["Run test cases", "Report bugs", "Coordinate releases"],
        "requirements": [
            req("Functional and regression testing", "required", "QA", 3, ["runbooks"]),
            req("Bug reporting", "required", "QA", 3, ["GitHub issues"]),
            req("Scripting in Python or JavaScript", "required", "programming", 2, []),
            req("Postman or Playwright", "preferred", "QA", 2, ["end-to-end tests"]),
            req("Coordinating teams and events", "preferred", "communication", 2, ["logistics"]),
        ],
    },
}

# requirement -> {fact id: score 0-3}, the model's judgement by meaning
EVIDENCE = {
    "aiml_qima": {
        "Python": {"atlas-1": 2, "atlas-2": 2, "atlas-3": 2, "atlas-8": 2},
        "LLM guardrails": {"atlas-2": 3, "atlas-4": 1},
        "Model evaluation": {"atlas-3": 3, "atlas-5": 2, "atlas-2": 1},
        "Retrieval and RAG": {"atlas-1": 3, "atlas-5": 1},
    },
    "softwareeng_manulife": {
        "Java": {},
        "Python": {"atlas-8": 2, "atlas-6": 2, "atlas-1": 1},
        "React JS": {"proctorlite-1": 3, "atlas-7": 2, "proctorlite-7": 2},
        "Testing and Automation": {
            "proctorlite-5": 3,
            "proctorlite-4": 2,
            "cloud-user-group-qa-1": 2,
        },
        "API-driven development": {"atlas-6": 3, "proctorlite-2": 1},
    },
    "qa_ops_harborline": {
        "Functional and regression testing": {"cloud-user-group-qa-1": 3, "proctorlite-5": 2},
        "Bug reporting": {"cloud-user-group-qa-3": 3, "cloud-user-group-qa-2": 2},
        "Scripting in Python or JavaScript": {"atlas-8": 2, "proctorlite-3": 1},
        "Postman or Playwright": {"cloud-user-group-qa-1": 2, "proctorlite-5": 3},
        "Coordinating teams and events": {
            "devclub-ops-1": 3,
            "devclub-ops-2": 3,
            "devclub-ops-3": 2,
        },
    },
}
# the entries the model finds relevant, per job
ENTRY_SCORE = {
    "aiml_qima": {
        "atlas": 0.95,
        "proctorlite": 0.4,
        "cloud-user-group-qa": 0.5,
        "devclub-ops": 0.2,
    },
    "softwareeng_manulife": {
        "atlas": 0.7,
        "proctorlite": 0.9,
        "cloud-user-group-qa": 0.6,
        "devclub-ops": 0.2,
    },
    "qa_ops_harborline": {
        "atlas": 0.3,
        "proctorlite": 0.6,
        "cloud-user-group-qa": 0.95,
        "devclub-ops": 0.7,
    },
}
IMPACT = {
    "proctorlite-1": "scale",
    "proctorlite-3": "outcome",
    "proctorlite-4": "outcome",
    "proctorlite-2": "reliability",
    "proctorlite-5": "reliability",
}


def rank_reply(name):
    rows = []
    for r in PARSED[name]["requirements"]:
        hits = EVIDENCE[name][r["text"]]
        rows.append(
            {
                "requirement": r["text"],
                "covered": any(s >= 2 for s in hits.values()),
                "fact_ids": [f for f, s in hits.items() if s >= 2],
                "reason": "judged by meaning",
                "evidence": [
                    {"fact_id": f, "score": s, "reason": f"{f} shows {r['text']}"}
                    for f, s in hits.items()
                ],
            }
        )
    return {
        "entries": [{"id": e.id, "score": ENTRY_SCORE[name][e.id], "reason": "x"} for e in ENTRIES]
        + [{"id": PROFILE.education[0].id, "score": 0.5, "reason": "degree"}],
        "facts": [
            {"id": f.id, "score": 0.5, "reason": "x", "impact": IMPACT.get(f.id, "other")}
            for e in ENTRIES
            for f in e.facts
        ]
        + [
            {"id": f.id, "score": 0.4, "reason": "x", "impact": "other"}
            for f in PROFILE.education[0].facts
        ],
        "section_order": [
            {"section": s, "reason": "x"} for s in ("projects", "experience", "education")
        ],
        "include_summary": False,
        "summary_reason": "not needed",
        "coverage": rows,
    }


class JobBackend(ScriptedBackend):
    """ScriptedBackend, but parse_jd and rank answer for the job being run."""

    def __init__(self, name, blind=False):
        super().__init__()
        self.name = name
        self.blind = blind  # True: a model that matches words only and likes the API/dashboard

    def generate(self, model, prompt, schema, temperature, timeout):
        if prompt.startswith("You read a job description"):
            self.stages.append("parse_jd")
            return json.dumps(PARSED[self.name])
        if prompt.startswith("You rank a candidate"):
            self.stages.append("rank")
            data = rank_reply(self.name)
            if self.blind:
                for row in data["coverage"]:
                    row.update(evidence=[], covered=False, fact_ids=[])
                for f in data["facts"]:
                    f["score"] = 0.8 if f["id"] in {"atlas-6", "atlas-7"} else 0.5
            return json.dumps(data)
        return super().generate(model, prompt, schema, temperature, timeout)


@pytest.fixture(scope="module")
def runs(tmp_path_factory):
    cfg = CFG.model_copy(
        update={
            "paths": CFG.paths.model_copy(
                update={"runs_dir": tmp_path_factory.mktemp("g7") / "runs"}
            )
        }
    )
    out = {}
    for name in PARSED:
        llm = LLMClient(cfg, backend=JobBackend(name), sleep=lambda s: None)
        text = next(JDS.glob(f"{name}.txt")).read_text("utf-8")
        out[name] = run_pipeline(text, PROFILE, llm, cfg, store=RunStore(cfg.paths.runs_dir))
    return out


def bullets(run):
    return [b for s in run.content.sections for e in s.entries for b in e.bullets]


def pdf_text(run):
    return "\n".join(p.get_text() for p in fitz.open(str(run.pdf_path)))


def chosen_facts(run):
    return {fid for b in bullets(run) for fid in b.fact_ids}


def languages(run):
    skills = next(s for s in run.content.sections if s.kind == "skills")
    return next(g for g in skills.skills if g.category.lower().startswith("lang")).items


# ---- the fixtures themselves -------------------------------------------------------------


def test_the_three_job_fixtures_exist_and_parse():
    for name, parsed in PARSED.items():
        assert (JDS / f"{name}.txt").is_file(), name
        jd = ParsedJD.model_validate(parsed)
        assert jd.requirements and jd.for_writing()["requirements"]
    types = {p["role_type"] for p in PARSED.values()}
    assert types == {"ai_ml", "software_engineering", "qa"}


def test_every_scripted_fact_id_exists_in_the_profile():
    for name, per in EVIDENCE.items():
        for hits in per.values():
            assert set(hits) <= set(FACTS), name


# ---- checks that hold for every job -------------------------------------------------------


@pytest.mark.parametrize("name", list(PARSED))
def test_no_asterisk_anywhere_in_the_output(name, runs):
    run = runs[name]
    assert "*" not in pdf_text(run)
    assert "*" not in Path(run.html_path).read_text("utf-8").split("<body", 1)[1]
    assert not [b for b in bullets(run) if "*" in b.text]


@pytest.mark.parametrize("name", list(PARSED))
def test_every_bullet_cites_facts_of_its_own_entry(name, runs):
    run = runs[name]
    assert bullets(run)
    for s in run.content.sections:
        for e in s.entries:
            for b in e.bullets:
                assert b.fact_ids, b.text
                assert all(f in FACTS or f.startswith("edu-") for f in b.fact_ids), b.fact_ids
                assert all(ENTRY_OF.get(f, e.id) == e.id for f in b.fact_ids)


@pytest.mark.parametrize("name", list(PARSED))
def test_one_page_and_filled_or_the_honest_warning(name, runs):
    run = runs[name]
    assert run.pages == 1
    in_range = CFG.fit.fill_min <= run.fill <= CFG.fit.fill_max
    under = run.fill < CFG.fit.fill_min and any(w.startswith("UNDER_FILLED") for w in run.warnings)
    assert in_range or under, f"{name}: fill {run.fill:.1%} with no UNDER_FILLED warning"
    assert not any(w.startswith("OVER_FULL") for w in run.warnings)


@pytest.mark.parametrize("name", list(PARSED))
def test_no_invented_number_and_no_placeholder(name, runs):
    run = runs[name]
    source = " ".join(f"{f.did} {f.result or ''}" for f in FACTS.values())
    numbers = set(re.findall(r"\d[\d,.]*", source))
    for b in bullets(run):
        for n in re.findall(r"\d[\d,.]*", b.text):
            assert n.rstrip(".,") in {x.rstrip(".,") for x in numbers}, (name, b.text)
    assert not re.search(r"\[[^\]]*\]|ADD METRIC|TODO|TBD", pdf_text(run))


# ---- the AI/ML job (the QIMA problem) -----------------------------------------------------


def test_ai_job_selects_the_guardrails_fact_and_two_concept_bullets(runs):
    run = runs["aiml_qima"]
    assert GUARDRAILS_FACT in chosen_facts(run)
    ai_bullets = [b for b in bullets(run) if set(b.fact_ids) & AI_FACTS]
    assert len(ai_bullets) >= 2, [b.text for b in bullets(run)]


def test_ai_job_prefers_guardrails_and_evaluation_over_api_guards_and_dashboard(runs):
    picked = chosen_facts(runs["aiml_qima"])
    assert {"atlas-2", "atlas-3"} <= picked
    atlas_picked = {f for f in picked if f.startswith("atlas-")}
    assert atlas_picked == {"atlas-1", "atlas-2", "atlas-3", "atlas-5"}, atlas_picked
    assert not {"atlas-6", "atlas-7"} & picked  # the API guards and the dashboard stay out


def test_ai_job_python_is_first_in_languages_and_in_the_atlas_tech_line(runs):
    run = runs["aiml_qima"]
    assert languages(run)[0] == "Python"
    atlas = next(e for s in run.content.sections for e in s.entries if e.id == "atlas")
    assert atlas.subtitle.split(",")[0].strip() == "Python", atlas.subtitle


def test_the_ai_checks_can_fail_a_resume_chosen_without_meaning_evidence(tmp_path):
    """Control: the same job with no by-meaning evidence picks the API guards, so
    the assertions above are really telling the two apart (they are not true of any resume)."""
    cfg = CFG.model_copy(
        update={"paths": CFG.paths.model_copy(update={"runs_dir": tmp_path / "runs"})}
    )
    llm = LLMClient(cfg, backend=JobBackend("aiml_qima", blind=True), sleep=lambda s: None)
    text = (JDS / "aiml_qima.txt").read_text("utf-8")
    run = run_pipeline(text, PROFILE, llm, cfg, store=RunStore(cfg.paths.runs_dir))
    picked = chosen_facts(run)
    assert "atlas-6" in picked  # the API guards the word-matching model likes
    assert not {"atlas-2", "atlas-3"} <= picked  # and the guardrails/benchmark pair is lost


# ---- the software engineering job ---------------------------------------------------------


def test_software_job_leads_with_the_entry_that_matches_most_and_names_its_languages(runs):
    run = runs["softwareeng_manulife"]
    picked = chosen_facts(run)
    assert {"proctorlite-1", "proctorlite-5"} <= picked  # React/dashboard and its test suites
    langs = languages(run)
    assert langs.index("Java") < langs.index("Python") or langs[0] in {"Java", "Python"}
    assert set(langs[:2]) == {"Java", "Python"}  # the two languages the JD names lead


def test_software_job_is_not_the_ai_resume(runs):
    assert chosen_facts(runs["softwareeng_manulife"]) != chosen_facts(runs["aiml_qima"])


# ---- the QA / operations job --------------------------------------------------------------


def test_qa_job_picks_testing_and_coordination_facts(runs):
    run = runs["qa_ops_harborline"]
    picked = chosen_facts(run)
    assert {"cloud-user-group-qa-1", "cloud-user-group-qa-3"} <= picked  # runbooks, bug reports
    assert picked & {"devclub-ops-1", "devclub-ops-2"}  # event coordination
    assert languages(run)[0] in {"Python", "JavaScript"}  # a language the JD names leads


def test_the_three_jobs_give_three_different_resumes(runs):
    sets = {n: frozenset(chosen_facts(r)) for n, r in runs.items()}
    assert len(set(sets.values())) == 3, sets
