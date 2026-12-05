"""T13: design tokens match specs/DESIGN.md, contrast holds, the UI has no serif, /styleguide renders."""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app

ROOT = Path(__file__).resolve().parent.parent
TOKENS = (ROOT / "app/static/tokens.css").read_text(encoding="utf-8")
APP_CSS = (ROOT / "app/static/app.css").read_text(encoding="utf-8")
DESIGN = (ROOT / "specs/DESIGN.md").read_text(encoding="utf-8")

# CSS variable -> hex written in the DESIGN.md colors table.
EXPECTED = {
    "bg-canvas": "#FFFFFF", "bg-subtle": "#F4F7F5", "border-default": "#D5DED8",
    "border-control": "#7C8C83", "text-default": "#26302B", "text-muted": "#5A6A61",
    "accent": "#4A7560", "accent-hover": "#3F6650", "accent-text": "#3F6650",
    "accent-subtle": "#E3EDE6", "success-fg": "#2F6B47", "success-bg": "#E1EFE5",
    "warning-bg": "#FFF8B8", "warning-tint": "#FFFBD6", "warning-fg": "#6B5300",
    "warning-icon": "#8A7200", "danger-accent": "#D9544D", "danger-fg": "#B03A34",
    "danger-bg": "#FBE4E2", "danger-tint": "#FDEEED", "diff-add-line": "#E4F4E8",
    "diff-add-word": "#BFE3C9", "diff-del-line": "#FBE4E2",
}


def css_vars():
    return dict(re.findall(r"--([a-z0-9-]+):\s*([^;]+);", TOKENS))


def lum(hex_):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hex_[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def ratio(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def test_every_color_token_exists_with_the_exact_hex():
    v = css_vars()
    for name, hex_ in EXPECTED.items():
        assert v[name].upper() == hex_, name
        assert hex_ in DESIGN.upper(), f"{hex_} is not in DESIGN.md"


def test_spacing_radius_and_heights_follow_the_spec():
    v = css_vars()
    for n in (2, 4, 8, 12, 16, 24, 32, 48):
        assert v[f"space-{n}"] == f"{n}px"
    assert v["radius"] == "6px"
    assert (v["btn-h-row"], v["btn-h"], v["btn-h-export"]) == ("28px", "32px", "40px")
    assert v["target-min"] == "24px"
    assert v["topbar-h"] == "48px"
    assert v["column-max"] == "720px"
    assert v["meter-h"] == "8px"


def test_no_serif_in_the_ui():
    font = css_vars()["font-ui"]
    assert "sans-serif" in font
    for text in (TOKENS, APP_CSS):
        for decl in re.findall(r"font(?:-family)?:[^;]+;", text):
            assert not re.search(r"(?<!sans-)\bserif\b|Times|Georgia|Garamond", decl), decl


# (foreground, background) pairs actually used for text in app.css and the templates.
TEXT_PAIRS = [
    ("text-default", "bg-canvas"), ("text-default", "bg-subtle"), ("text-default", "accent-subtle"),
    ("text-default", "warning-tint"), ("text-default", "danger-tint"), ("text-default", "danger-bg"),
    ("text-muted", "bg-canvas"), ("text-muted", "bg-subtle"), ("text-muted", "warning-tint"),
    ("bg-canvas", "accent"), ("bg-canvas", "accent-hover"),
    ("accent-text", "bg-canvas"), ("accent-text", "accent-subtle"), ("accent-text", "bg-subtle"),
    ("success-fg", "success-bg"), ("success-fg", "bg-canvas"),
    ("warning-fg", "warning-bg"), ("danger-fg", "danger-bg"), ("danger-fg", "bg-canvas"),
    ("danger-fg", "danger-tint"),
]
# Controls and graphics need 3:1.
CONTROL_PAIRS = [
    ("border-control", "bg-canvas"), ("danger-accent", "danger-tint"), ("warning-icon", "warning-tint"),
    ("accent", "bg-canvas"), ("text-muted", "border-default"),
]


@pytest.mark.parametrize("fg,bg", TEXT_PAIRS)
def test_text_pairs_meet_aa(fg, bg):
    assert ratio(EXPECTED[fg], EXPECTED[bg]) >= 4.5


@pytest.mark.parametrize("fg,bg", CONTROL_PAIRS)
def test_control_pairs_meet_3_to_1(fg, bg):
    assert ratio(EXPECTED[fg], EXPECTED[bg]) >= 3.0


def test_every_control_has_a_visible_focus_style():
    assert ":focus-visible" in APP_CSS
    assert "outline: var(--focus-ring) solid var(--accent)" in APP_CSS
    assert "outline: none" not in APP_CSS and "outline:none" not in APP_CSS


def test_small_targets_are_at_least_24px():
    assert "min-width: var(--target-min)" in APP_CSS
    assert re.search(r"button\.chip \{[^}]*min-height: var\(--target-min\)", APP_CSS)


@pytest.fixture(scope="module")
def client():
    return TestClient(create_app(check_profile=False))


def test_static_files_are_served(client):
    for name in ("tokens.css", "app.css", "app.js"):
        r = client.get(f"/static/{name}")
        assert r.status_code == 200 and r.text.strip()


def test_styleguide_shows_every_component_and_state(client):
    r = client.get("/styleguide")
    assert r.status_code == 200
    html = r.text
    for needle in (
        'class="btn primary', "btn danger-ghost", "btn icon", "is-hover", "is-active", "is-focus", " disabled",
        "field-control", "field-error", "helper", "aria-invalid", 'class="bullet', "bullet warn", "bullet danger",
        "chip warning", "chip danger", "chip success", "chip neutral", "<ins>", "<del>",
        'role="meter"', "Room for more", "Fits on one page", "Overflows", "Why this section order?",
        "banner", "toast", 'role="separator"', "<kbd>",
    ):
        assert needle in html, needle
    assert "<meter" not in html
    assert "ADD METRIC" not in html


def test_every_icon_button_has_an_accessible_label(client):
    html = client.get("/styleguide").text
    for tag in re.findall(r"<button[^>]*class=\"btn[^\"]* icon[^\"]*\"[^>]*>", html):
        assert "aria-label=" in tag, tag


def test_every_chip_pairs_an_icon_with_text(client):
    html = client.get("/styleguide").text
    for kind, inner in re.findall(r'class="chip (warning|danger|success)">(.*?)</', html):
        assert 'aria-hidden="true"' in inner, kind


def test_the_ui_pages_load_no_external_assets(client):
    html = client.get("/styleguide").text
    assert not re.search(r'(?:src|href)="https?://', html)
