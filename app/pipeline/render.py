"""Stage 5: render a ResumeContent to HTML and a one-page PDF with Playwright,
measure how full the page is, and fit content to the page."""

from __future__ import annotations

import re
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup, escape

from app.config import Config
from app.models import (
    FitChange,
    FitPool,
    FitResult,
    PoolEntry,
    Rendered,
    ResumeBullet,
    ResumeContent,
    ResumeEntry,
    ResumeSection,
    plain_text,
)

__all__ = ["fit", "render", "summary_lines"]

_TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "templates"
_MONTHS = [
    "Jan.",
    "Feb.",
    "Mar.",
    "Apr.",
    "May",
    "Jun.",
    "Jul.",
    "Aug.",
    "Sep.",
    "Oct.",
    "Nov.",
    "Dec.",
]
_RENDER_LOCK = threading.Lock()  # one Chromium render at a time
_CSS_PX_PER_IN = 96  # CSS definition: 1in = 96px
_FIT_KINDS = ("education", "experience", "projects")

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
    if left and left == right:
        return left  # the same month: one date, never "Oct. 2026 - Oct. 2026"
    return f"{left} - {right}" if left and right else (left or right)


# An unconfirmed number copied from a profile fact, like [15] or [30%]; highlighted in the preview.
_BRACKET_NUMBER = re.compile(r"\[[^\[\]]*\d[^\[\]]*\]")


def _bullet_html(bullet: ResumeBullet, cfg: Config, preview: bool) -> Markup:
    """Escape the text, bold up to N listed phrases (first occurrence), mark placeholders."""
    # Never print markdown asterisks: **x** in the text means "bold x".
    starred = [m.strip() for m in re.findall(r"\*\*(.+?)\*\*", bullet.text)]
    text = str(escape(plain_text(bullet.text)))
    marks: list[tuple[int, int]] = []
    limit = cfg.content.max_bold_phrases_per_bullet
    for phrase in [*bullet.bold_phrases, *starred][:limit]:
        needle = str(escape(phrase.replace("**", "")))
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
        ph = cfg.content.placeholder
        html = html.replace(ph, f'<span class="placeholder">{ph}</span>')
        html = _BRACKET_NUMBER.sub(lambda m: f'<span class="placeholder">{m.group(0)}</span>', html)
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
        heading=lambda kind: re.sub(
            r"_",
            " ",
            {"skills": "technical skills"}.get(kind, kind),
        ).upper(),
    )


@contextmanager
def _chromium() -> Iterator:
    """One headless Chromium, held under the render lock for the whole `with` block."""
    from playwright.sync_api import sync_playwright  # imported lazily: heavy

    with _RENDER_LOCK, sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            yield browser
        finally:
            browser.close()


def _usable_in(cfg: Config) -> tuple[float, float]:
    return (
        cfg.page.width_in - 2 * cfg.page.margin_in,
        cfg.page.height_in - 2 * cfg.page.margin_in,
    )


def _load(browser, html: str, cfg: Config):
    """Open the HTML laid out exactly like the printed page (print media, usable width)."""
    width, height = _usable_in(cfg)
    page = browser.new_page(
        viewport={"width": round(width * _CSS_PX_PER_IN), "height": round(height * _CSS_PX_PER_IN)}
    )
    page.emulate_media(media="print")
    page.set_content(html, wait_until="load")
    return page


def _fill(page, cfg: Config) -> float:
    """Content height divided by usable page height (1.0 = exactly full)."""
    height_px = page.evaluate("document.body.getBoundingClientRect().height")
    return height_px / (_usable_in(cfg)[1] * _CSS_PX_PER_IN)


def _print(page) -> tuple[bytes, int]:
    data = page.pdf(prefer_css_page_size=True, print_background=False)
    return data, len(re.findall(rb"/Type\s*/Page(?![s\w])", data))


def _render_in(browser, content: ResumeContent, cfg: Config, preview: bool, spacing: float):
    plain = _html(content, cfg, False, spacing)
    page = _load(browser, plain, cfg)
    try:
        fill = _fill(page, cfg)
        pdf, pages = _print(page)
    finally:
        page.close()
    html = _html(content, cfg, True, spacing) if preview else plain
    return Rendered(html=html, pdf=pdf, pages=pages, fill=fill)


def render(
    content: ResumeContent,
    cfg: Config,
    preview: bool = False,
    entry_spacing_pt: float | None = None,
) -> Rendered:
    """Render to HTML and PDF and measure fill from the same Chromium page. The PDF is
    always the plain version; `preview=True` only changes the returned HTML."""
    spacing = cfg.fit.spacing_default_pt if entry_spacing_pt is None else entry_spacing_pt
    with _chromium() as browser:
        return _render_in(browser, content, cfg, preview, spacing)


def summary_lines(text: str, basics, cfg: Config) -> int:
    """How many lines `text` takes as the resume summary, measured in the same layout as the PDF."""
    content = ResumeContent(basics=basics, sections=[ResumeSection(kind="summary", text=text)])
    line_px = cfg.page.body_pt * cfg.page.line_height * _CSS_PX_PER_IN / 72
    with _chromium() as browser:
        page = _load(browser, _html(content, cfg, False, cfg.fit.spacing_default_pt), cfg)
        try:
            height = page.evaluate(
                "document.querySelector('.summary').getBoundingClientRect().height"
            )
        finally:
            page.close()
    return max(1, round(height / line_px))


# ---------------------------------------------------------------- fit loop

# state: tuple of (entry_id, tuple(bullet ids)) for every included pool entry, in pool order
_State = tuple[tuple[str, tuple[str, ...]], ...]


def _initial_state(content: ResumeContent, pool: FitPool) -> _State:
    by_id = {pe.entry.id: pe for pe in pool.entries}
    included: dict[str, list[str]] = {}
    for section in content.sections:
        if section.kind not in _FIT_KINDS:
            continue
        for entry in section.entries:
            pe = by_id.get(entry.id)
            if not entry.id or pe is None or pe.section != section.kind:
                raise ValueError(f"entry '{entry.id}' ({entry.title}) is not in the fit pool")
            if entry.model_copy(update={"bullets": []}) != pe.entry.model_copy(
                update={"bullets": []}
            ):
                raise ValueError(
                    f"entry '{entry.id}' differs from the fit pool; put edits in the pool"
                )
            known = {pb.bullet.id: pb.bullet for pb in pe.bullets}
            for b in entry.bullets:
                if not b.id or b.id not in known:
                    raise ValueError(
                        f"bullet '{b.id}' of entry '{entry.id}' is not in the fit pool"
                    )
                if b != known[b.id]:
                    raise ValueError(
                        f"bullet '{b.id}' differs from the fit pool; put edits in the pool"
                    )
            included[entry.id] = [b.id for b in entry.bullets]
    return tuple(
        (
            pe.entry.id,
            tuple(pb.bullet.id for pb in pe.bullets if pb.bullet.id in included[pe.entry.id]),
        )
        for pe in pool.entries
        if pe.entry.id in included
    )


def _build(content: ResumeContent, pool: FitPool, state: _State) -> ResumeContent:
    """Content for a state. Only whole pool bullets and entries appear; no text is changed."""
    by_id = {pe.entry.id: pe for pe in pool.entries}
    per_kind: dict[str, list[ResumeEntry]] = {k: [] for k in _FIT_KINDS}
    for entry_id, bullet_ids in state:
        pe = by_id[entry_id]
        chosen = [pb.bullet for pb in pe.bullets if pb.bullet.id in bullet_ids]
        per_kind[pe.section].append(pe.entry.model_copy(update={"bullets": chosen}))
    sections: list[ResumeSection] = []
    seen: set[str] = set()
    for section in content.sections:
        if section.kind in _FIT_KINDS:
            seen.add(section.kind)
            if per_kind[section.kind]:  # never print a heading with nothing under it
                sections.append(section.model_copy(update={"entries": per_kind[section.kind]}))
        else:
            sections.append(section)
    for kind in _FIT_KINDS:
        if kind not in seen and per_kind[kind]:
            sections.append(ResumeSection(kind=kind, entries=per_kind[kind]))
    return content.model_copy(update={"sections": sections})


def _scores(pool: FitPool) -> tuple[dict[str, PoolEntry], dict[str, float]]:
    return (
        {pe.entry.id: pe for pe in pool.entries},
        {pb.bullet.id: pb.score for pe in pool.entries for pb in pe.bullets},
    )


def _protected(state: _State, pool: FitPool, cfg: Config) -> set[str]:
    """Entries that must stay: per required section, the best `selection.min_entries` of them
    (education entries are always protected)."""
    entries, _ = _scores(pool)
    keep: set[str] = set()
    for kind, need in cfg.selection.min_entries.items():
        ranked = sorted(
            (e for e, _ in state if entries[e].section == kind),
            key=lambda e: -entries[e].score,  # stable: ties keep pool order
        )
        keep.update(ranked if kind == "education" else ranked[:need])
    return keep


def _remove_step(state: _State, pool: FitPool, cfg: Config):
    """Drop the lowest-ranked bullet, Projects first. A protected (required) entry never drops
    and never goes below the minimum bullets; any other entry that falls below the minimum is
    dropped whole. Returns None when nothing may be removed (the caller then warns)."""
    entries, bscore = _scores(pool)
    floor = cfg.content.bullets_per_entry_min
    keep = _protected(state, pool, cfg)
    cands = []
    for i, (e, bs) in enumerate(state):
        kind = entries[e].section
        if e in keep and kind != "education" and len(bs) <= floor:
            continue
        for b in bs:
            cands.append((0 if kind == "projects" else 1, bscore[b], -i, e, b))
    if not cands:
        return None
    _, _, _, entry_id, bullet_id = min(cands)
    changes = [FitChange(action="dropped", kind="bullet", id=bullet_id, entry_id=entry_id)]
    new = [(e, tuple(b for b in bs if b != bullet_id) if e == entry_id else bs) for e, bs in state]
    left = next(len(bs) for e, bs in new if e == entry_id)
    if left < floor and entry_id not in keep:
        changes.append(FitChange(action="dropped", kind="entry", id=entry_id, entry_id=entry_id))
        new = [(e, bs) for e, bs in new if e != entry_id]
    return tuple(new), changes


def _add_bullet_step(state: _State, pool: FitPool, cfg: Config):
    entries, _ = _scores(pool)
    best = None
    for idx, (entry_id, bullet_ids) in enumerate(state):
        if len(bullet_ids) >= cfg.content.bullets_per_entry_max:
            continue
        for pb in entries[entry_id].bullets:
            if pb.bullet.id not in bullet_ids and (best is None or pb.score > best[0]):
                best = (pb.score, idx, entry_id, pb.bullet.id)
    if best is None:
        return None
    _, idx, entry_id, bullet_id = best
    order = [pb.bullet.id for pb in entries[entry_id].bullets]
    merged = tuple(sorted((*state[idx][1], bullet_id), key=order.index))
    new = tuple((e, merged if e == entry_id else bs) for e, bs in state)
    return new, [FitChange(action="added", kind="bullet", id=bullet_id, entry_id=entry_id)]


def _add_entry_step(state: _State, pool: FitPool, cfg: Config):
    present = {e for e, _ in state}
    unused = [pe for pe in pool.entries if pe.entry.id not in present]
    if not unused:
        return None
    pe = max(unused, key=lambda x: x.score)
    top = sorted(pe.bullets, key=lambda pb: -pb.score)[: cfg.content.bullets_per_entry_min]
    keep = {pb.bullet.id for pb in top}
    ids = tuple(pb.bullet.id for pb in pe.bullets if pb.bullet.id in keep)
    order = {x.entry.id: i for i, x in enumerate(pool.entries)}
    new = tuple(sorted((*state, (pe.entry.id, ids)), key=lambda t: order[t[0]]))
    changes = [FitChange(action="added", kind="entry", id=pe.entry.id, entry_id=pe.entry.id)]
    changes += [FitChange(action="added", kind="bullet", id=b, entry_id=pe.entry.id) for b in ids]
    return new, changes


def _candidates(state: _State, spacing: float, fill: float, pool: FitPool, cfg: Config):
    """Possible next moves, best first, as (state, changes, spacing). Lazy: later moves
    are only computed if earlier ones were already tried."""
    if fill > cfg.fit.fill_max:
        if spacing > cfg.fit.spacing_min_pt:
            yield state, [], cfg.fit.spacing_min_pt
        step = _remove_step(state, pool, cfg)
        if step:
            yield step[0], step[1], spacing
        return
    step = _add_bullet_step(state, pool, cfg)
    if step:
        yield step[0], step[1], spacing
    if spacing < cfg.fit.spacing_max_pt:  # cheap fine-tune before a whole new entry
        yield state, [], cfg.fit.spacing_max_pt
    step = _add_entry_step(state, pool, cfg)
    if step:
        yield step[0], step[1], spacing


def fit(content: ResumeContent, pool: FitPool, cfg: Config) -> FitResult:
    """Add or remove whole pool bullets and entries, and nudge entry spacing within the
    configured range, until the page is between fill_min and fill_max. Fonts, margins and
    text never change. Stops after fit.max_iterations changes and returns the best result
    at or below fill_max, with a warning if it is outside the target range."""
    state = _initial_state(content, pool)
    spacing = cfg.fit.spacing_default_pt
    lo, hi = cfg.fit.fill_min, cfg.fit.fill_max
    log: list[tuple[_State, float, float, tuple[FitChange, ...], int]] = []
    seen: set[tuple[_State, float]] = set()
    changes: tuple[FitChange, ...] = ()
    iterations = 0

    with _chromium() as browser:

        def measure(st: _State, sp: float) -> float:
            page = _load(browser, _html(_build(content, pool, st), cfg, False, sp), cfg)
            try:
                return _fill(page, cfg)
            finally:
                page.close()

        fill = measure(state, spacing)
        seen.add((state, spacing))
        log.append((state, spacing, fill, changes, iterations))
        while not lo <= fill <= hi and iterations < cfg.fit.max_iterations:
            chosen = next(
                (
                    c
                    for c in _candidates(state, spacing, fill, pool, cfg)
                    if (c[0], c[2]) not in seen
                ),
                None,
            )
            if chosen is None:
                break
            state, new_changes, spacing = chosen
            changes = changes + tuple(new_changes)
            iterations += 1
            seen.add((state, spacing))
            fill = measure(state, spacing)
            log.append((state, spacing, fill, changes, iterations))

        fitting = [r for r in log if r[2] <= hi]
        best = max(fitting, key=lambda r: r[2]) if fitting else min(log, key=lambda r: r[2])
        b_state, b_spacing, b_fill, b_changes, _ = best
        final = _build(content, pool, b_state)
        rendered = _render_in(browser, final, cfg, False, b_spacing)

    warnings: list[str] = []
    capped = " (iteration cap reached)" if iterations >= cfg.fit.max_iterations else ""
    if b_fill > hi:
        warnings.append(
            f"OVER_FULL: could not get below {hi:.0%} (best {b_fill:.1%}); "
            f"{rendered.pages} pages{capped}"
        )
    elif b_fill < lo:
        warnings.append(f"UNDER_FILLED: could not reach {lo:.0%} (best {b_fill:.1%}){capped}")
    return FitResult(
        content=final,
        rendered=rendered,
        spacing_pt=b_spacing,
        iterations=iterations,
        changes=list(b_changes),
        warnings=warnings,
    )
