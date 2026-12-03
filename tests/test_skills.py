"""F4: the Skills section is ordered by relevance to the JD, from profile skills only."""

from pathlib import Path

import pytest

from app.config import load_config
from app.llm import RecordedLLM
from app.models import ParsedJD, SkillGroup
from app.pipeline.parse_jd import parse_jd
from app.pipeline.skills import drop_least_relevant, score_skills, tailor_skills
from app.pipeline.summary import check_summary
from app.profile import load_profile
from tests.jd_sample import parsed_jd
from tests.test_orchestrator import go
from tests.test_summary import page

CFG = load_config()
ROOT = Path(__file__).resolve().parent.parent
PROFILE = load_profile(ROOT / "fixtures" / "profile.sample.json", CFG)
JDS = ROOT / "fixtures" / "jds"


def jd_from_fixture(name: str) -> ParsedJD:
    return parse_jd((JDS / name).read_text("utf-8"), RecordedLLM(CFG.paths.recorded_dir), CFG)


def flat(groups):
    return [(g.category, i) for g in groups for i in g.items]


def jd_with(**fields) -> ParsedJD:
    base = {
        "role": "Engineer",
        "required_skills": [],
        "preferred_skills": [],
        "keywords": [],
        "responsibilities": [],
    }
    return ParsedJD(**{**base, **fields})


SKILLS = [
    SkillGroup(category="Languages", items=["Python", "JavaScript", "SQL"]),
    SkillGroup(category="Frameworks", items=["FastAPI", "React", "Flask"]),
    SkillGroup(category="Tools", items=["Git", "Docker", "PostgreSQL", "Pytest"]),
]


def test_items_and_categories_are_ordered_by_relevance_to_the_jd():
    out = tailor_skills(SKILLS, parsed_jd(), CFG)
    assert [g.items[0] for g in out if g.category == "Languages"] == ["Python"]
    assert out[0].category == "Languages"  # Python is required and a keyword: it scores highest
    tools = next(g for g in out if g.category == "Tools")
    assert tools.items[:2] == ["PostgreSQL", "Docker"]  # required, then preferred
    languages = next(g for g in out if g.category == "Languages")
    assert languages.items == ["Python", "SQL", "JavaScript"]


def test_names_are_never_changed_and_nothing_outside_the_profile_appears():
    out = tailor_skills(SKILLS, parsed_jd(), CFG)
    assert sorted(flat(out)) == sorted(flat(SKILLS))
    jd = jd_with(required_skills=["Kubernetes", "Rust"], keywords=["Terraform"])
    assert sorted(flat(tailor_skills(SKILLS, jd, CFG))) == sorted(flat(SKILLS))


def test_a_jd_that_names_none_of_the_skills_leaves_the_section_as_written():
    assert tailor_skills(SKILLS, jd_with(required_skills=["Kubernetes"]), CFG) == SKILLS


def test_two_different_jds_give_different_skills_orderings():
    backend = jd_from_fixture("backend_samsung.txt")
    fullstack = jd_from_fixture("fullstack_astrokarma.txt")
    a = flat(tailor_skills(PROFILE.skills, backend, CFG))
    b = flat(tailor_skills(PROFILE.skills, fullstack, CFG))
    assert sorted(a) == sorted(b)  # same skills
    assert a != b  # different order


def test_weights_come_from_config():
    jd = jd_with(preferred_skills=["Docker"], keywords=["Git"])
    scores = score_skills(SKILLS, jd, CFG)
    assert scores[("Tools", "Docker")] == CFG.coverage.preferred_weight
    assert scores[("Tools", "Git")] == CFG.skills.keyword_weight
    heavy = CFG.model_copy(update={"skills": CFG.skills.model_copy(update={"keyword_weight": 5.0})})
    out = tailor_skills(SKILLS, jd, heavy)
    assert next(g for g in out if g.category == "Tools").items[:2] == ["Git", "Docker"]


def test_multiword_items_and_plurals_match():
    skills = [SkillGroup(category="Web", items=["REST APIs", "Node.js", "C++", "HTML"])]
    jd = jd_with(required_skills=["Design REST API"], keywords=["Node.js", "c++"])
    out = tailor_skills(skills, jd, CFG)[0].items
    assert out[:3] == ["REST APIs", "Node.js", "C++"] or set(out[:3]) == {
        "REST APIs",
        "Node.js",
        "C++",
    }
    assert out[-1] == "HTML"


def test_drop_least_relevant_takes_the_lowest_score_and_removes_empty_categories():
    jd = jd_with(required_skills=["Python", "Docker"])
    ordered = tailor_skills(SKILLS, jd, CFG)
    dropped = drop_least_relevant(ordered, jd, CFG)
    assert len(flat(dropped)) == len(flat(ordered)) - 1
    gone = set(flat(ordered)) - set(flat(dropped))
    scores = score_skills(ordered, jd, CFG)
    assert scores[gone.pop()] == 0
    small = [SkillGroup(category="A", items=["x"]), SkillGroup(category="B", items=["y"])]
    once = drop_least_relevant(small, jd_with(), CFG)
    assert once == [SkillGroup(category="A", items=["x"])]  # ties drop the last one
    assert drop_least_relevant(once, jd_with(), CFG) is None  # never empties the section


def test_drop_removes_one_copy_when_the_profile_repeats_an_item():
    twice = [SkillGroup(category="A", items=["x", "x"])]
    assert drop_least_relevant(twice, jd_with(), CFG) == [SkillGroup(category="A", items=["x"])]


# ---- in the pipeline ---------------------------------------------------------------


def skills_of(run):
    section = next(s for s in run.content.sections if s.kind == "skills")
    return section.skills


def test_the_page_shows_the_tailored_order_and_drops_nothing_when_there_is_room(tmp_path):
    run, _, _ = go(tmp_path)
    shown = skills_of(run)
    assert sorted(flat(shown)) == sorted(flat(PROFILE.skills))
    assert flat(shown) == flat(tailor_skills(PROFILE.skills, parsed_jd(), CFG))


def test_skills_are_dropped_least_relevant_first_only_when_the_page_overflows(tmp_path):
    many = [SkillGroup(category=f"Area {n}", items=[f"Tool{n}"]) for n in range(60)]
    many.append(SkillGroup(category="Core", items=["Python"]))  # the JD wants Python
    profile = PROFILE.model_copy(update={"skills": many})
    run, _, _ = go(tmp_path, profile=profile)
    kept = flat(skills_of(run))
    assert run.pages == 1
    assert 1 <= len(kept) < len(many)  # something had to go
    assert ("Core", "Python") in kept and kept[0] == ("Core", "Python")  # relevant, and first
    names = [i for _, i in kept if i != "Python"]
    assert names == [f"Tool{n}" for n in range(len(names))]  # zero-score ties drop from the end
    assert not run.warnings or not any(w.startswith("OVER_FULL") for w in run.warnings)


def test_a_dropped_skill_cannot_support_a_summary_claim():
    from app.models import RewriteSummary

    c = page()
    with_sql = check_summary(
        RewriteSummary(
            text="Software Engineering Intern with SQL experience.", fact_ids=["acme-intern-1"]
        ),
        c,
        PROFILE,
        CFG,
    )
    assert not any(r.reason == "not_on_page" for r in with_sql.rejects)
    for section in c.sections:
        if section.kind == "skills":
            section.skills = [SkillGroup(category="Languages", items=["Python"])]
    without = check_summary(
        RewriteSummary(
            text="Software Engineering Intern with SQL experience.", fact_ids=["acme-intern-1"]
        ),
        c,
        PROFILE,
        CFG,
    )
    assert any(r.reason == "not_on_page" for r in without.rejects)


@pytest.mark.parametrize("jd", ["backend_samsung.txt", "aiml_qima.txt"])
def test_real_fixture_jds_only_reorder(jd):
    out = tailor_skills(PROFILE.skills, jd_from_fixture(jd), CFG)
    assert sorted(flat(out)) == sorted(flat(PROFILE.skills))


# ---- F6: the project tech line ------------------------------------------------------


def test_tech_line_is_ordered_by_jd_relevance_and_names_never_change():
    from app.pipeline.skills import order_tech

    items = ["Flask", "SQLite", "Docker", "Python"]
    jd = jd_with(required_skills=["Python"], preferred_skills=["Docker"])
    out = order_tech(items, jd, CFG)
    assert out[:2] == ["Python", "Docker"]  # required first, then preferred
    assert out[2:] == ["Flask", "SQLite"]  # unnamed items keep the profile order
    assert sorted(out) == sorted(items)
    assert order_tech(items, jd_with(), CFG) == items  # a JD naming none leaves it as written


def test_generic_tech_is_left_out_unless_the_jd_names_it():
    from app.pipeline.skills import order_tech

    items = ["HTML", "React", "css"]
    assert order_tech(items, jd_with(), CFG) == ["React"]
    asked = jd_with(required_skills=["HTML5 and CSS"], keywords=["HTML"])
    assert order_tech(items, asked, CFG) == ["css", "HTML", "React"]  # named: kept, first
    assert order_tech(["HTML", "CSS"], jd_with(), CFG) == ["HTML", "CSS"]  # never emptied


def test_the_project_header_uses_the_ordered_tech_line():
    from app.pipeline.orchestrator import _entry_header

    project = PROFILE.projects[0].model_copy(update={"tech": ["HTML", "Flask", "Python"]})
    jd = jd_with(required_skills=["Python"])
    assert _entry_header("projects", project, jd, CFG).subtitle == "Python, Flask"
    assert _entry_header("projects", project).subtitle == "HTML, Flask, Python"  # no JD: as written
