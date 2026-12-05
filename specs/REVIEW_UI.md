# REVIEW UI

Two screens. Visual rules are in `DESIGN.md`.

## Screen 1: Input
- Single centered column. A large textarea for the JD, an optional "Target role / company" field, and one primary button: **Tailor resume** (Ctrl/Cmd+Enter).
- Empty state: one sentence explaining what to paste, with a short example.
- While running: a stepped status (Reading job description, Selecting entries, Rewriting bullets, Rendering PDF) with a **Cancel** button. No bare spinner.
- On error: inline banner saying what failed and what to do. The JD text is kept.

## Screen 2: Review
Two panes.

**Left (about 55%): bullet list**
- A summary bar: bullet count, flagged count, accepted count, and a filter (All, Flagged, Unreviewed).
- A collapsible "Why this section order?" panel with the AI's one-line reasons, plus the Summary include/skip reason.
- The bullet list grouped by section and entry, in the resume's order. Each bullet row shows:
  - the bullet text,
  - a provenance chip: `from: <entry> > <fact>`; clicking it shows the source fact text,
  - flag chips inline (never behind a details button),
  - a "Show changes" toggle that shows a word-level diff of the original fact text vs. the rewrite,
  - actions: **Accept**, **Edit** (inline), **Swap** (pick an alternative bullet from the profile), **Remove**.
- A "Suggestions" panel for things the AI wanted to say but could not source.
- A run-level warnings area (for example `WEAK_COVERAGE`, fill below target).

**Right (about 45%): live PDF preview**
- Zoom (Fit, 100%). Page count. A **page-fit meter** showing percent of usable height used, with a text label.
- Hovering or selecting a bullet highlights it in the preview, and clicking in the preview selects the bullet.
- Preview re-renders after every action, debounced and serialized. The last good image stays visible while rendering.

## Behavior
- Edits, swaps and removals re-run the fit loop. If a change would overflow, the app says what it removed to keep one page.
- **Undo** is available for every action.
- Keyboard (active only when the bullet list has focus, with a setting to turn them off): J/K move, A accept, E edit, S swap, R remove, D toggle diff.

## Flags do not block export
- Flagged bullets are marked but do not disable Export.
- Unconfirmed bracketed numbers (for example `[15]`) are highlighted in the preview and flagged `UNCONFIRMED_NUMBER`. A bullet with no metric shows the `NO_METRIC` flag; no placeholder text is written into the bullet.
- On **Export PDF**, if any flag of severity danger or any placeholder remains, show a confirmation listing them with the choice to go back or export anyway.
- If an unconfirmed bracketed number (or any other placeholder text) remains, the file name gets a `_DRAFT` suffix.
- Export is disabled only while the page overflows (this should not normally happen because the fit loop prevents it).

## After export
- Save the PDF to `output/exports/<run id>/<Name> - Resume.pdf` (config `paths.exports_dir`), show a success toast with the file name, and write `decisions.json` to the run folder.
