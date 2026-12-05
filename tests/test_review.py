"""ReviewSession tests: a real pipeline run with scripted model replies, then user actions."""

import pytest

from app.models import RunResult
from app.review import ReviewSession
from app.review.session import ReviewError
from tests.test_orchestrator import CFG, PROFILE, cfg_in, go


@pytest.fixture(scope="module")
def run(tmp_path_factory) -> RunResult:
    cfg = cfg_in(tmp_path_factory.mktemp("runs"))
    return go(None, cfg=cfg)[0]


@pytest.fixture
def session(run) -> ReviewSession:
    return ReviewSession.from_run(run, PROFILE, CFG)


def bullets(s: ReviewSession):
    return [b for sec in s.state().sections for e in sec.entries for b in e.bullets]


def texts(s: ReviewSession) -> dict[str, str]:
    return {b.id: b.text for b in bullets(s)}


def page_signature(s: ReviewSession):
    st = s.state()
    return (
        [
            (e.id, [(b.id, b.text, b.status) for b in e.bullets])
            for x in st.sections
            for e in x.entries
        ],
        st.fill,
        st.pages,
        st.summary.text,
    )


def swappable(s: ReviewSession, source=None):
    for b in bullets(s):
        for a in s.alternatives(b.id):
            if source is None or a.source == source:
                return b, a
    pytest.skip("no alternative available in this fixture")


# ---- state ----------------------------------------------------------------------------


def test_state_shows_provenance_diff_text_counts_and_reasons(session, run):
    st = session.state()
    b = bullets(session)[0]
    facts = {
        f.id: f
        for g in (PROFILE.education, PROFILE.experience, PROFILE.projects)
        for e in g
        for f in e.facts
    }
    assert b.source_facts
    for sf in b.source_facts:
        assert facts[sf.id].did in sf.text
    assert b.rewrite_text == b.text
    assert st.counts.bullets == len(bullets(session))
    assert st.counts.accepted == 0 and st.counts.unreviewed == st.counts.bullets
    assert all(sec.reason for sec in st.sections)
    assert st.pages == 1 and not st.overflows and not st.can_undo
    assert [w for w in st.warnings if w.startswith("WEAK_COVERAGE")] == [
        w for w in run.warnings if w.startswith("WEAK_COVERAGE")
    ]


def test_state_carries_the_runs_flags_per_bullet(session, run):
    by_id = {}
    for f in run.rewrite.report.flags:
        if f.bullet_id:
            by_id.setdefault(f.bullet_id, set()).add(f.code)
    for b in bullets(session):
        assert by_id.get(b.id, set()) <= {f.code for f in b.flags} | {"DUPLICATE_VERB"}


# ---- accept ---------------------------------------------------------------------------


def test_accept_marks_the_bullet_and_counts_it(session):
    b = bullets(session)[0]
    session.accept(b.id)
    st = session.state()
    assert st.counts.accepted == 1
    assert next(x for x in bullets(session) if x.id == b.id).status == "accepted"
    assert session.decisions[-1].action == "accept"


# ---- edit -----------------------------------------------------------------------------


def test_edit_changes_the_text_and_keeps_the_original_for_the_diff(session):
    b = bullets(session)[0]
    new = b.text.rstrip(".") + " for the team."
    session.edit(b.id, new)
    now = next(x for x in bullets(session) if x.id == b.id)
    assert now.text == new and now.rewrite_text == b.text and now.status == "edited"
    assert session.decisions[-1].before == b.text and session.decisions[-1].after == new


def test_a_number_added_by_hand_is_flagged_not_in_source(session):
    b = bullets(session)[0]
    session.edit(b.id, "Served 9876 customers every single day.")
    now = next(x for x in bullets(session) if x.id == b.id)
    flag = next(f for f in now.flags if f.code == "NOT_IN_SOURCE")
    assert flag.severity == "danger" and "9876" in " ".join(flag.items)


def test_a_tool_added_by_hand_is_flagged(session):
    b = bullets(session)[0]
    session.edit(b.id, "Built services using Kubernetes.")
    now = next(x for x in bullets(session) if x.id == b.id)
    assert any(f.code == "NOT_IN_SOURCE" for f in now.flags)


def test_an_empty_edit_is_refused_and_changes_nothing(session):
    before = page_signature(session)
    b = bullets(session)[0]
    with pytest.raises(ReviewError):
        session.edit(b.id, "   ")
    assert page_signature(session) == before and not session.decisions


def test_unknown_bullet_is_refused(session):
    for call in (session.accept, session.remove):
        with pytest.raises(ReviewError):
            call("nope")
    with pytest.raises(ReviewError):
        session.edit("nope", "x")


# ---- remove and the fit loop ----------------------------------------------------------


def test_remove_takes_the_bullet_off_and_the_page_stays_one_page(session):
    b = bullets(session)[-1]
    result = session.remove(b.id)
    st = session.state()
    assert st.pages == 1 and not st.overflows
    assert b.id not in texts(session)
    assert b.id not in {c.id for c in result.fit_changes if c.action == "added"}
    assert session.decisions[-1].action == "remove"


def test_the_result_names_what_fit_changed(session):
    b = bullets(session)[-1]
    result = session.remove(b.id)
    assert len(result.messages) >= len(result.fit_changes)
    for c, m in zip(result.fit_changes, result.messages, strict=False):
        assert ("Dropped" if c.action == "dropped" else "Added") in m


def test_a_long_edit_that_overflows_reports_what_was_dropped(session):
    b = bullets(session)[0]
    long = ((b.text.rstrip(".") + ", ") * 40).rstrip(", ") + "."
    result = session.edit(b.id, long)
    st = session.state()
    assert st.pages == 1 and not st.overflows
    assert any(c.action == "dropped" for c in result.fit_changes)
    assert any(m.startswith("Dropped") for m in result.messages)


# ---- swap -----------------------------------------------------------------------------


def test_alternatives_come_only_from_the_profile(session):
    facts = {
        f.id: f
        for g in (PROFILE.education, PROFILE.experience, PROFILE.projects)
        for e in g
        for f in e.facts
    }
    seen = 0
    for b in bullets(session):
        for a in session.alternatives(b.id):
            seen += 1
            assert a.entry_id == b.entry_id
            assert a.fact_ids and all(f in facts for f in a.fact_ids)
            if a.source == "profile":
                f = facts[a.fact_ids[0]]
                assert f.did.rstrip(".") in a.text
            assert a.id not in texts(session)
    assert seen


def test_swap_replaces_the_bullet_and_marks_the_new_one(session):
    old, alt = swappable(session)
    session.swap(old.id, alt.id)
    now = {b.id: b for b in bullets(session)}
    assert alt.id in now and now[alt.id].status == "swapped" and now[alt.id].text == alt.text
    assert old.id not in now
    assert session.state().pages == 1
    d = session.decisions[-1]
    assert d.action == "swap" and d.alternative_id == alt.id and d.after == alt.text


def test_swap_to_a_raw_fact_is_validated_and_keeps_its_fact_id(session):
    old, alt = swappable(session, "profile")
    session.swap(old.id, alt.id)
    new = next(b for b in bullets(session) if b.id == alt.id)
    assert new.source_facts[0].id == alt.fact_ids[0]
    assert new.rewrite_text == alt.text


def test_swap_with_an_alternative_that_was_not_offered_is_refused(session):
    b = bullets(session)[0]
    with pytest.raises(ReviewError):
        session.swap(b.id, "made-up-bullet")
    other = next(x for x in bullets(session) if x.entry_id != b.entry_id)
    with pytest.raises(ReviewError):
        session.swap(b.id, other.id)


# ---- undo -----------------------------------------------------------------------------


def test_undo_restores_the_state_before_the_action_including_fit_changes(session):
    start = page_signature(session)
    b = bullets(session)[0]
    session.edit(b.id, (b.text.rstrip(".") + " ") * 5)
    assert page_signature(session) != start
    session.undo()
    assert page_signature(session) == start
    assert not session.state().can_undo


def test_repeated_undo_walks_back_to_the_initial_state(session):
    start = page_signature(session)
    bs = bullets(session)
    session.accept(bs[0].id)
    session.edit(bs[1].id, bs[1].text.rstrip(".") + " daily.")
    session.remove(bs[-1].id)
    for _ in range(3):
        assert session.undo() is not None
    assert page_signature(session) == start
    assert session.undo() is None


def test_decisions_are_appended_in_order_and_undo_is_logged(session):
    bs = bullets(session)
    session.accept(bs[0].id)
    session.remove(bs[1].id)
    session.undo()
    acts = [(d.n, d.action) for d in session.decisions]
    assert acts == [(1, "accept"), (2, "remove"), (3, "undo")]
    assert session.decisions[-1].undone == 2


def test_undo_after_undo_undoes_the_earlier_action(session):
    start = page_signature(session)
    bs = bullets(session)
    session.accept(bs[0].id)
    session.accept(bs[1].id)
    session.undo()
    session.undo()
    assert page_signature(session) == start
    assert [d.undone for d in session.decisions[2:]] == [2, 1]


# ---- summary and preview --------------------------------------------------------------


def test_a_summary_that_the_page_no_longer_supports_is_dropped(run):
    from app.models import ResumeSection

    first = next(e for s in run.content.sections for e in s.entries if e.bullets)
    content = run.content.model_copy(
        update={
            "sections": [
                ResumeSection(kind="summary", text="Experienced with Kubernetes and Rust."),
                *run.content.sections,
            ]
        }
    )
    s = ReviewSession.from_run(run.model_copy(update={"content": content}), PROFILE, CFG)
    result = s.accept(first.bullets[0].id)
    assert result.summary_dropped
    assert s.state().summary.text is None
    assert any("summary" in m.lower() for m in result.messages)
    s.undo()
    assert s.state().summary.text == "Experienced with Kubernetes and Rust."


def test_preview_renders_the_current_page_and_follows_actions(session):
    first = session.preview()
    assert first.pages == 1 and first.pdf
    b = bullets(session)[0]
    session.edit(b.id, "Wrote a brand new line about the work.")
    assert "brand new line" in session.preview().html
    session.undo()
    assert "brand new line" not in session.preview().html


# ---- placeholders, number formats, flags that must stay -------------------------------


@pytest.mark.parametrize("text", ["Built [ADD METRIC] pipeline.", "Built a pipeline [add metric]."])
def test_placeholder_text_is_refused_in_an_edit(session, text):
    before = page_signature(session)
    with pytest.raises(ReviewError):
        session.edit(bullets(session)[0].id, text)
    assert page_signature(session) == before and not session.decisions


@pytest.mark.parametrize(
    "number", ["1,000", "10k", "ten", "40%", "forty percent", "2019", "millions of users"]
)
def test_numbers_typed_by_hand_are_flagged(session, number):
    b = bullets(session)[0]
    session.edit(b.id, f"Served {number} every day.")
    now = next(x for x in bullets(session) if x.id == b.id)
    assert any(f.code == "NOT_IN_SOURCE" and f.severity == "danger" for f in now.flags)


def test_a_bracketed_number_typed_by_hand_is_unconfirmed(session):
    b = bullets(session)[0]
    session.edit(b.id, "Served [15] customers every day.")
    now = next(x for x in bullets(session) if x.id == b.id)
    assert any(f.code == "UNCONFIRMED_NUMBER" for f in now.flags)


def test_accepting_a_flagged_bullet_keeps_its_flags(session):
    b = bullets(session)[0]
    session.edit(b.id, "Served 9876 customers every day.")
    session.accept(b.id)
    now = next(x for x in bullets(session) if x.id == b.id)
    assert now.status == "accepted" and any(f.code == "NOT_IN_SOURCE" for f in now.flags)


def _with_summary(run, text, fact_ids):
    from app.models import ResumeSection, RewriteSummary

    content = run.content.model_copy(
        update={"sections": [ResumeSection(kind="summary", text=text), *run.content.sections]}
    )
    rewrite = run.rewrite.rewrite.model_copy(
        update={"summary": RewriteSummary(text=text, fact_ids=fact_ids)}
    )
    return run.model_copy(
        update={"content": content, "rewrite": run.rewrite.model_copy(update={"rewrite": rewrite})}
    )


def test_a_supported_summary_survives_an_action(run):
    first = next(e for s in run.content.sections for e in s.entries if e.bullets)
    text = f"Experience at {first.title}."
    s = ReviewSession.from_run(
        _with_summary(run, text, first.bullets[0].fact_ids[:1]), PROFILE, CFG
    )
    other = next(b for b in bullets(s) if b.entry_id != first.id)
    result = s.accept(other.id)
    assert not result.summary_dropped and s.state().summary.text == text


def test_removing_the_bullet_a_summary_cites_drops_the_summary(run):
    first = next(e for s in run.content.sections for e in s.entries if e.bullets)
    text = f"Experience at {first.title}."
    s = ReviewSession.from_run(
        _with_summary(run, text, first.bullets[0].fact_ids[:1]), PROFILE, CFG
    )
    for b in list(first.bullets):
        s.remove(b.id)
    assert s.state().summary.text is None


def test_a_summary_with_no_fact_ids_is_dropped(run):
    first = next(e for s in run.content.sections for e in s.entries if e.bullets)
    s = ReviewSession.from_run(
        _with_summary(run, f"Experience at {first.title}.", []), PROFILE, CFG
    )
    assert s.accept(bullets(s)[0].id).summary_dropped
