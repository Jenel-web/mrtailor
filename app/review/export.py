"""Export helpers: what must be confirmed, whether the file is a draft, and the file name.

Pure functions over a `ReviewState`; the session does the rendering and the writing.
"""

from __future__ import annotations

import re

from app.config import Config
from app.models import ExportItem, ReviewState

__all__ = ["export_file_name", "export_items"]

_FORBIDDEN = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def export_file_name(name: str, draft: bool, cfg: Config) -> str:
    """`<file_pattern>[_DRAFT].pdf` with the profile name made safe for a Windows file name."""
    safe = " ".join(_FORBIDDEN.sub(" ", name).split()).strip(" .")
    safe = safe[: cfg.export.max_name_chars].strip(" .") or cfg.export.fallback_name
    stem = cfg.export.file_pattern.format(name=safe) + (cfg.export.draft_suffix if draft else "")
    return _FORBIDDEN.sub("_", stem).strip(" .") + ".pdf"  # the config text must not make a path


def export_items(state: ReviewState, cfg: Config) -> tuple[list[ExportItem], bool]:
    """(everything to confirm, draft). A danger flag or a typed placeholder needs confirmation;
    an unconfirmed bracketed number or a placeholder also makes the file a draft."""
    placeholder = cfg.content.placeholder.lower()
    items: list[ExportItem] = []
    draft = False

    def add_flags(bullet_id: str, text: str, flags: list) -> None:
        nonlocal draft
        for f in flags:
            if f.code == "UNCONFIRMED_NUMBER":
                draft = True
                items.append(_item("unconfirmed_number", bullet_id, f, text))
            elif f.severity == "danger":
                items.append(_item("danger_flag", bullet_id, f, text))

    for section in state.sections:
        for entry in section.entries:
            for b in entry.bullets:
                add_flags(b.id, b.text, b.flags)
                if placeholder in b.text.lower():
                    draft = True
                    items.append(
                        ExportItem(
                            kind="placeholder",
                            bullet_id=b.id,
                            message=f"Placeholder text '{cfg.content.placeholder}' is still in this bullet.",
                            text=b.text,
                        )
                    )
    if state.summary.text:
        add_flags("summary", state.summary.text, state.summary.flags)
        if placeholder in state.summary.text.lower():
            draft = True
            items.append(
                ExportItem(
                    kind="placeholder",
                    bullet_id="summary",
                    message=f"Placeholder text '{cfg.content.placeholder}' is still in the summary.",
                    text=state.summary.text,
                )
            )
    return items, draft


def _item(kind: str, bullet_id: str, flag, text: str) -> ExportItem:
    return ExportItem(
        kind=kind,  # type: ignore[arg-type]
        bullet_id=bullet_id,
        code=flag.code,
        message=flag.message,
        text=text,
    )
