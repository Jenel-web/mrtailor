# DESIGN

Simple, calm and professional. A soft sage-tinted neutral interface with one muted green accent. Nothing decorative and nothing loud: colors are low-saturation, and the only stronger hues are the two flag colors, which stay pastel. The UI uses a sans-serif font so the serif resume stands out as the document.

## Principles
1. Flags, sources and diffs appear inline on the bullet they concern.
2. Color is never the only signal. Every status pairs an icon and text.
3. One primary action per screen.
4. Light mode only for v0.

## Colors
Mood: relaxed sage green, soft pastel flags. Pastel surfaces carry the color; text and icons use the darker `fg` tones so contrast holds.

| Token | Hex | Use |
|---|---|---|
| `bg.canvas` | #FFFFFF | Panels, cards, inputs |
| `bg.subtle` | #F4F7F5 | App background, PDF pane backdrop, toolbar (a faint sage tint) |
| `border.default` | #D5DED8 | Dividers and card outlines only |
| `border.control` | #7C8C83 | Input, checkbox and select borders (3:1 on white) |
| `text.default` | #26302B | Body text and headings (soft green-black, not pure black) |
| `text.muted` | #5A6A61 | Provenance chips, helper text |
| `accent` | #4A7560 | Primary button fill (white text), focus ring, selected bullet bar |
| `accent.hover` | #3F6650 | Button hover and active, and link and selected-text color (`accent.text`) |
| `accent.subtle` | #E3EDE6 | Selected bullet row, active segmented control |
| `success.fg` / `success.bg` | #2F6B47 / #E1EFE5 | Accepted, fits on page |
| `warning.bg` | #FFF8B8 | Pale yellow: warning chip background |
| `warning.tint` | #FFFBD6 | Flagged row background (lighter than the chip) |
| `warning.fg` | #6B5300 | Warning chip text |
| `warning.icon` | #8A7200 | Warning icon and the 3 px left border on flagged rows |
| `danger.accent` | #D9544D | Pale red: 3 px left border and icon on danger rows. Never used for text |
| `danger.fg` | #B03A34 | Danger text, error text, overflow label |
| `danger.bg` | #FBE4E2 | Danger chip and banner background |
| `danger.tint` | #FDEEED | Danger row background |
| `diff.add` | #E4F4E8 line, #BFE3C9 words | Rewritten words |
| `diff.del` | #FBE4E2 line, strikethrough | Removed words |

Flag colors: yellow is soft butter, red is a pale coral. Both are pastel fills with a darker text tone and an icon. Neither is ever a saturated fill behind white text.

Text pairs must meet WCAG AA (4.5:1). Input borders use `border.control` to meet 3:1. Checked: every text pair above is at least 4.5:1 (lowest: `danger.fg` on `danger.bg` 4.9, `white` on `accent` 5.2); `danger.accent` and `warning.icon` are graphics only (3:1). Re-check any new pair.

## Typography (UI only)
Font: `-apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans", Helvetica, Arial, sans-serif` (Inter is an acceptable alternative). Numbers use tabular figures. Keyboard hints use a monospace font.

| Role | Size / line | Weight |
|---|---|---|
| Caption, chips, hints | 12 / 16 | 500 |
| Body, bullet text, inputs | 14 / 20 | 400 |
| JD textarea | 16 / 24 | 400 |
| Entry header in list | 14 / 20 | 600 |
| Pane title | 16 / 24 | 600 |
| Screen title | 20 / 28 | 600 |

The resume itself uses the Times-style serif defined in `GUARDRAILS.md`. Never use it in the UI.

## Spacing and shape
- Spacing scale: 2, 4, 8, 12, 16, 24, 32, 48 px.
- Radius: 6 px for controls and cards, fully round for chips.
- Button heights: 28 px (row actions), 32 px (default), 40 px (Export).
- Pointer targets at least 24 by 24 px.

## Layout
Review screen, 1280 px wide or more:

```
┌──────────────────────────────────────────────────────────────────────────┐
│ Mr. Tailor   Role · Company            [Re-run] [Undo] [Export PDF]       │
├───────────────────────────────────────┬──────────────────────────────────┤
│ 14 bullets · 3 flagged · 9 accepted   │ Zoom [Fit][100%]  Page fit 96%   │
│ Filter: [All][Flagged][Unreviewed]    │ ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓░                 │
│ ▸ Why this section order?             │                                  │
│                                       │  ┌────────────────────────────┐  │
│ EXPERIENCE · Org (2024-)              │  │  resume preview (serif)    │  │
│ ┃⚠ Bullet text …                      │  │                            │  │
│ ┃  from: Org > fact   [No metric]     │  │                            │  │
│ ┃  [Accept][Edit][Swap][Remove]       │  └────────────────────────────┘  │
├───────────────────────────────────────┴──────────────────────────────────┤
│ J/K move · A accept · E edit · S swap · R remove · D diff                │
└──────────────────────────────────────────────────────────────────────────┘
```

Top bar 48 px. The divider between panes is draggable. The left pane scrolls independently. The PDF page sits on `bg.subtle` with a soft shadow. Input screen is one centered column, 720 px max.

## Components
1. **Button:** primary (accent fill, white text), secondary (white fill, `border.control`), danger-ghost, icon. States: hover, active, disabled, focus. Focus ring is 2 px `accent` with a 2 px offset.
2. **TextArea / TextInput:** visible label above, `border.control`, helper text in muted, error text in `danger.fg` with an icon.
3. **BulletRow:** text, provenance chip, flag chips, diff toggle, action group. Flagged rows get a 3 px `warning.icon` left border and a `warning.tint` background. Danger flags use a 3 px `danger.accent` border and `danger.tint`.
4. **FlagChip / StatusChip:** warning, danger, success, neutral. Always an icon plus text (for example `⚠ No metric`, `⊘ Not in source`, `✔ Accepted`).
5. **DiffText:** inline word-level diff using the diff colors, with strikethrough on deletions.
6. **PageFitMeter:** a themed bar (`role="meter"`, 8 px high, fill `success.fg` or `danger.accent`, track `border.default`; a native `<meter>` ignores the palette) with a text label and the number always shown. Below 85%: neutral, "Room for more". 85 to 100%: success, "Fits on one page". Over 100%: danger, "Overflows".
7. **PdfPreview:** zoom controls, page count, debounced re-render with a "Rendering…" overlay that keeps the last image visible, and a hidden text version for screen readers.
8. **SectionOrderNote:** collapsible panel with 1 to 3 sentences.
9. **States:** empty (one sentence and an example), loading (stepped checklist with Cancel), error (inline banner in `danger.bg` that says what failed and what to do; never erase the user's input).
10. **Toast:** success only, for example "Exported Jane Doe - Resume.pdf" (the real file name comes from the export result). Every bullet action has Undo.

## Accessibility
- Visible focus on every control. Sticky bars must not cover the focused bullet (use scroll margin).
- Single-key shortcuts work only when the list has focus, and can be turned off in settings.
- The page-fit number and every flag are text, not color alone.
- Provide an accessible label for every icon button.
