# GUARDRAILS

Rules for how the resume is built. The renderer enforces the layout rules. The prompts and the validator enforce the content rules. Numbers marked (config) live in `config.yaml`.

## 1. Page
- US Letter, exactly one page, single column.
- Font: Times-style serif (Times New Roman, or a metric-compatible fallback such as Liberation Serif).
- Name 20pt bold centered (config). Body 10.5pt (config). Margins 0.75in (config). These do not change per run.
- Fill target: content ends within 0.5in of the bottom margin and uses at least 95% of usable height, never more than 100% (config).
- No columns, tables, icons, photos, colors or text boxes. Text must be real, selectable, parseable text.

## 2. Header
- Line 1: name, bold, centered.
- Line 2: location | phone | email.
- Line 3: LinkedIn | GitHub (or other links from the profile).
- Separator is ` | `. Email and links are underlined.

## 3. Sections
- Heading: ALL CAPS, bold, left-aligned, with a thin full-width rule directly under it. Every section has the rule.
- Allowed sections: Summary, Education, Technical Skills, Relevant Experience, Projects.
- The AI chooses the order of sections (not the header) based on what the JD's reader needs to see first. It returns a one-line reason per placement.
- Education may move down but may not be removed.
- Summary is optional. The AI decides whether to include one. See section 7.
- A section with no usable content is omitted.

## 4. Entries
- Line 1 (bold): `Organization | Location` on the left, dates right-aligned and bold. Date format `Mon. YYYY - Mon. YYYY` or `Mon. YYYY - Present`.
- Line 2 (italic): role or degree. For projects: the tech stack, italic.
- Project name is bold and underlined, followed by `| GitHub` as a link when a repo URL exists.
- Entries inside a section are ordered reverse-chronologically. The AI chooses which entries make the cut, not their order.

## 5. Bullets
- Filled round bullet with a hanging indent.
- 1 to 2 lines each, never 3. Maximum ~200 characters (config).
- 3 to 4 bullets per entry. Top entries may have 4, lower ones 2 to 3.
- XYZ format: *Accomplished [X], as measured by [Y], by doing [Z].* Start with a past-tense action verb (present tense only for current roles).
- No two bullets in the same entry start with the same verb.
- Bold the numbers and key nouns only (for example `100+ concurrent students`). At most 2 bold phrases per bullet. Never bold whole sentences.
- No first-person pronouns. End each bullet with a period.
- Do not copy sentences from the JD.

## 6. Skills
- One line per category: bold category label, then a comma-separated list.
- The AI may reorder categories and items to match the JD. It may only list skills present in the profile.

## 7. Summary
- 2 to 3 lines. Include only if it can be written from real profile facts and fits the JD.
- No filler adjectives such as "passionate", "results-driven" or "motivated".
- Every claim in it follows rule 8 and cites fact IDs.

## 8. Truthfulness (hard rules)
1. Every bullet and summary claim must cite one or more profile fact IDs. The validator rejects uncited output.
2. Numbers, tools, technologies and dates in generated text must appear in the cited facts, the cited entry's tech list or the profile's skills. Otherwise flag `NOT_IN_SOURCE`.
3. Never invent a number. If the facts have no metric, write `[ADD METRIC]` and flag `NO_METRIC`.
4. JD keywords may be used only where they truthfully describe something in the profile.
5. If the AI wants to say something it cannot source, it puts that in a `suggestions` list for the user instead of the resume.
6. The project README is supporting evidence. The user's own `facts` field is the primary source. If they disagree, the facts win.

## 9. Flags
| Flag | Meaning | Severity |
|---|---|---|
| `NO_METRIC` | Bullet has `[ADD METRIC]` | warning |
| `NOT_IN_SOURCE` | Number, tool or date not found in the cited source | danger |
| `TOO_LONG` | Bullet is over 2 lines | warning |
| `BAD_FORMAT` | Missing action verb or XYZ shape, or ends without a period | warning |
| `DUPLICATE_VERB` | Same starting verb as another bullet in the entry | warning |
| `WEAK_COVERAGE` | Run-level: few JD requirements are covered by the profile | warning |

Flags warn. They do not block approval. See `REVIEW_UI.md` for how export behaves when flags remain.
