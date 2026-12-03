import threading

import pytest

from app.config import load_config
from app.pipeline import render as render_mod
from app.pipeline.render import _bullet_html, _dates, render
from tests.sample_resume import make_resume

CFG = load_config()


@pytest.fixture(scope="module")
def result():
    return render(make_resume(), CFG)


def test_renders_exactly_one_us_letter_page(result):
    assert result.pages == 1
    assert result.pdf.startswith(b"%PDF")
    assert b"612" in result.pdf and b"792" in result.pdf  # US Letter in points


def test_overflowing_content_reports_more_pages():
    assert render(make_resume(extra_bullets=80), CFG).pages > 1


def test_date_format():
    assert _dates("2024-06", "2024-08") == "Jun. 2024 - Aug. 2024"
    assert _dates("2022-09", "present") == "Sep. 2022 - Present"
    assert _dates("2021-05", "2025-05") == "May 2021 - May 2025"
    assert _dates(None, None) == ""


def test_the_same_start_and_end_month_shows_one_date():
    assert _dates("2026-10", "2026-10") == "Oct. 2026"
    assert _dates("2026-05", "2026-05") == "May 2026"
    assert _dates("2026-12", "present") == "Dec. 2026 - Present"  # present never collapses
    assert _dates("2025-10", "2026-10") == "Oct. 2025 - Oct. 2026"  # same month, other year
    assert _dates("2026-10", None) == "Oct. 2026"
    assert _dates(None, "2026-10") == "Oct. 2026"


def test_html_structure(result):
    html = result.html
    assert "ALEX" not in html and "Alex Rivera" in html
    for heading in ("EDUCATION", "TECHNICAL SKILLS", "EXPERIENCE", "PROJECTS"):
        assert f"<h2>{heading}</h2>" in html
    assert "Jun. 2024 - Aug. 2024" in html
    assert "Sep. 2022 - Present" in html
    assert '<span class="u">TaskBoard</span> | <a href="https://github.example.com' in html
    assert ">GitHub</a>" in html
    assert 'href="mailto:alex.rivera@example.com"' in html
    assert "<table" not in html and "<img" not in html


def test_links_are_not_colored(result):
    assert "a { color: inherit; text-decoration: underline; }" in result.html


def test_bullets_are_round_with_hanging_indent(result):
    assert "list-style-type: disc" in result.html
    assert f"padding: 0 0 0 {CFG.page.bullet_indent_in}in" in result.html
    assert '<div class="sub">Software Engineering Intern</div>' in result.html
    assert ".sub { font-style: italic; }" in result.html


def test_config_values_come_through(result):
    html = result.html
    assert f"font-size: {CFG.page.body_pt}pt" in html
    assert f"font-size: {CFG.page.name_pt}pt" in html
    assert f"margin: {CFG.page.margin_in}in" in html
    assert CFG.page.font_family in html and CFG.page.font_fallback in html


def test_bold_phrases_limited_to_config_max():
    b = make_resume().sections[2].entries[0].bullets[0]
    assert len(b.bold_phrases) == 3
    html = str(_bullet_html(b, CFG, False))
    assert html.count("<strong>") == CFG.content.max_bold_phrases_per_bullet
    assert "<strong>15 minutes</strong>" in html
    assert "FastAPI</strong>" not in html


def test_missing_bold_phrase_is_ignored_not_invented():
    b = make_resume().sections[3].entries[0].bullets[0]
    html = str(_bullet_html(b, CFG, False))
    assert "not present" not in html
    assert "<strong>25 classmates</strong>" in html


def test_bullet_text_is_escaped():
    from app.models import ResumeBullet

    html = str(_bullet_html(ResumeBullet(text="Used <script>x</script> & more"), CFG, False))
    assert "<script>" not in html and "&amp;" in html


def test_placeholder_highlight_only_in_preview_html():
    plain = render(make_resume(), CFG)
    assert "placeholder" not in plain.html
    assert "[ADD METRIC]" in plain.html
    preview = render(make_resume(), CFG, preview=True)
    assert '<span class="placeholder">[ADD METRIC]</span>' in preview.html
    assert preview.pages == 1


def test_renders_are_serialized(monkeypatch):
    """Never more than one Chromium render at a time, even from several threads."""
    state = {"active": 0, "peak": 0}
    guard = threading.Lock()
    real = render_mod._RENDER_LOCK

    class Spy:
        def __enter__(self):
            real.acquire()
            with guard:
                state["active"] += 1
                state["peak"] = max(state["peak"], state["active"])

        def __exit__(self, *a):
            with guard:
                state["active"] -= 1
            real.release()

    monkeypatch.setattr(render_mod, "_RENDER_LOCK", Spy())
    threads = [threading.Thread(target=render, args=(make_resume(), CFG)) for _ in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert state["peak"] == 1


def test_a_paused_project_never_prints_present_in_the_page():
    from app.models import ResumeEntry

    for end, shown in ((None, "Oct. 2025"), ("2026-01", "Oct. 2025 - Jan. 2026")):
        entry = ResumeEntry(id="p", title="P", start="2025-10", end=end)
        assert "Present" not in _dates(entry.start, entry.end)
        assert _dates(entry.start, entry.end) == shown
