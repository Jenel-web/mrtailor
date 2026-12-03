import pytest

from app.config import load_config
from app.pipeline.render import fit, render
from tests.sample_pool import content_from_pool, make_pool
from tests.sample_resume import make_resume

CFG = load_config()
POOL = make_pool()
SMALL = {"edu": 0, "acme": 4, "helpdesk": 2, "taskboard": 3, "datawatch": 2}  # about 82%
FULL = {  # every entry at the per-entry maximum: about 109%, two pages
    "edu": 0,
    "acme": 4,
    "helpdesk": 4,
    "taskboard": 4,
    "datawatch": 4,
    "quizbot": 3,
}
IN_RANGE = {"edu": 0, "acme": 4, "helpdesk": 4, "taskboard": 4, "datawatch": 4}  # 94% at 4pt


def _ids(content):
    return {b.id for s in content.sections for e in s.entries for b in e.bullets}


def _entry_ids(content):
    return {e.id for s in content.sections for e in s.entries}


def test_render_reports_fill_between_0_and_1():
    r = render(make_resume(), CFG)
    assert 0.2 < r.fill < 0.95


def test_adding_a_bullet_raises_fill_and_removing_lowers_it():
    base = render(make_resume(extra_bullets=2), CFG).fill
    more = render(make_resume(extra_bullets=3), CFG).fill
    fewer = render(make_resume(extra_bullets=1), CFG).fill
    assert fewer < base < more


def test_fill_matches_the_real_pdf_layout():
    """DOM-measured fill agrees with where the text actually ends in the PDF."""
    fitz = pytest.importorskip("fitz")
    r = render(make_resume(extra_bullets=6), CFG)
    doc = fitz.open(stream=r.pdf, filetype="pdf")
    bottom = max(
        sp["bbox"][3]
        for b in doc[0].get_text("dict")["blocks"]
        for ln in b.get("lines", [])
        for sp in ln["spans"]
    )
    usable = (CFG.page.height_in - 2 * CFG.page.margin_in) * 72
    measured_pt = bottom - CFG.page.margin_in * 72
    assert abs(measured_pt / usable - r.fill) < 0.03


def test_underfilled_content_grows_into_target_range():
    start = content_from_pool(POOL, SMALL)
    assert render(start, CFG).fill < CFG.fit.fill_min
    res = fit(start, POOL, CFG)
    assert CFG.fit.fill_min <= res.rendered.fill <= CFG.fit.fill_max
    assert res.rendered.pages == 1
    assert 0 < res.iterations <= CFG.fit.max_iterations
    assert not res.warnings
    assert all(c.action == "added" for c in res.changes)
    assert len(_ids(res.content)) > len(_ids(start))


def test_overfull_content_shrinks_into_target_range():
    start = content_from_pool(POOL, FULL)
    assert render(start, CFG).pages > 1
    res = fit(start, POOL, CFG)
    assert CFG.fit.fill_min <= res.rendered.fill <= CFG.fit.fill_max
    assert res.rendered.pages == 1
    assert res.iterations <= CFG.fit.max_iterations
    assert any(c.action == "dropped" for c in res.changes)


def test_removal_drops_lowest_ranked_bullet_first():
    start = content_from_pool(POOL, FULL)
    res = fit(start, POOL, CFG)
    first = next(c for c in res.changes if c.kind == "bullet")
    scores = {pb.bullet.id: pb.score for pe in POOL.entries for pb in pe.bullets}
    assert scores[first.id] == min(scores[i] for i in _ids(start))


def test_already_in_range_changes_nothing():
    roomy = CFG.model_copy(
        update={"fit": CFG.fit.model_copy(update={"spacing_default_pt": CFG.fit.spacing_max_pt})}
    )
    start = content_from_pool(POOL, IN_RANGE)
    assert roomy.fit.fill_min <= render(start, roomy).fill <= roomy.fit.fill_max
    res = fit(start, POOL, roomy)
    assert res.iterations == 0 and res.changes == [] and not res.warnings
    assert _ids(res.content) == _ids(start)


def test_spacing_stays_in_configured_range_and_layout_values_unchanged():
    res = fit(content_from_pool(POOL, FULL), POOL, CFG)
    assert CFG.fit.spacing_min_pt <= res.spacing_pt <= CFG.fit.spacing_max_pt
    html = res.rendered.html
    assert f"font-size: {CFG.page.body_pt}pt" in html
    assert f"font-size: {CFG.page.name_pt}pt" in html
    assert f"margin: {CFG.page.margin_in}in" in html


def test_only_whole_pool_bullets_appear_text_untouched():
    res = fit(content_from_pool(POOL, SMALL), POOL, CFG)
    pool_bullets = {pb.bullet.id: pb.bullet for pe in POOL.entries for pb in pe.bullets}
    for s in res.content.sections:
        for e in s.entries:
            for b in e.bullets:
                assert b == pool_bullets[b.id]


def test_education_is_never_dropped_and_entry_minimum_respected():
    res = fit(content_from_pool(POOL, FULL), POOL, CFG)
    assert "edu" in _entry_ids(res.content)
    for s in res.content.sections:
        if s.kind in ("experience", "projects"):
            for e in s.entries:
                assert len(e.bullets) >= CFG.content.bullets_per_entry_min


def test_iteration_cap_is_respected_with_warning():
    capped = CFG.model_copy(update={"fit": CFG.fit.model_copy(update={"max_iterations": 1})})
    res = fit(content_from_pool(POOL, {"edu": 0, "acme": 2}), POOL, capped)
    assert res.iterations <= 1
    assert res.warnings and res.warnings[0].startswith("UNDER_FILLED")
    assert res.rendered.fill <= capped.fit.fill_max


def test_tiny_pool_returns_best_below_100_with_warning():
    tiny = make_pool(many=False)
    tiny = tiny.model_copy(update={"entries": [tiny.entries[0], tiny.entries[1]]})
    res = fit(content_from_pool(tiny, {"edu": 0, "acme": 2}), tiny, CFG)
    assert res.rendered.fill < CFG.fit.fill_min
    assert res.warnings[0].startswith("UNDER_FILLED")
    assert res.rendered.pages == 1
    assert res.spacing_pt == CFG.fit.spacing_max_pt  # used all the spacing it was allowed


def test_content_not_in_pool_is_rejected():
    bad = content_from_pool(POOL, SMALL)
    entry = next(s for s in bad.sections if s.kind == "experience").entries[0]
    entry.bullets[0] = entry.bullets[0].model_copy(update={"id": "ghost"})
    with pytest.raises(ValueError, match="ghost"):
        fit(bad, POOL, CFG)


def test_placeholders_fact_ids_and_bold_phrases_survive_fit():
    from app.models import ResumeBullet

    special = ResumeBullet(
        id="acme-b1",
        text="Fixed export bugs, with [ADD METRIC] fewer tickets and 12 reviews.",
        bold_phrases=["12 reviews"],
        fact_ids=["acme-1", "acme-2"],
    )
    pool = make_pool()
    acme = next(pe for pe in pool.entries if pe.entry.id == "acme")
    acme.bullets[0] = acme.bullets[0].model_copy(update={"bullet": special, "score": 0.99})
    res = fit(content_from_pool(pool, SMALL), pool, CFG)
    got = next(
        b for s in res.content.sections for e in s.entries for b in e.bullets if b.id == "acme-b1"
    )
    assert got == special
    assert "[ADD METRIC]" in res.rendered.html


def test_edited_bullet_in_content_is_rejected_not_silently_reverted():
    bad = content_from_pool(POOL, SMALL)
    entry = next(s for s in bad.sections if s.kind == "experience").entries[0]
    entry.bullets[0] = entry.bullets[0].model_copy(update={"text": "User edited this."})
    with pytest.raises(ValueError, match="differs from the fit pool"):
        fit(bad, POOL, CFG)
