import pytest

from app.config import load_config
from app.pipeline.render import render
from tests.sample_resume import make_resume

fitz = pytest.importorskip("fitz", reason="PyMuPDF not installed")

CFG = load_config()


@pytest.fixture(scope="module")
def result():
    return render(make_resume(), CFG)


def _spans(pdf):
    doc = fitz.open(stream=pdf, filetype="pdf")
    spans = []
    for block in doc[0].get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            for sp in line["spans"]:
                if sp["text"].strip():
                    spans.append(sp)
    return doc, spans


def test_pdf_text_extractable_in_reading_order(result):
    doc, _ = _spans(result.pdf)
    text = doc[0].get_text()
    order = ["Alex Rivera", "EDUCATION", "TECHNICAL SKILLS", "RELEVANT EXPERIENCE", "PROJECTS"]
    positions = [text.index(t) for t in order]
    assert positions == sorted(positions)
    assert "alex.rivera@example.com" in text


def test_pdf_fonts_and_sizes_match_config(result):
    _, spans = _spans(result.pdf)
    sizes = {round(s["size"], 1) for s in spans}
    assert sizes <= {CFG.page.name_pt, CFG.page.body_pt}
    assert CFG.page.name_pt in sizes
    for s in spans:
        assert any(k in s["font"] for k in ("Times", "Liberation")), s["font"]


def test_pdf_name_bold_dates_bold_and_right_aligned(result):
    _, spans = _spans(result.pdf)
    name = next(s for s in spans if s["text"].strip() == "Alex Rivera")
    assert "Bold" in name["font"] or name["flags"] & 16
    date = next(s for s in spans if "Jun. 2024" in s["text"])
    assert date["flags"] & 16 or "Bold" in date["font"]
    right_edge = CFG.page.width_in * 72 - CFG.page.margin_in * 72
    assert abs(date["bbox"][2] - right_edge) < 3


def test_pdf_has_no_images_or_color(result):
    doc, spans = _spans(result.pdf)
    assert not doc[0].get_images()
    assert all(s["color"] == 0 for s in spans)
    assert "ADD METRIC" in doc[0].get_text()


def test_pdf_role_and_stack_lines_are_italic(result):
    _, spans = _spans(result.pdf)
    for text in ("Software Engineering Intern", "React, Flask, SQLite"):
        sp = next(s for s in spans if text in s["text"])
        assert sp["flags"] & 2 or "Italic" in sp["font"], sp


def test_pdf_bullets_are_filled_round_with_hanging_indent(result):
    doc, spans = _spans(result.pdf)
    left = CFG.page.margin_in * 72
    body = next(s for s in spans if s["text"].startswith("Raised test coverage"))
    dots = [
        d
        for d in doc[0].get_drawings()
        if d["fill"] is not None
        and d["items"]
        and all(item[0] == "c" for item in d["items"])  # curves only: a round dot
        and abs(d["rect"].width - d["rect"].height) < 0.5
        and d["rect"].width < 6
        and d["rect"].y0 < body["bbox"][3]
        and d["rect"].y1 > body["bbox"][1]
    ]
    assert dots, "no filled round bullet drawn beside the bullet text"
    dot = dots[0]["rect"]
    assert dot.x0 >= left  # inside the margins
    assert dot.x1 < body["bbox"][0]  # hanging: text starts after the dot
    assert abs(body["bbox"][0] - (left + CFG.page.bullet_indent_in * 72)) < 1.5
