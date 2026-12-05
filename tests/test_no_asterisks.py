"""G1: bold is real bold. Asterisks never reach the resume text or the PDF."""

import pytest

from app.config import load_config
from app.models import ResumeBullet
from app.pipeline.render import _bullet_html, render
from tests.sample_resume import make_resume
from tests.test_rewrite import B1, bullet, reply, run

fitz = pytest.importorskip("fitz", reason="PyMuPDF not installed")

CFG = load_config()


def _pdf_text(pdf: bytes) -> str:
    doc = fitz.open(stream=pdf, filetype="pdf")
    return "".join(page.get_text() for page in doc)


def test_rewrite_turns_starred_text_into_a_plain_bullet_with_a_bold_phrase():
    starred = B1.replace("15 minutes", "**15 minutes**", 1)
    assert starred != B1
    result, _ = run(reply([bullet("acme-intern", ["acme-intern-1"], starred)]))
    first = result.rewrite.bullets[0]
    assert "*" not in first.text
    assert first.text == B1
    assert first.bold_phrases == ["15 minutes"]
    assert "NOT_IN_SOURCE" not in [f.code for f in result.report.flags]  # same numbers as before


def test_rewrite_prompt_example_has_no_asterisks():
    _, backend = run(reply())
    assert "*" not in backend.prompts[0].split("JOB:")[0]


def test_rewrite_drops_stray_asterisks_in_bold_phrases_too():
    result, _ = run(reply([bullet("acme-intern", ["acme-intern-1"], B1, ["**15 minutes**"])]))
    assert result.rewrite.bullets[0].bold_phrases == ["15 minutes"]


def test_renderer_bolds_starred_text_and_prints_no_asterisks():
    html = str(
        _bullet_html(
            ResumeBullet(text="Hit **100+ users** and **5 teams**.", bold_phrases=[]), CFG, False
        )
    )
    assert "*" not in html
    assert "<strong>100+ users</strong>" in html


def test_pdf_text_has_no_asterisk_even_when_a_bullet_carries_markdown():
    content = make_resume()
    bullets = content.sections[2].entries[0].bullets  # a bullet list on the page
    bullets[0] = bullets[0].model_copy(update={"text": "Served **100+ students** daily."})
    pdf = render(content, CFG).pdf
    text = _pdf_text(pdf)
    assert "*" not in text
    assert "100+ students" in text


def test_pdf_text_of_the_normal_sample_has_no_asterisk():
    assert "*" not in _pdf_text(render(make_resume(), CFG).pdf)


# ---- audit follow-up: the validator reads text the way it prints ----------------------


def test_validator_reads_a_number_split_by_asterisks_as_printed():
    from app.models import Bullet, Rewrite
    from app.pipeline.validate import validate
    from tests.test_rewrite import PROFILE

    split = Bullet(
        id="acme-intern-b1",
        entry_id="acme-intern",
        fact_ids=["acme-intern-1"],
        text="Built REST endpoints that served **9**9 users.",
        bold_phrases=[],
    )
    report = validate(Rewrite(bullets=[split]), PROFILE, CFG)
    flags = [f for f in report.flags if f.code == "NOT_IN_SOURCE"]
    assert flags and any("99" in f.message for f in flags)


def test_a_starred_number_not_in_the_facts_is_flagged_after_cleaning():
    starred = B1.replace("15 minutes", "**77 minutes**", 1)
    result, _ = run(reply([bullet("acme-intern", ["acme-intern-1"], starred)]))
    assert "*" not in result.rewrite.bullets[0].text
    assert "NOT_IN_SOURCE" in [f.code for f in result.report.flags]


def test_a_bullet_that_is_only_asterisks_does_not_crash():
    result, _ = run(
        reply([bullet("acme-intern", ["acme-intern-1"], "****")]),
        reply([bullet("acme-intern", ["acme-intern-1"], "****")]),
    )
    assert all("*" not in b.text for b in result.rewrite.bullets)
