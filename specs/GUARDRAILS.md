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
- Allowed sections: Summary, Education, Technical Skills, Experience, Projects. The experience heading is exactly "Experience".
- The AI chooses the order of sections (not the header) based on what the JD's reader needs to see first. It returns a one-line reason per placement.
- Education may move down but may not be removed.
- **Required sections (minimums).** Relevance decides order and the number of bullets, never whether a required section exists:
  - Experience: if the profile has any experience entries, at least 1 entry with at least 2 bullets.
  - Education: at least 1 entry.
  - Projects: at least 2 entries (when the profile has 2 or more).
  - If the profile has fewer entries than a minimum, include what exists.
- When the page overflows, the fit loop removes Projects bullets first. It never removes a required section or takes an entry below its minimum.
- Summary is optional. The AI decides whether to include one. See section 7.
- A section with no usable content (the profile has none of it) is omitted.

## 4. Entries
- Line 1 (bold): `Organization | Location` on the left, dates right-aligned and bold. Date format `Mon. YYYY - Mon. YYYY` or `Mon. YYYY - Present`. If the start and end month are the same, show one date (`Oct. 2026`), never `Oct. 2026 - Oct. 2026`. A project whose `status` is `paused` never shows `Present` as its end date (see profile schema).
- Line 2 (italic): role or degree. For projects: the tech stack, italic, ordered by relevance to the JD, leaving out generic items (for example HTML) unless the JD asks for them.
- Project name is bold and underlined, followed by `| GitHub` as a link when a repo URL exists.
- Entries inside a section are ordered reverse-chronologically. The AI chooses which entries make the cut, not their order.

## 5. Bullets
- Filled round bullet with a hanging indent.
- 1 to 2 lines each, never 3. Maximum ~200 characters (config).
- 3 to 4 bullets per entry. Top entries may have 4, lower ones 2 to 3.
- XYZ order (what was achieved, the measurable result, how) is a guide for content, not wording. Never write the literal phrases "as measured by" or "by doing". Target style: "Monitored **100+ concurrent students** across 2 live exams by delivering a Chrome extension and live proctor dashboard."
- A fact with no real numeric or measurable result produces a bullet with no metric clause. Never write `[ADD METRIC]` or any placeholder in resume text. Flag it `NO_METRIC` in the review screen instead. A result that is only descriptive must not be written as a measurement.
- Start with a past-tense action verb (present tense only for current roles). The verb must match the real action (build, deliver, design, secure, automate, benchmark). Never use "Executed", "Utilized", "Leveraged" or "Responsible for". The same opening verb may appear at most twice in the whole resume.
- No two bullets in the same entry start with the same verb.
- Bold the numbers and key nouns only (for example `100+ concurrent students`). At most 2 bold phrases per bullet. Never bold whole sentences.
- No first-person pronouns. End each bullet with a period.
- Do not copy sentences from the JD.

## 6. Skills
- One line per category: bold category label, then a comma-separated list.
- The AI reorders categories and the items inside them by relevance to the JD. Items may be dropped only when space is needed, lowest relevance first. It may only list skills present in the profile and never changes a skill's name.

## 7. Summary
- Maximum 2 lines. Include only if it can be written from real profile facts and fits the JD.
- It is generated last, from the final selected content only (the bullets, entries, education and skills that are on the page).
- Every claim must be supported by something on the page and cites fact IDs (rule 8). A term in the summary that appears nowhere on the page or in the profile gets `NOT_IN_SOURCE` and the summary is rejected and regenerated.
- No filler adjectives such as "passionate", "results-driven" or "motivated". Never use "expertise", "expert" or "proven"; say "experience" or "capability".

## 8. Truthfulness (hard rules)
1. Every bullet and summary claim must cite one or more profile fact IDs. The validator rejects uncited output.
2. Numbers, tools, technologies and dates in generated text must appear in the cited facts, the cited entry's tech list or the profile's skills. Otherwise flag `NOT_IN_SOURCE`.
3. Never invent a number. If the facts have no metric, write the bullet without a metric clause and flag `NO_METRIC` (the flag lives in the review screen, not in the resume text).
3a. Any bracketed number in a profile fact, such as `[15]`, is an unconfirmed placeholder. It may be used in text but is flagged `UNCONFIRMED_NUMBER` (danger). While any remain, export shows the confirmation dialog and adds `_DRAFT` to the file name. No placeholder text may appear in a finished export without that warning.
4. JD keywords may be used only where they truthfully describe something in the profile.
5. If the AI wants to say something it cannot source, it puts that in a `suggestions` list for the user instead of the resume.
6. The project README is supporting evidence. The user's own `facts` field is the primary source. If they disagree, the facts win.

## 9. Flags
| Flag | Meaning | Severity |
|---|---|---|
| `NO_METRIC` | The cited facts have no real metric, so the bullet has none | warning |
| `UNCONFIRMED_NUMBER` | Text uses a bracketed placeholder number from a profile fact, e.g. `[15]` | danger |
| `NOT_IN_SOURCE` | Number, tool or date not found in the cited source | danger |
| `TOO_LONG` | Bullet is over 2 lines | warning |
| `BAD_FORMAT` | Missing action verb, ends without a period, uses "as measured by" / "by doing" / a banned verb, or contains `[ADD METRIC]` | warning |
| `DUPLICATE_VERB` | Same starting verb as another bullet in the entry, or used more than twice in the resume | warning |
| `WEAK_COVERAGE` | Run-level: few JD requirements are covered by the profile | warning |

Flags warn. They do not block approval. See `REVIEW_UI.md` for how export behaves when flags remain.
