"""G5: a programming language the JD names goes first in the Languages line and in each
project's tech line; several named languages follow the JD's own order; only profile items."""

from pathlib import Path

from app.config import load_config
from app.models import ParsedJD
from app.pipeline.skills import language_position, order_tech, tailor_skills
from app.profile import load_profile

CFG = load_config()
PROFILE = load_profile(Path(__file__).resolve().parent.parent / "fixtures" / "profile.ai.json", CFG)
ATLAS = next(p for p in PROFILE.projects if p.id == "atlas")
PROCTOR = next(p for p in PROFILE.projects if p.id == "proctorlite")


def jd_with(required=(), preferred=(), keywords=(), requirements=()) -> ParsedJD:
    return ParsedJD.model_validate(
        {
            "role": "Intern",
            "required_skills": list(required),
            "preferred_skills": list(preferred),
            "keywords": list(keywords),
            "responsibilities": [],
            "requirements": [
                {"text": t, "kind": "required", "category": "x", "weight": 2} for t in requirements
            ],
        }
    )


def languages_line(jd: ParsedJD) -> list[str]:
    groups = tailor_skills(PROFILE.skills, jd, CFG)
    return next(g.items for g in groups if g.category == "Languages")


def test_the_profile_lists_java_first_so_the_test_proves_a_reorder():
    assert PROFILE.skills[0].items[0] == "Java"
    assert ATLAS.tech[0] == "HTML" and ATLAS.tech.index("Python") > 0


def test_python_named_by_the_jd_leads_the_languages_line():
    jd = jd_with(required=["Solid programming skills (Python preferred)"])
    line = languages_line(jd)
    assert line[0] == "Python"
    assert set(line) == {"Java", "SQL", "JavaScript", "TypeScript", "Python", "C"}  # nothing added


def test_python_leads_even_when_a_framework_scores_higher():
    jd = jd_with(
        required=["Spring Boot", "Spring Boot experience"],
        preferred=["Python"],
        keywords=["Spring Boot"],
    )
    line = languages_line(jd)
    assert line[0] == "Python"


def test_python_leads_each_project_tech_line_where_the_project_uses_it():
    jd = jd_with(requirements=["Programming skills (Python preferred)", "RAG"])
    atlas = order_tech(ATLAS.tech, jd, CFG)
    assert atlas[0] == "Python"
    assert set(atlas) <= set(ATLAS.tech)
    proctor = order_tech(PROCTOR.tech, jd, CFG)
    assert "Python" not in proctor  # a project that does not use it never gets it
    assert set(proctor) <= set(PROCTOR.tech)


def test_several_named_languages_follow_the_jds_own_order():
    jd = jd_with(requirements=["TypeScript for the dashboard", "Python for the services"])
    assert languages_line(jd)[:2] == ["TypeScript", "Python"]
    jd = jd_with(requirements=["Python for the services", "TypeScript for the dashboard"])
    assert languages_line(jd)[:2] == ["Python", "TypeScript"]
    assert order_tech(PROCTOR.tech + ["Python"], jd, CFG)[:2] == ["Python", "TypeScript"]


def test_languages_the_jd_does_not_name_keep_the_profile_order_after_the_named_ones():
    jd = jd_with(required=["Python"])
    assert languages_line(jd) == ["Python", "Java", "SQL", "JavaScript", "TypeScript", "C"]


def test_a_jd_that_names_no_language_leaves_the_languages_line_as_written():
    jd = jd_with(required=["Strong communication"])
    assert languages_line(jd) == PROFILE.skills[0].items


def test_language_position_is_none_for_a_framework_and_for_an_unnamed_language():
    jd = jd_with(required=["Python and FastAPI"])
    assert language_position("Python", jd, CFG) == 0
    assert language_position("FastAPI", jd, CFG) is None  # not a language
    assert language_position("Java", jd, CFG) is None  # a language, but the JD does not name it


def test_c_and_c_plus_plus_are_not_confused():
    jd = jd_with(required=["C++ experience"])
    assert language_position("C", jd, CFG) is None


# ---- audit follow-up ------------------------------------------------------------------


def test_ordinary_words_are_not_read_as_a_language():
    for phrase in ("go to market strategy", "Go-getter attitude", "R&D experience",
                   "C-level stakeholders", "swift delivery of results", "Rust-proof process"):
        jd = jd_with(required=[phrase], requirements=[phrase])
        for lang in ("Go", "R", "C", "Swift", "Rust"):
            assert language_position(lang, jd, CFG) is None, (phrase, lang)


def test_an_ambiguous_language_is_still_found_by_its_exact_name_in_a_skill_list():
    assert language_position("Go", jd_with(required=["Go and Python"]), CFG) == 0
    assert language_position("C", jd_with(required=["C or C++"]), CFG) == 0
    assert language_position("R", jd_with(keywords=["R", "statistics"]), CFG) == 0


def test_java_is_not_javascript_and_case_does_not_matter_for_ordinary_names():
    jd = jd_with(required=["JavaScript"])
    assert language_position("Java", jd, CFG) is None
    assert language_position("JavaScript", jd, CFG) == 0
    assert language_position("Python", jd_with(keywords=["python"]), CFG) == 0


def test_a_language_the_profile_lacks_adds_nothing():
    jd = jd_with(required=["Rust and Go and Kotlin"])
    assert languages_line(jd) == PROFILE.skills[0].items  # none of them is in the profile
    assert order_tech(PROCTOR.tech, jd, CFG) == PROCTOR.tech


def test_dropping_a_skill_for_room_ignores_language_priority():
    from app.pipeline.skills import drop_least_relevant

    jd = jd_with(required=["Python"])
    smaller = drop_least_relevant(tailor_skills(PROFILE.skills, jd, CFG), jd, CFG)
    items = [i for g in smaller for i in g.items]
    assert "Python" in items  # the named language is the last to go
    assert len(items) == sum(len(g.items) for g in PROFILE.skills) - 1


def test_capitalised_ordinary_phrases_are_not_a_language_either():
    for phrase in ("Go to market strategy", "Go beyond expectations", "Swift delivery",
                   "C level stakeholders", "Vitamin C", "Rust belt economics"):
        jd = jd_with(required=[phrase], requirements=[phrase], keywords=[phrase])
        for lang in ("Go", "Swift", "C", "R", "Rust"):
            assert language_position(lang, jd, CFG) is None, (phrase, lang)


def test_an_ambiguous_name_counts_when_it_stands_alone_in_a_list_or_after_in_with_using():
    assert language_position("Go", jd_with(required=["Bash, Go"]), CFG) == 0
    assert language_position("Go", jd_with(requirements=["Experience in Go"]), CFG) == 0
    assert language_position("Rust", jd_with(requirements=["Using Rust."]), CFG) == 0
    assert language_position("C", jd_with(required=["C/C++"]), CFG) == 0
