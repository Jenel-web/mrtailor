# DESIGN

Simple, calm and professional. A neutral gray interface with one blue accent. Nothing decorative. The UI uses a sans-serif font so the serif resume stands out as the document.

## Principles
1. Flags, sources and diffs appear inline on the bullet they concern.
2. Color is never the only signal. Every status pairs an icon and text.
3. One primary action per screen.
4. Light mode only for v0.

## Colors
| Token | Hex | Use |
|---|---|---|
| `bg.canvas` | #FFFFFF | Panels, cards, inputs |
| `bg.subtle` | #F6F8FA | App background, PDF pane backdrop, toolbar |
| `border.default` | #D1D9E0 | Dividers and card outlines only |
| `border.control` | #818B98 | Input, checkbox and select borders |
| `text.default` | #1F2328 | Body text and headings |
| `text.muted` | #59636E | Provenance chips, helper text |
| `accent` | #0969DA | Primary button, links, focus ring, selected bullet bar |
| `accent.subtle` | #DDF4FF | Selected bullet row |
| `success.fg` / `success.bg` | #1A7F37 / #DAFBE1 | Accepted, fits on page |
| `warning.fg` / `warning.bg` | #7D4E00 / #FFF8C5 | Warning chip text and background |
| `warning.icon` | #9A6700 | Warning icon and the 3 px left border on flagged rows |
| `danger.fg` / `danger.bg` | #D1242F / #FFEBE9 | Errors, "Not in source", overflow |
| `diff.add` | #E6FFEC line, #ABF2BC words | Rewritten words |
| `diff.del` | #FFEBE9 line, strikethrough | Removed words |

Text pairs must meet WCAG AA (4.5:1). Input borders use `border.control` to meet 3:1. Re-check every pair in a contrast checker before shipping.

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
3. **BulletRow:** text, provenance chip, flag chips, diff toggle, action group. Flagged rows get a 3 px `warning.icon` left border and a light `warning.bg` tint. Danger flags use `danger` colors.
4. **FlagChip / StatusChip:** warning, danger, success, neutral. Always an icon plus text (for example `⚠ No metric`, `⛔ Not in source`, `✔ Accepted`).
5. **DiffText:** inline word-level diff using the diff colors, with strikethrough on deletions.
6. **PageFitMeter:** a `<meter>` with a text label and the number always shown. Below 85%: neutral, "Room for more". 85 to 100%: success, "Fits on one page". Over 100%: danger, "Overflows".
7. **PdfPreview:** zoom controls, page count, debounced re-render with a "Rendering…" overlay that keeps the last image visible, and a hidden text version for screen readers.
8. **SectionOrderNote:** collapsible panel with 1 to 3 sentences.
9. **States:** empty (one sentence and an example), loading (stepped checklist with Cancel), error (inline banner in `danger.bg` that says what failed and what to do; never erase the user's input).
10. **Toast:** success only, for example "Exported Jane_Doe_Acme.pdf". Every bullet action has Undo.

## Accessibility
- Visible focus on every control. Sticky bars must not cover the focused bullet (use scroll margin).
- Single-key shortcuts work only when the list has focus, and can be turned off in settings.
- The page-fit number and every flag are text, not color alone.
- Provide an accessible label for every icon button.
