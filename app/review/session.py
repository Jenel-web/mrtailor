"""Review session: the working resume for one run, the user's actions on it, and undo.

`accept`, `edit`, `swap` and `remove` each change the session, mark the bullet's review status
and re-run `fit()`, so the page stays one page. Edits go into the fit pool as well as the page
(`fit()` refuses a page that differs from its pool). Every action is validated again: a number
or tool added by hand is flagged. Swap alternatives come only from the profile: rewritten
bullets of the same entry that are not on the page, and the entry's unused facts as plain fact
text. Nothing here calls a model. `undo()` restores the whole state before the last action,
including whatever `fit()` added or dropped. Every action is appended to `decisions`; export
and writing `decisions.json` belong to T11.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from app.config import Config, load_config
from app.models import (
    ActionResult,
    Alternative,
    Bullet,
    Decision,
    ExportCheck,
    ExportResult,
    FitChange,
    FitPool,
    Flag,
    PoolBullet,
    PoolEntry,
    Profile,
    Rendered,
    ResumeBullet,
    ResumeContent,
    ResumeEntry,
    ReviewBullet,
    ReviewCounts,
    ReviewEntry,
    ReviewSection,
    ReviewState,
    ReviewStatus,
    ReviewSummary,
    Rewrite,
    RewriteSummary,
    RunResult,
    SourceFact,
)
from app.pipeline.coverage import build_report, fact_covers
from app.pipeline.render import fit, render, summary_lines
from app.pipeline.summary import check_summary
from app.pipeline.validate import check_verbs, validate
from app.profile import load_profile
from app.review.export import export_file_name, export_items

__all__ = ["ReviewError", "ReviewSession"]

_FIT_WARNINGS = ("UNDER_FILLED", "OVER_FULL")
_SECTIONS = ("education", "experience", "projects")


class ReviewError(ValueError):
    """An action that cannot be applied (unknown bullet, empty text, alternative not offered)."""


@dataclass(frozen=True)
class _Snap:
    """Everything an action can change. Never mutated in place, so undo can restore it."""

    pool: FitPool
    content: ResumeContent
    spacing_pt: float
    fill: float | None
    pages: int
    fit_warnings: tuple[str, ...]
    statuses: dict[str, ReviewStatus]
    summary_flags: tuple[Flag, ...]
    last: ActionResult | None


def _fact_text(fact: Any) -> str:
    return f"{fact.did} {fact.result}".strip()


def _sentence(text: str) -> str:
    text = text.strip()
    return text if not text or text[-1] in ".!?" else text + "."


def _raw_text(fact: Any) -> str:
    """A fact as a bullet, in its own words: did, then result."""
    return " ".join(p for p in (_sentence(fact.did), _sentence(fact.result)) if p)


class ReviewSession:
    def __init__(self, run: RunResult, profile: Profile, cfg: Config):
        self._run = run
        self._profile = profile
        self._cfg = cfg
        self._entries = {
            e.id: (kind, e)
            for kind, group in zip(
                _SECTIONS, (profile.education, profile.experience, profile.projects), strict=True
            )
            for e in group
        }
        self._origin = {b.id: b.text for b in run.rewrite.rewrite.bullets}
        self._fact_score = {f.id: f.score for f in run.ranking.facts}
        self._base_warnings = [
            w for w in run.warnings if not w.startswith((*_FIT_WARNINGS, "UNCOVERED"))
        ]
        self._decisions: list[Decision] = []
        self._history: list[_Snap] = []
        self._preview: Rendered | None = None
        summary_flags = tuple(f for f in run.rewrite.report.flags if f.bullet_id == "summary")
        self._snap = _Snap(
            pool=run.pool,
            content=run.content,
            spacing_pt=run.spacing_pt,
            fill=run.fill,
            pages=run.pages,
            fit_warnings=tuple(w for w in run.warnings if w.startswith(_FIT_WARNINGS)),
            statuses={},
            summary_flags=summary_flags,
            last=None,
        )

    @classmethod
    def from_run(
        cls, run: RunResult, profile: Profile | None = None, cfg: Config | None = None
    ) -> ReviewSession:
        """Start reviewing a run. Without `profile` and `cfg`, load them as the app does."""
        cfg = cfg or load_config()
        profile = profile or load_profile(cfg.paths.profile, cfg)
        return cls(run, profile, cfg)

    # ---- reading ---------------------------------------------------------------------

    @property
    def decisions(self) -> list[Decision]:
        return list(self._decisions)

    @property
    def overflows(self) -> bool:
        s = self._snap
        return s.pages > 1 or (s.fill is not None and s.fill > self._cfg.fit.fill_max)

    def _page_bullets(self) -> dict[str, tuple[str, ResumeBullet]]:
        return {
            b.id: (e.id, b)
            for s in self._snap.content.sections
            for e in s.entries
            for b in e.bullets
        }

    def _pool_flags(self, pool: FitPool, content: ResumeContent) -> list[Flag]:
        """Validator flags for every pool bullet, plus the page-level verb check."""
        bullets = [
            Bullet(
                id=pb.bullet.id,
                entry_id=pe.entry.id,
                fact_ids=pb.bullet.fact_ids,
                text=pb.bullet.text,
                bold_phrases=pb.bullet.bold_phrases,
            )
            for pe in pool.entries
            for pb in pe.bullets
        ]
        flags = validate(Rewrite(bullets=bullets), self._profile, self._cfg).flags
        page = [(b.id, b.text) for s in content.sections for e in s.entries for b in e.bullets]
        have = {(f.bullet_id, f.code) for f in flags}
        return [
            *flags,
            *(f for f in check_verbs(page, self._cfg) if (f.bullet_id, f.code) not in have),
        ]

    def _facts(self, entry_id: str, fact_ids: list[str]) -> list[SourceFact]:
        facts = {f.id: f for f in self._entries[entry_id][1].facts}
        return [SourceFact(id=i, text=_fact_text(facts[i])) for i in fact_ids if i in facts]

    def _warnings(self) -> list[str]:
        s = self._snap
        out = [*self._base_warnings, *s.fit_warnings]
        report = build_report(
            self._run.ranking.coverage,
            fact_covers(self._profile, self._run.ranking.coverage, self._cfg),
            [
                (b.id, b.fact_ids)
                for sec in s.content.sections
                if sec.kind in ("experience", "projects")
                for e in sec.entries
                for b in e.bullets
            ],
        )
        if report.uncovered:
            out.append(
                "UNCOVERED: no bullet on this page covers " + ", ".join(report.uncovered) + "."
            )
        return out

    def state(self) -> ReviewState:
        snap = self._snap
        flags = self._pool_flags(snap.pool, snap.content)
        reasons = {p.section: p.reason for p in self._run.ranking.section_order}
        sections: list[ReviewSection] = []
        for sec in snap.content.sections:
            if sec.kind not in _SECTIONS or not sec.entries:
                continue
            entries = []
            for e in sec.entries:
                bullets = [
                    ReviewBullet(
                        id=b.id,
                        entry_id=e.id,
                        text=b.text,
                        rewrite_text=self._origin.get(b.id, b.text),
                        source_facts=self._facts(e.id, b.fact_ids),
                        status=snap.statuses.get(b.id, "unreviewed"),
                        flags=[f for f in flags if f.bullet_id == b.id],
                    )
                    for b in e.bullets
                ]
                entries.append(ReviewEntry(id=e.id, title=e.title, bullets=bullets))
            sections.append(
                ReviewSection(kind=sec.kind, reason=reasons.get(sec.kind, ""), entries=entries)
            )
        every = [b for s in sections for e in s.entries for b in e.bullets]
        accepted = sum(b.status != "unreviewed" for b in every)
        summary = next((s.text for s in snap.content.sections if s.kind == "summary"), None)
        return ReviewState(
            sections=sections,
            counts=ReviewCounts(
                bullets=len(every),
                flagged=sum(bool(b.flags) for b in every),
                accepted=accepted,
                unreviewed=len(every) - accepted,
            ),
            summary=ReviewSummary(
                text=summary,
                reason=self._run.ranking.summary_reason,
                flags=list(snap.summary_flags) if summary else [],
            ),
            suggestions=list(self._run.rewrite.rewrite.suggestions),
            warnings=self._warnings(),
            fill=snap.fill,
            pages=snap.pages,
            overflows=self.overflows,
            can_undo=bool(self._history),
            last_action=snap.last,
        )

    def preview(self) -> Rendered:
        """The current page rendered for the preview pane (highlights unconfirmed numbers)."""
        if self._preview is None:
            snap = self._snap
            self._preview = render(
                snap.content, self._cfg, preview=True, entry_spacing_pt=snap.spacing_pt
            )
        return self._preview

    # ---- alternatives ----------------------------------------------------------------

    def alternatives(self, bullet_id: str) -> list[Alternative]:
        """What `bullet_id` can be swapped for: bullets of the same entry that are in the pool but
        not on the page (already rewritten and validated), then the entry's facts that no pool
        bullet cites, as plain fact text. Never anything outside the profile."""
        on_page = self._page_bullets()
        if bullet_id not in on_page:
            raise ReviewError(f"Bullet '{bullet_id}' is not on the page.")
        entry_id = on_page[bullet_id][0]
        pool_entry = next((pe for pe in self._snap.pool.entries if pe.entry.id == entry_id), None)
        found: list[Alternative] = []
        cited: set[str] = set()
        candidates: list[tuple[str, list[str], str, str]] = []
        for pe in self._snap.pool.entries:
            for pb in pe.bullets:
                cited.update(pb.bullet.fact_ids)
        if pool_entry is not None:
            for pb in pool_entry.bullets:
                if pb.bullet.id not in on_page:
                    b = pb.bullet
                    candidates.append((b.id, b.fact_ids, b.text, "rewrite"))
        for fact in self._entries[entry_id][1].facts:
            if (
                fact.id not in cited
                and self._cfg.content.placeholder.lower() not in _raw_text(fact).lower()
            ):
                candidates.append((f"{fact.id}-raw", [fact.id], _raw_text(fact), "profile"))
        if not candidates:
            return found
        report = validate(
            Rewrite(
                bullets=[
                    Bullet(id=i, entry_id=entry_id, fact_ids=f, text=t) for i, f, t, _ in candidates
                ]
            ),
            self._profile,
            self._cfg,
        )
        for i, f, t, source in candidates:
            found.append(
                Alternative(
                    id=i,
                    entry_id=entry_id,
                    fact_ids=f,
                    text=t,
                    source=source,
                    flags=[x for x in report.flags if x.bullet_id == i],
                )
            )
        return found

    # ---- actions ---------------------------------------------------------------------

    def accept(self, bullet_id: str) -> ActionResult:
        entry_id, bullet = self._locate(bullet_id)
        return self._act("accept", bullet_id, entry_id, bullet.text, bullet.text, "accepted")

    def edit(self, bullet_id: str, text: str) -> ActionResult:
        entry_id, bullet = self._locate(bullet_id)
        text = " ".join(text.split())
        if not text:
            raise ReviewError("A bullet cannot be empty. Use remove to take it off the page.")
        placeholder = self._cfg.content.placeholder
        if placeholder.lower() in text.lower():
            raise ReviewError(
                f"Placeholder text ('{placeholder}') cannot go on the resume. "
                "Write the bullet without a metric clause."
            )
        new = bullet.model_copy(
            update={"text": text, "bold_phrases": [p for p in bullet.bold_phrases if p in text]}
        )
        return self._act(
            "edit",
            bullet_id,
            entry_id,
            bullet.text,
            text,
            "edited",
            pool=lambda bullets: [new if b.id == bullet_id else b for b in bullets],
            page=lambda bullets: [new if b.id == bullet_id else b for b in bullets],
        )

    def swap(self, bullet_id: str, alternative_id: str) -> ActionResult:
        entry_id, bullet = self._locate(bullet_id)
        alt = next((a for a in self.alternatives(bullet_id) if a.id == alternative_id), None)
        if alt is None:
            raise ReviewError(
                f"'{alternative_id}' is not an alternative for '{bullet_id}'; "
                "call alternatives() for the list."
            )
        new = ResumeBullet(id=alt.id, text=alt.text, fact_ids=alt.fact_ids)
        known = {pb.bullet.id: pb.bullet for pe in self._snap.pool.entries for pb in pe.bullets}
        if alt.id in known:
            new = known[alt.id]
        else:
            self._origin[alt.id] = alt.text

        def in_place(bullets: list[ResumeBullet]) -> list[ResumeBullet]:
            out = []
            for b in bullets:
                if b.id == alt.id:
                    continue
                out.append(new if b.id == bullet_id else b)
            return out

        score = self._swap_score(alt, bullet_id)
        return self._act(
            "swap",
            bullet_id,
            entry_id,
            bullet.text,
            alt.text,
            "swapped",
            pool=in_place,
            page=in_place,
            new_pool_bullet=(new, score),
            alternative_id=alt.id,
            status_for=alt.id,
        )

    def remove(self, bullet_id: str) -> ActionResult:
        entry_id, bullet = self._locate(bullet_id)
        return self._act(
            "remove",
            bullet_id,
            entry_id,
            bullet.text,
            None,
            None,
            pool=lambda bullets: [b for b in bullets if b.id != bullet_id],
            page=lambda bullets: [b for b in bullets if b.id != bullet_id],
        )

    def undo(self) -> ActionResult | None:
        """Reverse the last action, with the fit changes it caused. None when nothing is left."""
        if not self._history:
            return None
        last = next(
            d for d in reversed(self._decisions) if d.action != "undo" and not self._undone(d)
        )
        self._snap = self._history.pop()
        self._preview = None
        result = ActionResult(action="undo", bullet_id=last.bullet_id)
        self._log(
            Decision(
                n=0,
                at="",
                action="undo",
                bullet_id=last.bullet_id,
                entry_id=last.entry_id,
                undone=last.n,
            )
        )
        self._snap = _replace_last(self._snap, result)
        return result

    # ---- export ----------------------------------------------------------------------

    def export_check(self) -> ExportCheck:
        """What the user must confirm before export, and what the file would be called."""
        items, draft = export_items(self.state(), self._cfg)
        return ExportCheck(
            items=items,
            draft=draft,
            overflows=self.overflows,
            needs_confirmation=bool(items),
            file_name=export_file_name(self._profile.basics.name, draft, self._cfg),
        )

    def export(self, confirm: bool = False) -> ExportResult:
        """Write the PDF and `decisions.json`. Refused while the page overflows (even with
        `confirm`); with danger flags, an unconfirmed number or a placeholder left it only goes
        ahead when `confirm` is True. Nothing is written otherwise."""
        check = self.export_check()
        if check.overflows:
            return ExportResult(
                status="refused",
                check=check,
                message="The page is over one page, so it cannot be exported. Remove a bullet first.",
            )
        if check.needs_confirmation and not confirm:
            return ExportResult(
                status="needs_confirmation",
                check=check,
                message="Some bullets are flagged. Confirm to export anyway.",
            )
        snap = self._snap
        rendered = render(snap.content, self._cfg, preview=False, entry_spacing_pt=snap.spacing_pt)
        if rendered.pages > 1:
            return ExportResult(
                status="refused",
                check=check.model_copy(update={"overflows": True}),
                message="The final render is over one page, so it cannot be exported.",
            )
        out_dir = self._cfg.paths.exports_dir / self._run.run_id
        out_dir.mkdir(parents=True, exist_ok=True)
        pdf_path = out_dir / check.file_name
        pdf_path.write_bytes(rendered.pdf)
        decisions_path = Path(self._run.run_dir) / "decisions.json"
        decisions_path.parent.mkdir(parents=True, exist_ok=True)
        decisions_path.write_text(
            json.dumps(
                {
                    "run_id": self._run.run_id,
                    "decisions": [d.model_dump() for d in self._decisions],
                    "export": {
                        "file_name": check.file_name,
                        "path": str(pdf_path),
                        "confirmed": confirm,
                        "draft": check.draft,
                        "confirmed_items": [i.model_dump() for i in check.items],
                        "exported_at": datetime.now().isoformat(timespec="seconds"),
                    },
                },
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        return ExportResult(
            status="exported",
            check=check,
            file_name=check.file_name,
            path=str(pdf_path),
            decisions_path=str(decisions_path),
            message=f"Exported {check.file_name}.",
        )

    # ---- internals -------------------------------------------------------------------

    def _undone(self, decision: Decision) -> bool:
        return any(d.undone == decision.n for d in self._decisions)

    def _locate(self, bullet_id: str) -> tuple[str, ResumeBullet]:
        found = self._page_bullets().get(bullet_id)
        if found is None:
            raise ReviewError(f"Bullet '{bullet_id}' is not on the page.")
        return found

    def _swap_score(self, alt: Alternative, old_id: str) -> float:
        for pe in self._snap.pool.entries:
            for pb in pe.bullets:
                if pb.bullet.id == alt.id:
                    return pb.score
                if pb.bullet.id == old_id:
                    old = pb.score
        scores = [self._fact_score[f] for f in alt.fact_ids if f in self._fact_score]
        return max(scores) if scores else old

    def _log(self, decision: Decision) -> Decision:
        decision = decision.model_copy(
            update={
                "n": len(self._decisions) + 1,
                "at": datetime.now().isoformat(timespec="seconds"),
            }
        )
        self._decisions.append(decision)
        return decision

    def _act(
        self,
        action: str,
        bullet_id: str,
        entry_id: str,
        before: str,
        after: str | None,
        status: ReviewStatus | None,
        pool: Any = None,
        page: Any = None,
        new_pool_bullet: tuple[ResumeBullet, float] | None = None,
        alternative_id: str | None = None,
        status_for: str | None = None,
    ) -> ActionResult:
        old = self._snap
        new_pool, new_content = old.pool, old.content
        if pool is not None:
            new_pool = _map_pool(old.pool, entry_id, pool, new_pool_bullet)
            new_content = _map_content(old.content, entry_id, page)
        fitted = fit(new_content, new_pool, self._cfg)
        content, spacing, fill, pages = (
            fitted.content,
            fitted.spacing_pt,
            fitted.rendered.fill,
            fitted.rendered.pages,
        )
        fit_warnings = tuple(fitted.warnings)
        messages = self._describe(fitted.changes, new_pool)

        summary_dropped = False
        summary_flags = old.summary_flags
        summary = next((s for s in content.sections if s.kind == "summary" and s.text), None)
        if summary is not None:
            rs = self._run.rewrite.rewrite.summary
            if rs is None:
                rs = RewriteSummary(text=summary.text, fact_ids=[])
            current = RewriteSummary(text=summary.text, fact_ids=rs.fact_ids)

            def measure(text: str) -> int:
                return summary_lines(text, self._profile.basics, self._cfg)

            checked = check_summary(current, content, self._profile, self._cfg, measure)
            if checked.rejects:
                summary_dropped = True
                summary_flags = ()
                messages.append(
                    "The summary no longer matches the page and was removed: "
                    + "; ".join(r.message for r in checked.rejects)
                )
                content = ResumeContent(
                    basics=content.basics,
                    sections=[s for s in content.sections if s.kind != "summary"],
                )
                fitted = fit(content, new_pool, self._cfg)
                content, spacing, fill, pages = (
                    fitted.content,
                    fitted.spacing_pt,
                    fitted.rendered.fill,
                    fitted.rendered.pages,
                )
                fit_warnings = tuple(fitted.warnings)
                messages += self._describe(fitted.changes, new_pool)
            else:
                summary_flags = tuple(checked.flags)

        statuses = dict(old.statuses)
        if status is not None:
            statuses[status_for or bullet_id] = status
        result = ActionResult(
            action=action,  # type: ignore[arg-type]
            bullet_id=bullet_id,
            fit_changes=list(fitted.changes),
            messages=messages,
            summary_dropped=summary_dropped,
        )
        self._history.append(old)
        self._preview = None
        self._snap = _Snap(
            pool=new_pool,
            content=content,
            spacing_pt=spacing,
            fill=fill,
            pages=pages,
            fit_warnings=fit_warnings,
            statuses=statuses,
            summary_flags=summary_flags,
            last=result,
        )
        self._log(
            Decision(
                n=0,
                at="",
                action=action,  # type: ignore[arg-type]
                bullet_id=bullet_id,
                entry_id=entry_id,
                before=before,
                after=after,
                alternative_id=alternative_id,
                fit_changes=list(fitted.changes),
            )
        )
        return result

    @staticmethod
    def _describe(changes: list[FitChange], pool: FitPool) -> list[str]:
        text = {pb.bullet.id: pb.bullet.text for pe in pool.entries for pb in pe.bullets}
        names = {pe.entry.id: pe.entry.title for pe in pool.entries}
        out = []
        for c in changes:
            verb = "Dropped" if c.action == "dropped" else "Added"
            if c.kind == "entry":
                out.append(f"{verb} entry '{names.get(c.id, c.id)}' to keep one page.")
            else:
                out.append(
                    f"{verb} bullet '{c.id}' ({text.get(c.id, '')[:60]}) "
                    f"in '{names.get(c.entry_id, c.entry_id)}' to keep the page full and on one page."
                )
        return out


def _replace_last(snap: _Snap, result: ActionResult) -> _Snap:
    return _Snap(**{**snap.__dict__, "last": result})


def _map_pool(
    pool: FitPool, entry_id: str, fn: Any, new_pool_bullet: tuple[ResumeBullet, float] | None
) -> FitPool:
    """The pool with `fn` applied to one entry's bullet list. An entry left with no bullets is
    dropped (except education), so the fit loop cannot bring back an empty heading."""
    entries: list[PoolEntry] = []
    for pe in pool.entries:
        if pe.entry.id != entry_id:
            entries.append(pe)
            continue
        scores = {pb.bullet.id: pb.score for pb in pe.bullets}
        if new_pool_bullet is not None:
            scores[new_pool_bullet[0].id] = new_pool_bullet[1]
        before = [pb.bullet for pb in pe.bullets]
        if new_pool_bullet is not None and new_pool_bullet[0].id not in {b.id for b in before}:
            before = [*before, new_pool_bullet[0]]
        bullets = [PoolBullet(bullet=b, score=scores[b.id]) for b in fn(before)]
        if bullets or pe.section == "education":
            entries.append(pe.model_copy(update={"bullets": bullets}))
    return FitPool(entries=entries)


def _map_content(content: ResumeContent, entry_id: str, fn: Any) -> ResumeContent:
    sections = []
    for s in content.sections:
        entries: list[ResumeEntry] = []
        for e in s.entries:
            if e.id != entry_id:
                entries.append(e)
                continue
            bullets = fn(e.bullets)
            if bullets or s.kind == "education":
                entries.append(e.model_copy(update={"bullets": bullets}))
        sections.append(s.model_copy(update={"entries": entries}))
    return content.model_copy(update={"sections": sections})
