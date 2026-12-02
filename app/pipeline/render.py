"""Stage 5: render a ResumeContent to HTML and a one-page PDF with Playwright.

`fit()` (T04) is still a stub.
"""

from __future__ import annotations

import re
import threading
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup, escape

from app.config import Config
from app.models import FitResult, Rendered, ResumeBullet, ResumeContent

__all__ = ["fit", "render"]

_TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "templates"
_MONTHS = ["Jan.", "Feb.", "Mar.", "Apr.", "May", "Jun.", "Jul.", "Aug.", "Sep.", "Oct.", "Nov.", "Dec."]
_PLACEHOLDER = "[ADD METRIC]"
_RENDER_LOCK = threading.Lock()  # one Chromium render at a time

_env = Environment(
    loader=FileSystemLoader(_TEMPLATE_DIR),
    autoescape=select_autoescape(["html"]),
    trim_blocks=True,
    lstrip_blocks=True,
)


def _month(value: str) -> str:
    year, month = value.split("-")
    return f"{_MONTHS[int(month) - 1]} {year}"


def _dates(start: str | None, end: str | None) -> str:
    if not start and not end:
        return ""
    right = "Present" if end == "present" else (_month(end) if end else "")
    left = _month(start) if start else ""
    return f"{left} - {right}" if left and right else (left or right)


def _bullet_html(bullet: ResumeBullet, cfg: Config, preview: bool) -> Markup:
    """Escape the text, bold up to N listed phrases (first occurrence), mark placeholders."""
    text = str(escape(bullet.text))
    marks: list[tuple[int, int]] = []
    limit = cfg.content.max_bold_phrases_per_bullet
    for phrase in bullet.bold_phrases[:limit]:
        needle = str(escape(phrase))
        idx = text.find(needle) if needle else -1
        if idx >= 0 and not any(a < idx + len(needle) and idx < b for a, b in marks):
            marks.append((idx, idx + len(needle)))
    out, pos = [], 0
    for a, b in sorted(marks):
        out += [text[pos:a], "<strong>", text[a:b], "</strong>"]
        pos = b
    out.append(text[pos:])
    html = "".join(out)
    if preview:
        html = html.replace(_PLACEHOLDER, f'<span class="placeholder">{_PLACEHOLDER}</span>')
    return Markup(html)


def _html(content: ResumeContent, cfg: Config, preview: bool, entry_spacing_pt: float) -> str:
    template = _env.get_template("resume.html")
    return template.render(
        c=content,
        cfg=cfg,
        preview=preview,
        entry_spacing_pt=entry_spacing_pt,
        dates=_dates,
        bullet=lambda b: _bullet_html(b, cfg, preview),
        heading=lambda kind: re.sub(r"_", " ", {"skills": "technical skills", "experience": "relevant experience"}.get(kind, kind)).upper(),
    )


def _pdf(html: str, cfg: Config) -> tuple[bytes, int]:
    from playwright.sync_api import sync_playwright  # imported lazily: heavy

    with _RENDER_LOCK, sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            page = browser.new_page()
            page.set_content(html, wait_until="load")
            data = page.pdf(prefer_css_page_size=True, print_background=False)
        finally:
            browser.close()
    return data, len(re.findall(rb"/Type\s*/Page(?![s\w])", data))


def render(
    content: ResumeContent,
    cfg: Config,
    preview: bool = False,
    entry_spacing_pt: float | None = None,
) -> Rendered:
    """Render to HTML and PDF. The PDF is always the plain version; `preview=True`
    only changes the returned HTML (placeholders highlighted)."""
    spacing = cfg.fit.spacing_default_pt if entry_spacing_pt is None else entry_spacing_pt
    pdf, pages = _pdf(_html(content, cfg, False, spacing), cfg)
    html = _html(content, cfg, True, spacing) if preview else _html(content, cfg, False, spacing)
    return Rendered(html=html, pdf=pdf, pages=pages)


def fit(content: ResumeContent, pool: object, cfg: Config) -> FitResult:
    raise NotImplementedError("T04")
