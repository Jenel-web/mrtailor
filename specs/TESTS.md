# TESTS

## Fixtures
- `fixtures/profile.sample.json`: a realistic profile that validates against `profile.schema.json`, with 2 experiences, 3 projects (with README `.md` files), education and skills. Include a few facts with no metric on purpose.
- `fixtures/jds/`: at least 5 real job descriptions of different kinds (for example backend, QA, full-stack, data, general IT).
- Tests that call Gemini use recorded responses by default. A separate command runs them live.

## Automated checks

**Schema**
- Valid profile loads. Invalid profiles fail with the file path and field name.

**Validator (`PIPELINE.md` stage 4)**
- Uncited bullet is rejected.
- A bullet with a number not in its cited facts gets `NOT_IN_SOURCE`.
- A bullet naming a tool not in the facts, entry tech or skills gets `NOT_IN_SOURCE`.
- Cited facts with no real number get `NO_METRIC`; a bracketed number like `[15]` used in text gets `UNCONFIRMED_NUMBER` (danger); `[ADD METRIC]` in text is `BAD_FORMAT`.
- "as measured by", "by doing" and the banned opening verbs are `BAD_FORMAT`; an opening verb used more than twice on the page is `DUPLICATE_VERB`.
- Over-length, missing verb, missing period and duplicate verb are detected.

**Layout and fit**
- Output PDF has exactly 1 page, for all fixture JDs.
- Fill is between 95% and 100% for all fixture JDs (or the run reports a warning).
- Font family and sizes in the PDF match config.
- Section headings have the rule, dates are right-aligned, names and dates are bold.
- PDF text is extractable and in reading order (single column, no images).
- Fit loop: adding or removing a bullet changes the fill in the expected direction; it never exceeds 8 iterations.

**Privacy**
- Prompts sent to the model contain no phone, email or links from the profile.

**Pipeline**
- Each stage works alone on saved input.
- A Gemini timeout produces a clear error and keeps the JD text.
- The run log folder contains all expected files.

**UI**
- Flags appear inline on the bullet. Export shows a confirmation when danger flags or placeholders remain. File name gets `_DRAFT` when a placeholder remains.
- Undo restores the previous state. Keyboard shortcuts work only when the list has focus.

## Manual check (author)
For each of the 5 fixture JDs: read the PDF and confirm it matches the JD, nothing is invented, the format looks right, and the page looks full.

## Definition of done (v0)
- Pasting a JD gives a reviewed, exported one-page PDF in under 60 seconds.
- All automated checks above pass.
- No fabricated claims across the 5 fixture JDs, and every missing metric is flagged.
- The author is satisfied with the results on those 5 JDs.
