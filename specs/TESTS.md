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
- Fill is between 95% and 100%, or below 95% with the `UNDER_FILLED` warning (never silently); never above 100%. The small sample profile cannot fill a page, so its fixture runs pass through the warning, and that is not a verified fill. `fixtures/profile.large.json` (fictional) is the offline check that a profile with enough content lands inside 95-100% with no warning. Fill on the real profile is a manual check.
- Font family and sizes in the PDF match config.
- Section headings have the rule, dates are right-aligned, names and dates are bold.
- PDF text is extractable and in reading order (single column, no images).
- Fit loop: adding or removing a bullet changes the fill in the expected direction; it never exceeds 8 iterations.

**Regression suite (`tests/test_regression.py`)**
Every fixture JD (QIMA included) through the recorded replies (a missing recording fails, it never skips), plus scripted runs; each check runs on the HTML, the PDF text and the bullet text.
- Experience present with bullets; Education and at least 2 Projects (see `test_required_sections.py`).
- No "as measured by" or "by doing"; no placeholder text (`[ADD METRIC]`, any bracketed text, TODO, TBD, XXX, the summary stand-in).
- A written summary is supported by the final page (no danger flag, `check_summary` has no rejects); the summary run is not vacuous.
- The Skills section order differs between JDs and holds the same skills.
- Exactly one page; the fill rule above.
- The checks can fail: a test feeds them the old problems and expects them to be caught.

**Privacy**
- Prompts sent to the model contain no phone, email or links from the profile.

**Pipeline**
- Each stage works alone on saved input.
- A Gemini timeout produces a clear error and keeps the JD text.
- The run log folder contains all expected files.

**UI**
- Flags appear inline on the bullet. Export shows a confirmation when danger flags or placeholders remain. File name gets `_DRAFT` when a placeholder remains.
- Undo restores the previous state. Keyboard shortcuts work only when the list has focus.

**G-series regression (`tests/test_regression_g7.py`)**
- Three job types run end to end on `fixtures/profile.ai.json` (fictional): AI/ML (`aiml_qima.txt`), software engineering (`softwareeng_manulife.txt`) and QA/operations (`qa_ops_harborline.txt`, fictional). The model replies are scripted as a model that judges by meaning would give them; the real pipeline, fit loop, Chromium and PDF run.
- For every job: no `*` in the PDF text, HTML or bullets; every bullet cites facts of its own entry; one page and fill 95-100% or the explicit `UNDER_FILLED` warning (a pass through the warning is not a verified fill); no number outside the cited facts, no placeholder.
- AI/ML job: the guardrails fact (`atlas-2`) and the evaluation fact are picked, at least 2 bullets come from LLM/RAG/guardrails/evaluation facts, the API-guard and dashboard facts are not, Python leads the Languages line and the Atlas tech line. A control run with no by-meaning evidence must lose the guardrails/evaluation pair, so the assertions can fail.
- Software job: the languages the JD names lead; QA job: testing and coordination facts are picked and a JD language leads. The three jobs give three different resumes.
- Limit: scripted replies prove what the code does with a good judgement, not that the live model gives one. Live check: `python -m app.cli run fixtures/jds/aiml_qima.txt --profile fixtures/profile.ai.json --fast`.

## Manual check (author)
For each of the 5 fixture JDs: read the PDF and confirm it matches the JD, nothing is invented, the format looks right, and the page looks full.

## Definition of done (v0)
- Pasting a JD gives a reviewed, exported one-page PDF in under 60 seconds.
- All automated checks above pass.
- No fabricated claims across the 5 fixture JDs, and every missing metric is flagged.
- The author is satisfied with the results on those 5 JDs.
