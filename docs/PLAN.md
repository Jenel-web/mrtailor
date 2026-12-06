# PLAN — Mr. Tailor v0

Source of truth for scope is `specs/`. Progress lives in `state.md`. This file defines the architecture and the tickets.

## Rules for every ticket
- **Vertical slice:** each ticket delivers one working, tested behavior through all layers it needs (never "all models first", never "all tests last").
- **Fresh-agent ready:** a ticket lists its blockers, the specs to read and its acceptance criteria. An agent with no chat history must be able to finish it from `state.md`, `CLAUDE.md`, this file and those specs.
- **Backend and frontend never share a ticket.** Frontend tickets consume a backend that is already `DONE`.
- **Frontend tickets must use the reference images** in `specs/reference/` and `specs/DESIGN.md` (colors, type, spacing, components) and `specs/REVIEW_UI.md`. Compare the result to the images before marking `DONE`.
- Tests use recorded Gemini responses and never call the network. Live runs use a separate command.
- No hard-coded config values, model names or personal data. All numbers come from `config.yaml`.
- Follow the non-negotiable rules in `CLAUDE.md`.

## Architecture: few, deep modules, small interfaces

Dependencies point downward only. A module may import only from the layers below it, and only its public names (what `__init__.py` exports). Anything prefixed `_` is private.

```
web (routes, templates)          app/web/           thin: parse request, call a service, render
  └─ services: orchestrator, review, export
app/pipeline/orchestrator.py     run_pipeline(jd, profile, ...) -> RunResult
app/review/                      ReviewSession (actions, undo, re-fit, export)
  └─ stages: jd, ranking, rewrite, validation, render (render + fit)
  └─ foundations: config, profile, llm, runs, models
```

### Module map (public interface)

| Module | Public interface | Hides |
|---|---|---|
| `app/config.py` | `load_config(path=None) -> Config` (frozen, typed) | YAML parsing, defaults, path resolving |
| `app/models.py` | Pydantic types only: `Profile`, `ParsedJD`, `Ranking`, `Bullet`, `Flag`, `ResumeContent`, `RunResult` | none (data only, no logic) |
| `app/profile.py` | `load_profile(path, cfg=None) -> Profile`, `ProfileError(path, field)`, `strip_contact(profile) -> Profile`, `read_readme(project, cfg=None) -> str` (emails and links scrubbed), `assert_no_contact(text, profile, stage)` / `PrivacyError`, `scrub_contact_text(text)` | JSON Schema validation, README trimming |
| `app/llm.py` | `LLMClient(cfg, backend=None, sleep=...).generate_json(stage, prompt, schema) -> dict`; `RecordedLLM(recorded_dir)` replays and `RecordingLLM(inner, recorded_dir)` records, for tests; typed errors `LLMError`, `LLMNoKey`, `LLMUnavailable`, `LLMBadResponse`, `RecordingNotFound` (each carries `.prompt`) | Gemini SDK, retries, backoff, timeouts, recording and replay |
| `app/pipeline/parse_jd.py` | `parse_jd(text, llm, cfg) -> ParsedJD` | prompt, response schema, one retry |
| `app/pipeline/rank.py` | `rank(jd, profile, llm, cfg) -> Ranking`; `select(ranking, profile, cfg, reserve=False) -> Selection` | scoring prompt, selection by score within limits |
| `app/pipeline/rewrite.py` | `rewrite(selection, jd, profile, llm, cfg) -> RewriteResult(rewrite, report, notes)` | prompt, README trimming use, privacy assertion, one regeneration of rejected bullets, bullet ids |
| `app/pipeline/coverage.py` | `fact_covers(profile, coverage, cfg)`, `pick_order(...)`, `build_report(...)`, `has_real_metric(fact)` | Which facts cover which JD requirements; greedy coverage pick order; coverage.json report (F5) |
| `app/pipeline/skills.py` | `tailor_skills(skills, jd, cfg)`, `score_skills(...)`, `drop_least_relevant(skills, jd, cfg)` | JD relevance of profile skills (weights in config), ordering, last-resort drop |
| `app/pipeline/summary.py` | `write_summary(content, jd, profile, llm, cfg, measure_lines=None) -> SummaryResult(summary, report, notes)`; `check_summary(...)`; `page_facts(...)` | summary prompt built from the final page only, privacy assertion, page-only support check, banned words, measured 2-line limit, one regeneration |
| `app/pipeline/validate.py` | `validate(rewrite, profile, cfg) -> ValidationReport` | number, tool, format and duplicate-verb checks |
| `app/pipeline/render.py` | `render(content, cfg, preview=False, entry_spacing_pt=None) -> Rendered(html, pdf, fill, pages)`; `summary_lines(text, basics, cfg) -> int`; `fit(content, pool: FitPool, cfg) -> FitResult` | Jinja template, Playwright, height measurement, fit loop |
| `app/pipeline/orchestrator.py` | `run_pipeline(jd_text, profile, llm, cfg, on_step, cancel, store=None) -> RunResult`; `StageError(stage, cause, jd_text, run_dir)`, `PipelineCancelled(before)`, `STEP_NAMES` | stage order, state passing, run log writes, building the fit pool from the rewrite |
| `app/runs.py` | `RunStore(runs_dir).create() -> run_id` / `.save(name, obj)` / `.load(run_id) -> RunResult` | folder layout `output/runs/<YYYYmmdd-HHMMSS>/` (suffix `-2`, `-3` on collision) |
| `app/cli.py` | `python -m app.cli run <jd.txt> [--profile PATH] [--replay \| --record]` | argument parsing, printing |
| `app/review/session.py` | `ReviewSession.from_run(run, profile=None, cfg=None)`; `.accept(id)/.edit(id, text)/.swap(id, alternative_id)/.remove(id)` each return `ActionResult`; `.alternatives(id)`; `.undo()` (no id, walks back one action); `.state()`; `.preview()`; `.decisions`; `.export_check() -> ExportCheck`; `.export(confirm=False) -> ExportResult` (status exported / needs_confirmation / refused) | decision history, re-fit after each action, export naming |
| `app/web/` | FastAPI routers and Jinja templates only | HTTP details |

Each module owns its tests in `tests/`, mirroring the module name.

### Target repo layout
```
app/{config,models,profile,llm,runs}.py
app/pipeline/{parse_jd,rank,rewrite,validate,render,orchestrator}.py
app/review/{__init__,session}.py
app/web/{__init__,routes_run,routes_review}.py   (+ app/main.py creates the app)
app/templates/  app/static/
tests/ (mirrors app/, plus tests/recorded/ for saved Gemini replies)
fixtures/{profile.sample.json, jds/, projects/}
specs/reference/   (reference images for frontend tickets)
```
The empty scaffold files already exist. T01 aligns them with this layout.

---

## Tickets

Format: **Blocked by** (tickets and facts that must be true first) · **Read** (spec files) · **Slice** · **Acceptance criteria**.

### T01 — Scaffold, config, project structure, quality gates
- **Blocked by:** none.
- **Read:** `CLAUDE.md`, `specs/PIPELINE.md` (Config), `specs/GUARDRAILS.md` (values for config), `specs/MILESTONES.md` (Day 1).
- **Slice:** a running FastAPI app that loads typed config and answers `GET /health`, with test, lint and type tooling, and the layout above enforced.
- **Acceptance criteria:**
  - `config.yaml` holds every value listed in `PIPELINE.md` Config (model names, temperature, page and font values, fill target, max bullets, max bullet length, retries, spacing range, paths). `load_config()` returns a frozen typed object; a missing or invalid key fails with the key name.
  - `requirements.txt` (or `pyproject.toml`) pins FastAPI, Jinja2, Playwright, a Gemini SDK, pydantic, jsonschema, PyYAML, pytest, ruff. `README` section or `CLAUDE.md` note gives install and run commands (including `playwright install chromium`).
  - Folders and stub modules match the Target repo layout and Module map. Stubs expose the named interfaces with `NotImplementedError`.
  - `.gitignore` covers `data/profile.json`, `output/`, `.env`, caches, venv.
  - An import-boundary test fails if a lower layer imports a higher one or a private name.
  - `pytest` and `ruff check` pass. `GET /health` returns 200 in a test.
  - No model names or API keys appear in code (grep test).

### T02 — Profile loading and validation
- **Blocked by:** T01.
- **Read:** `specs/profile.schema.json`, `specs/PRODUCT.md`, `specs/TESTS.md` (Fixtures, Schema), `specs/PIPELINE.md` (Errors).
- **Slice:** `load_profile()` from file to typed `Profile`, plus `fixtures/profile.sample.json` and its project READMEs.
- **Acceptance criteria:**
  - Sample profile validates: 2 experiences, 3 projects (each with a README `.md` under `fixtures/projects/`), education, skills, and some facts with no metric on purpose.
  - Invalid profiles raise `ProfileError` naming the file path and field.
  - Fact IDs are unique across the profile and each is prefixed by its entry ID; duplicates fail.
  - `strip_contact()` returns a profile with no phone, email or links; a test proves none of those strings survive serialization.
  - `read_readme()` trims to title, overview, features, stack, results, targeting under 600 tokens.
  - Startup refuses to run on an invalid profile and prints path and field.
  - Missing `data/profile.json` gives a clear message, not a stack trace. No personal data in code.

### T03 — Render a hard-coded resume to a one-page PDF
- **Blocked by:** T01.
- **Read:** `specs/GUARDRAILS.md` (all, especially 1 to 6), `specs/PIPELINE.md` (stage 5), `specs/TESTS.md` (Layout), `specs/MILESTONES.md` (Day 2 to 3).
- **Slice:** `render(content, cfg)` turns a `ResumeContent` object into HTML and PDF, with contact details inserted at render time.
- **Acceptance criteria:**
  - Jinja template `resume.html` implements header, section heading with rule, entries (bold org and location, right-aligned bold dates, italic role or stack), bullets (filled round, hanging indent), skills lines, summary. Date format `Mon. YYYY - Mon. YYYY` / `Present`.
  - Fixed values (font, sizes, margins) come from config only. Single column, no tables, icons, images or colors. Email and links underlined; project name bold and underlined with `| GitHub` link when repo URL exists.
  - Bold phrases come from `bold_phrases`, at most 2 per bullet.
  - A hard-coded fixture resume renders to exactly 1 US Letter page; PDF text is extractable and in reading order; fonts and sizes match config (test reads the PDF).
  - Placeholder-style text (a typed `[ADD METRIC]` or an unconfirmed bracketed number like `[15]`) is highlighted in the HTML preview variant only, never in the exported PDF styling beyond plain text. (F3: the pipeline itself never writes `[ADD METRIC]`.)
  - Render returns `html, pdf, pages`. Concurrent renders are serialized.

### T04 — Fill measurement and fit loop
- **Blocked by:** T03.
- **Read:** `specs/PIPELINE.md` (stage 5), `specs/GUARDRAILS.md` (1, 3, 5), `specs/TESTS.md` (Layout and fit), `specs/MILESTONES.md` (Day 4 to 5).
- **Slice:** `fit(content, pool, cfg)` adds or removes bullets and entries until the page is 95 to 100% full.
- **Acceptance criteria:**
  - Fill percent is measured from the same Playwright render used for the PDF, against usable height.
  - Over 100%: removes the lowest-ranked bullet, then drops the lowest-ranked entry when one has fewer than 2 bullets. Under 95%: adds the highest-ranked unused bullet from an included entry, then the highest-ranked unused entry.
  - Spacing between entries adjusts only within the configured range. Font size and margins never change.
  - Max 8 iterations. If it cannot land in range, returns the best result below 100% with a run-level warning.
  - Returns fill percent, final content, and a list of what was added and dropped.
  - Tests with hard-coded pools: adding or removing a bullet moves fill in the expected direction; never more than 8 iterations; result is 1 page.

### T05 — Validator and flags
- **Blocked by:** T02.
- **Read:** `specs/PIPELINE.md` (stage 4), `specs/GUARDRAILS.md` (5, 8, 9), `specs/TESTS.md` (Validator).
- **Slice:** `validate(rewrite, profile, cfg)` returns flags per bullet and for the summary.
- **Acceptance criteria:**
  - Uncited bullet, unknown fact ID, or fact not belonging to the entry is a reject result (caller regenerates).
  - Number not in cited facts' `did` or `result` gives `NOT_IN_SOURCE` (danger). Tool or technology not in cited facts, entry `tech` or profile skills gives `NOT_IN_SOURCE`.
  - (Superseded by F3) Cited facts with no real number give `NO_METRIC`; a bracketed number like `[15]` used in text gives `UNCONFIRMED_NUMBER`. Over length gives `TOO_LONG`. Missing verb, wrong tense, missing period, "as measured by" / "by doing", banned verbs or placeholder text give `BAD_FORMAT`. Same starting verb in an entry, or more than twice on the page, gives `DUPLICATE_VERB`.
  - Each flag carries code, severity, bullet ID and a human message. Severity table matches `GUARDRAILS.md` section 9.
  - One test per flag, plus one clean bullet with no flags. Runs with no AI and no network.

### T06 — LLM client and `parse_jd` stage
- **Blocked by:** T01.
- **Read:** `specs/PIPELINE.md` (Config, stage 1, Errors), `specs/TESTS.md` (Fixtures: recorded responses), `CLAUDE.md` (Stack).
- **Slice:** `parse_jd(text)` from pasted JD to `ParsedJD` through the real client code path, with a recorded-response test double.
- **Acceptance criteria:**
  - `LLMClient.generate_json` uses the model named in config for the stage, a response schema, retry once on invalid JSON, and retry with backoff (max 2) on timeout or rate limit, then raises a typed error that carries no JD loss.
  - `RecordedLLM` replays saved replies from `tests/recorded/` keyed by stage and input hash; a separate command (`pytest -m live`) records or runs live. Default test run never touches the network.
  - `parse_jd` returns `{role, company?, required_skills, preferred_skills, keywords, responsibilities, seniority?}`.
  - `parse_jd` works alone on saved input. Invalid JSON twice raises a clear error.
  - API key read from an env var only.

### T07 — `rank` stage and code-based selection
- **Blocked by:** T02, T06.
- **Read:** `specs/PIPELINE.md` (stage 2), `specs/GUARDRAILS.md` (3, 5, 7), `specs/profile.schema.json`.
- **Slice:** from `ParsedJD` and a contact-stripped profile to a scored ranking and a code-made selection.
- **Acceptance criteria:**
  - `rank()` returns a score (0 to 1) and one-line reason for every entry and fact, `section_order` with a reason per section, `include_summary` with a reason, and `coverage` (covered vs. not covered).
  - Prompt input is built from `strip_contact()` output only.
  - `select()` is pure code: picks entries and facts by score within configured bullet limits (3 to 4 per entry, fewer for lower entries); entries are ordered reverse-chronologically; Education is never removed; empty sections are omitted.
  - Low coverage adds `WEAK_COVERAGE`.
  - Unknown IDs from the model are dropped with a logged note; the stage never crashes on them.
  - Each function works alone on saved input (recorded test).
- **How ranking and coverage work (decided 2026-12-03):**
  - Gemini judges meaning; code does the arithmetic. Gemini returns a 0 to 1 score and reason per entry and fact, the section order, the summary decision, and for every JD requirement (`required_skills` and `preferred_skills`) a verdict `covered` or not, with the fact IDs that support it.
  - Code checks the verdicts. Unknown fact IDs are dropped (and noted). A "covered" verdict with no valid supporting fact becomes not covered, so the model cannot claim coverage it cannot point to. Requirements the model skipped count as not covered.
  - Code computes `coverage.ratio` = covered weight / total weight, with required skills weighing `coverage.required_weight` and preferred ones `coverage.preferred_weight` (config). It also computes `coverage.required_ratio` (required skills only).
  - `WEAK_COVERAGE` (warning, run-level, lists the missing requirements) is added when `ratio < coverage.weak_ratio` or `required_ratio < coverage.weak_required_ratio` (config). A JD with no requirements gets no ratio and no flag.
  - Ranking order: entries and facts sort by score, highest first; ties keep profile order. Scores below `selection.min_entry_score` / `selection.min_fact_score` (config) are "weak matches" and are never selected.
  - `select()` limits: education is always kept (at most `selection.education_max_bullets` facts); experience and projects keep at most `selection.max_entries` per section. The best `selection.top_entries` entries (all sections together) may use `content.bullets_per_entry_max` facts; lower entries use `selection.lower_entry_bullets`. An entry with no fact above the minimum score is dropped.
  - `Selection` holds entries and chosen fact IDs with scores, in section and display order. It does not hold bullets: bullet text only exists after `rewrite` (T08). T09 builds the `FitPool` from the rewrite plus these scores.

### T08 — `rewrite` stage and privacy check
- **Blocked by:** T02, T05, T06, T07.
- **Read:** `specs/PIPELINE.md` (stage 3), `specs/GUARDRAILS.md` (5, 6, 7, 8), `specs/TESTS.md` (Privacy).
- **Slice:** from a `Selection` to cited bullets, optional summary and suggestions, validated and flagged.
- **Acceptance criteria:**
  - Output per bullet `{entry_id, fact_ids, text, bold_phrases}`; optional summary `{text, fact_ids}`; `suggestions[]` for unsourced ideas.
  - Prompt includes only selected facts, trimmed README text as evidence (user facts win on conflict), and parsed JD. XYZ shape, action verb first, no first person, JD keywords only where true; (F3) no metric clause when no number exists, never a placeholder.
  - A privacy assertion runs on every prompt and fails if any phone, email or link from the profile appears. Test proves it.
  - Bullets that fail validator check 1 are regenerated once; other flags are kept.
  - Runs `validate()` and returns the bullets with their flags.
  - Recorded-response tests include a case where the model invents a number: it is flagged `NOT_IN_SOURCE`, not silently kept.
- **Decisions (2026-12-04):**
  - `rewrite()` returns `RewriteResult(rewrite, report, notes)` so the bullets travel with their validator flags. `Rewrite` itself is unchanged.
  - The privacy assertion is `assert_no_contact(text, profile, stage)` in `app/profile.py`, called by `rank()` and `rewrite()` (including the retry prompt) right before each model call. It raises `PrivacyError` and nothing is sent. `parse_jd` has no profile, so it is not covered.
  - README text is scrubbed of any email or link before it is sent; the assertion is the backstop for the user's own details written inside a fact.
  - Bullet ids are `<entry_id>-b<n>`. A bullet may cite only facts that `select()` chose for its entry; anything else is rejected like an unknown fact.
  - Regeneration: one second call for the entries that lost a bullet (and for a rejected summary), with the reason in the prompt. Still rejected, it is dropped with a note. Skills are not rewritten (code builds them from the profile).

### T09 — Pipeline orchestrator, run log, 5 fixture JDs
- **Blocked by:** T04, T05, T07, T08.
- **Read:** `specs/PIPELINE.md` (diagram, Run log, Errors), `specs/TESTS.md` (Layout, Pipeline, Definition of done), `specs/PRODUCT.md`.
- **Slice:** `run_pipeline(jd_text, ...)` goes from pasted JD to a rendered, fitted `RunResult`, callable from a CLI for developers. No UI.
- **Acceptance criteria:**
  - Stages run in order, state passes as JSON, and each step reports progress through `on_step` (Reading job description, Selecting entries, Rewriting bullets, Rendering PDF). `cancel` stops between steps.
  - `output/runs/<timestamp>/` contains `jd.txt`, `parsed_jd.json`, `ranking.json`, `rewrite.json`, `validation.json`, `resume.html`, `resume.pdf`.
  - `fixtures/jds/` has at least 5 real JDs (backend, QA, full-stack, data, general IT). Recorded replies exist for all five.
  - For all five: PDF has 1 page and fill is 95 to 100% (or a run-level warning is present).
  - A stage failure keeps the JD text and raises a typed error with the failing stage.
  - Developer command, for example `python -m app.cli run <jd.txt>`, prints the PDF path and warnings.
- **Decisions (2026-12-04):**
  - Fit pool: one wide rewrite. `select(..., reserve=True)` adds `selection.reserve_entries` entries per section and lets every entry use the maximum facts; the normal selection is a subset. The page starts with the bullets that cite only starting facts, and `fit()` may add the rest.
  - `RunResult` is JSON-serialisable (no PDF bytes; `pdf_path`/`html_path` point into the run folder). `RunStore.load(run_id)` returns it from `run.json`, for T10's `ReviewSession.from_run`.
  - Skills are copied from the profile in its own order and are never filtered or reworded. The summary section is the rewrite's summary or omitted.
  - `jd.txt` is written before stage 1. Any stage failure raises `StageError(stage, ...)` with the JD attached; `PrivacyError` surfaces the same way. `cancel()` is asked before each of the four steps.
  - Fixture recordings use `fixtures/profile.sample.json` (fictional), never the user's `data/profile.json`.

### T10 — Review session: actions, undo, re-fit
- **Blocked by:** T04, T09.
- **Read:** `specs/REVIEW_UI.md` (Behavior, left pane), `specs/PIPELINE.md` (stage 5, Run log), `specs/TESTS.md` (UI: undo).
- **Slice:** `ReviewSession` holds the working resume for a run and applies user actions. No HTTP.
- **Acceptance criteria:**
  - `accept`, `edit(text)`, `swap(alternative)`, `remove` each change state, mark review status, and re-run `fit()`.
  - `swap` offers alternative bullets from the profile (unused facts), never from outside it. An edit is re-validated, so a number added by hand gets flagged.
  - When a change would overflow, the session reports what `fit()` removed to keep one page.
  - `undo` reverses any action, including the fit changes it caused; repeated undo walks back to the initial state.
  - `state()` returns the bullets with flags, provenance (`entry > fact` and fact text), original-vs-rewrite text for diffs, counts (bullets, flagged, accepted), section-order reasons, suggestions and run warnings.
  - Every action is appended to a decisions list.

### T11 — Export, confirmation data, `_DRAFT`, decisions log
- **Blocked by:** T10.
- **Read:** `specs/REVIEW_UI.md` (Flags do not block export, After export), `specs/TESTS.md` (UI), `specs/GUARDRAILS.md` (9).
- **Slice:** `ReviewSession.export(confirm)` writes the PDF and `decisions.json`.
- **Acceptance criteria:**
  - `export_check()` lists remaining danger flags and placeholders. `export(confirm=False)` refuses when any remain; `confirm=True` proceeds.
  - File name has `_DRAFT` when any unconfirmed bracketed number (`UNCONFIRMED_NUMBER`) or other placeholder text remains. Name pattern (changed by the user, 2026-12-05) is `<Name> - Resume[_DRAFT].pdf` from the profile name, never the company, safe for Windows file names.
  - Export is refused only when the page overflows.
  - PDF saved to `output/exports/<run id>/` (config `paths.exports_dir`; re-exporting the same run rewrites its own file); `decisions.json` written into the run folder; the return value has the file name.
  - Warnings-only flags never block export.

### T12 — Web API: runs, progress, cancel, review and preview endpoints
- **Blocked by:** T10, T11.
- **Read:** `specs/REVIEW_UI.md`, `specs/PIPELINE.md`, `specs/DESIGN.md` (States only).
- **Slice:** HTTP endpoints over the services. JSON and HTML-fragment responses only; no styling work.
- **Acceptance criteria:**
  - `POST /runs` starts a run in the background with the JD and optional target. `GET /runs/{id}/progress` reports the step; `POST /runs/{id}/cancel` stops it.
  - `GET /runs/{id}/review` returns session state. `POST /runs/{id}/bullets/{bid}/{action}` runs accept, edit, swap, remove. `POST /runs/{id}/undo` works.
  - `GET /runs/{id}/preview.png` (or `.pdf`) returns the latest render. Preview renders are debounced and serialized server-side, and the last good image is returned while a render is running.
  - `POST /runs/{id}/export` takes `confirm` and returns the file name or the confirmation list.
  - Routes hold no business logic. API tests use `TestClient` and recorded LLM.
  - App refuses to start on an invalid profile (calls T02).

### T13 — Design tokens and base UI shell
- **Blocked by:** T01. Reference images in `specs/reference/` (or the user's note in `state.md` that they are waived).
- **Read:** `specs/DESIGN.md` (all), `specs/REVIEW_UI.md`, `CLAUDE.md` rule 7, the reference images.
- **Slice:** the CSS token file, base layout (top bar, panes, divider) and component kit rendered on a single `/styleguide` page.
- **Acceptance criteria:**
  - All tokens in `DESIGN.md` exist as CSS variables with exact hex values. UI font stack is sans-serif; serif appears nowhere in the UI.
  - Components exist and show all states: Button (primary, secondary, danger-ghost, icon; hover, active, disabled, focus ring), TextArea and TextInput (label, helper, error), BulletRow, FlagChip and StatusChip (icon plus text), DiffText, PageFitMeter, SectionOrderNote, Toast, error banner.
  - Spacing scale, radii, button heights and 24 px minimum targets follow the spec.
  - Contrast check for every text pair recorded in the ticket notes (AA 4.5:1; controls 3:1).
  - Visible focus on every control. Light mode only.
  - Side-by-side comparison with the reference images is noted in `state.md`.

### T14 — Input screen UI
- **Blocked by:** T12, T13, reference images.
- **Read:** `specs/REVIEW_UI.md` (Screen 1), `specs/DESIGN.md` (Layout, Components 1, 2, 9), the reference images.
- **Slice:** the screen where the user pastes a JD, runs the pipeline, sees stepped progress and lands on the review screen.
- **Acceptance criteria:**
  - Centered 720 px column, JD textarea (16/24), optional "Target role / company" field, one primary **Tailor resume** button, Ctrl/Cmd+Enter submits.
  - Empty state: one sentence plus a short example.
  - Running state: stepped checklist (Reading job description, Selecting entries, Rewriting bullets, Rendering PDF) and a working **Cancel**; no bare spinner.
  - Success navigates to the review screen for that run.
  - Matches the reference image and `DESIGN.md`.

### T15 — Review screen: layout and bullet list (read-only)
- **Blocked by:** T12, T13, reference images.
- **Read:** `specs/REVIEW_UI.md` (Screen 2, left pane), `specs/DESIGN.md` (Layout, Components 3 to 5, 8), the reference images.
- **Slice:** two-pane review screen showing the real run data in the left pane.
- **Acceptance criteria:**
  - 48 px top bar (title, role and company, Re-run, Undo, Export PDF as placeholders). Left pane about 55%, right about 45%, draggable divider, independent left scroll.
  - Summary bar with bullet, flagged and accepted counts and an All / Flagged / Unreviewed filter that works.
  - Collapsible "Why this section order?" panel with the AI reasons and the Summary include or skip reason.
  - Bullets grouped by section and entry in resume order. Each row shows text, provenance chip (click shows source fact text), inline flag chips (icon plus text), and a "Show changes" word-level diff.
  - Flagged rows have the 3 px `warning.icon` left border and tint; danger flags use danger colors.
  - Suggestions panel and run-level warnings area are present.
  - Matches the reference image at 1280 px wide.

### T16 — Review screen: bullet actions, undo, keyboard
- **Blocked by:** T15.
- **Read:** `specs/REVIEW_UI.md` (Behavior, Keyboard), `specs/DESIGN.md` (Components 1, 3, 10; Accessibility), `specs/TESTS.md` (UI).
- **Slice:** Accept, Edit (inline), Swap (picker), Remove and Undo wired to the API.
- **Acceptance criteria:**
  - Each action updates the row and counts without a full page reload; Edit is inline with save and cancel; Swap shows alternatives from the profile.
  - A message says what was removed when a change forced the fit loop to drop content.
  - Undo button and Ctrl/Cmd+Z reverse the last action, including every action in sequence.
  - J/K, A, E, S, R, D work only when the list has focus, and a setting turns them off. Shortcut hints are shown in the bottom bar (monospace).
  - Focused rows are never hidden behind sticky bars (scroll margin). Every icon button has an accessible label.

### T17 — Review screen: PDF preview pane and page-fit meter
- **Blocked by:** T15.
- **Read:** `specs/REVIEW_UI.md` (right pane), `specs/DESIGN.md` (Components 6, 7; Layout), the reference images.
- **Slice:** the live preview with zoom, page count and fit meter, updating after every action.
- **Acceptance criteria:**
  - Preview on the `bg.subtle` backdrop with soft shadow; zoom Fit and 100%; page count shown.
  - PageFitMeter is a themed `role="meter"` bar (DESIGN.md; a native `<meter>` ignores the palette) with number and text always shown: below 85% neutral "Room for more", 85 to 100% success "Fits on one page", over 100% danger "Overflows".
  - Re-render after each action is debounced and serialized; the last good image stays visible under a "Rendering…" overlay.
  - Hidden text version of the resume for screen readers.
  - Moved to T17b (decision 2026-12-06): hovering or selecting a bullet highlights it in the preview, clicking in the preview selects the bullet, unconfirmed bracketed numbers (like `[15]`) are highlighted.
  - Matches the reference image.

### T17b — Preview highlights (follow-up to T17)
- **Blocked by:** T17.
- **Why:** the backend serves only a PDF, which cannot report clicks or highlight one bullet.
- **Slice:** a preview HTML endpoint with per-bullet ids (backend), then hover/select highlight, click-to-select and `[15]` highlight in the preview (frontend).
- **Acceptance criteria:** hovering or selecting a bullet highlights it in the preview; clicking in the preview selects the bullet; unconfirmed bracketed numbers are highlighted in the preview only, never in the exported PDF; layout-fit-verifier passes if render code changes.

### T18 — Review screen: export flow, confirmation, toast
- **Blocked by:** T16, T17.
- **Read:** `specs/REVIEW_UI.md` (Flags do not block export, After export), `specs/DESIGN.md` (Components 1, 10), `specs/TESTS.md` (UI).
- **Slice:** Export PDF button through confirmation to success toast.
- **Acceptance criteria:**
  - Export button (40 px) is primary and disabled only while the page overflows.
  - With danger flags or placeholders remaining, a confirmation lists them with "Go back" and "Export anyway". With none, export runs directly.
  - Success toast shows the file name, for example "Exported Jane Doe - Resume.pdf"; a `_DRAFT` name appears when a placeholder remains.
  - Keyboard accessible dialog with focus trap and Escape to cancel.

### T19 — Error handling and timeouts (backend)
- **Blocked by:** T12.
- **Read:** `specs/PIPELINE.md` (Errors), `specs/TESTS.md` (Pipeline), `specs/MILESTONES.md` (Day 11 to 12).
- **Slice:** every failure path returns a typed, user-readable error and loses no input.
- **Acceptance criteria:**
  - Gemini timeout and rate limit: retry with backoff (max 2), then a typed error with a message that says what failed and what to do. The JD text is returned with the error.
  - Playwright failure, invalid profile and cancel are covered with typed errors. No stack traces in responses.
  - A run that fails keeps its partial run log.
  - Tests simulate each failure with the recorded LLM and fakes.
  - Total time for a recorded run is far under the 60 s goal; a live-run timing note is written in `state.md`.

### T20 — Error, empty and loading states (frontend)
- **Blocked by:** T14, T18, T19.
- **Read:** `specs/DESIGN.md` (Components 9, 10; Accessibility), `specs/REVIEW_UI.md` (Screen 1 error), the reference images.
- **Slice:** all error, empty and loading states shown from the real backend errors.
- **Acceptance criteria:**
  - Inline banner on `danger.bg` states what failed and what to do; the JD textarea keeps the user's text.
  - Review screen handles: no bullets, all flagged, overflow, run-level warnings (`WEAK_COVERAGE`, fill below target).
  - Every status uses icon plus text, never color alone.
  - Keyboard-only pass of both screens works, with visible focus throughout.

### T21 — Full test pass, manual check, doc update
- **Blocked by:** all earlier tickets.
- **Read:** `specs/TESTS.md` (all, Definition of done), `specs/PRODUCT.md` (Success), `specs/MILESTONES.md` (Day 11 to 14).
- **Slice:** prove v0 is done.
- **Acceptance criteria:**
  - Every automated check in `TESTS.md` passes (`pytest`, `ruff`).
  - Manual check for each of the 5 fixture JDs: PDF matches the JD, nothing invented, format correct, page looks full. Results are recorded in `state.md`.
  - Pasting a JD to an exported PDF takes under 60 seconds on a live run.
  - No fabricated claims across the 5 JDs; every missing metric is flagged.
  - `CLAUDE.md` and specs updated if anything changed. The user signs off.

## Suggested order and parallel work
T01 first. After it: T02, T03, T06 can run in parallel (different modules). T13 can run in parallel with backend tickets once images are available. Keep to the order in `state.md` when in doubt.

---

## Quality-fix tickets (F1 to F8)

Added 2026-12-04 after the first real resumes showed quality problems. Rules are in `specs/GUARDRAILS.md` and `specs/PIPELINE.md` (updated the same day). Work one at a time in order; each is backend-only and blocked by the one before it unless noted. All tests use recorded replies; re-record only with the user's OK (prompt changes change recording hashes).

### F1 — Experience section is always included
- **Blocked by:** none (T09 DONE).
- **Read:** `specs/GUARDRAILS.md` (3), `specs/PIPELINE.md` (stage 2, stage 5), `app/pipeline/rank.py`, `orchestrator.py`, `render.py`, `templates/resume.html`.
- **Slice:** find why Experience is missing (not loaded, not ranked, dropped by `select`/fit, or not rendered), reproduce it with a failing test first, then fix the root cause. Add required-section minimums to selection and fit.
- **Acceptance criteria:**
  - A failing test reproduces the missing Experience before the fix; the root cause is written in `state.md`.
  - Profile with any experience entries: resume has an "Experience" section with at least 1 entry and 2 bullets. Education at least 1 entry; Projects at least 2.
  - Relevance changes order and bullet count only. Overflow trims Projects bullets first and never removes a required section or goes below the minimums.
  - Test: sample profile with every JD in `fixtures/jds/` (including `aiml_qima.txt`) has an Experience section.
  - One page, fill rule unchanged. pytest and ruff pass.

### F2 — Summary may only say what the page supports
- **Blocked by:** F1.
- **Read:** `specs/GUARDRAILS.md` (7, 8, 9), `specs/PIPELINE.md` (stage 3, 4), `rewrite.py`, `validate.py`, `orchestrator.py`.
- **Slice:** summary becomes a separate last call that sees only the final on-page content; validator gets the on-page support check.
- **Acceptance criteria:**
  - Summary is generated after the fit loop from the final content only; if the page changes, it is re-checked.
  - Terms in the summary found nowhere on the page or in the profile (for example "mobile", "vector databases") get `NOT_IN_SOURCE`, are rejected and regenerated once.
  - Max 2 lines; "expertise", "expert", "proven", "passionate" rejected. Tests for each rule.
  - Privacy check still runs before the call. Truthfulness and privacy auditors run.

### F3 — Natural bullet wording and number honesty
- **Blocked by:** F2.
- **Read:** `specs/GUARDRAILS.md` (5, 8, 9), `specs/PIPELINE.md` (stage 3, 4), `rewrite.py`, `validate.py`, `render.py` (placeholder highlight), `config.yaml` (`validation:`).
- **Slice:** prompt, validator and renderer changes for wording, metrics and verbs.
- **Acceptance criteria:**
  - Validator flags "as measured by" and "by doing" as `BAD_FORMAT`; banned verbs (Executed, Utilized, Leveraged, Responsible for) flagged; same opening verb more than twice across the resume flagged `DUPLICATE_VERB`. Word lists live in config.
  - Facts with no real metric give a bullet with no metric clause and `NO_METRIC`; `[ADD METRIC]` never appears in resume text or the PDF. Descriptive-only results are not written as measurements.
  - Bracketed numbers in facts (for example `[15]`) give `UNCONFIRMED_NUMBER` (danger). Export data reports them so T11 can require confirmation and add `_DRAFT`. A test asserts no placeholder text in rendered output unless flagged.
  - Prompt includes the target-style example. Tests with recorded or fake replies for each rule.

### F4 — Tailor the Skills section
- **Blocked by:** F1.
- **Read:** `specs/GUARDRAILS.md` (6), `specs/PIPELINE.md` (stage 2), `orchestrator.py` (skills building), `rank.py`.
- **Slice:** order skill categories and items by JD relevance in code, using only profile skills.
- **Acceptance criteria:**
  - Categories and items inside them are ordered by relevance to the parsed JD; items dropped only when space is needed, lowest relevance first.
  - Skill names are never changed; nothing outside the profile appears.
  - Test: two different fixture JDs give different Skills orderings. One page.

### F5 — Coverage-based bullet selection
- **Blocked by:** F1, F3.
- **Read:** `specs/PIPELINE.md` (stage 2, run log), `rank.py` (`select`), `orchestrator.py`, `config.yaml` (`selection:`, `coverage:`).
- **Slice:** replace top-N by score with greedy coverage selection and a coverage report.
- **Acceptance criteria:**
  - Each pick maximises newly covered high-weight JD requirements, minus a repeat-skill penalty, plus a small bonus for facts with a real metric. Weights live in config.
  - `coverage.json` in the run log lists each requirement, its covering bullets, and uncovered requirements; uncovered ones show as a run-level note and are never filled with invented content.
  - Test with the QIMA AI JD: JobPilot ranks first; if Countdown is chosen, at least one of its bullets covers optimization or constraint solving.
  - Required-section minimums from F1 still hold.

### F6 — Dates and tech line
- **Blocked by:** F1.
- **Read:** `specs/GUARDRAILS.md` (4), `render.py`, `templates/resume.html`, `orchestrator.py`.
- **Slice:** same-month dates collapse; project tech line is JD-ordered and trimmed of generic items.
- **Acceptance criteria:**
  - Start and end in the same month render one date ("Oct. 2026").
  - Tech line ordered by JD relevance; generic items (HTML and similar, list in config) left out unless the JD names them; only tech from the entry.
  - Tests for both. One page.

### F7 — Project status
- **Blocked by:** F6.
- **Read:** `specs/profile.schema.json`, `specs/GUARDRAILS.md` (4), `app/models.py`, `app/profile.py`, `render.py`.
- **Slice:** optional `status` on projects ("active", "paused", "complete").
- **Acceptance criteria:**
  - Schema, `Project` model, loader and renderer updated; a missing status behaves as today.
  - `paused` never prints "Present" (it shows the start date only, or the end date when one is set); tests cover each status.
  - The user's `data/profile.json` is NOT edited; the exact edits for the user are listed in the final message.

### F8 — Regression suite
- **Blocked by:** F1 to F7.
- **Read:** `specs/TESTS.md`, all F tickets above, `fixtures/jds/aiml_qima.txt` (already present).
- **Slice:** one end-to-end regression test file over all fixture JDs.
- **Acceptance criteria:**
  - For each fixture JD (QIMA included): Experience present; no "as measured by"; no placeholder text in rendered output; summary claims supported; skills reordered between at least two JDs; exactly one page; fill 95 to 100% (or the existing `UNDER_FILLED` warning when the sample profile is too small, stated explicitly).
  - `specs/TESTS.md` updated to list the new checks. pytest and ruff pass.

## G-series: understand the job by meaning (user request 2026-12-05)

Problem seen on the QIMA AI/ML internship: the PDF printed `**100+**` with literal asterisks, and the bullets chosen were JobPilot's API guards, answer rules and profile chunks instead of its LLM guardrails and model evaluation facts. The tool matched words, not meaning. G1 to G7 fix that. Do them in order, one at a time; each ticket ends with tests, a commit, and the final report from `CLAUDE.md`. `ENGINEERING.md` does not exist; `CLAUDE.md` and `state.md` are the rules.

### G1 — Bold prints as real bold, never asterisks
- **Read:** `render.py` (`_bullet_html`), `rewrite.py` (prompt example), `specs/GUARDRAILS.md`.
- **Cause:** the rewrite prompt's example bullet contains `**...**`; the model copies the asterisks into `text`, and the renderer prints them.
- **Acceptance criteria:** `**x**` in bullet text is turned into bold `x` by the renderer and by the rewrite stage (the phrase becomes a `bold_phrases` entry); the prompt example has no asterisks and says text is plain. No `*` appears in the rendered PDF text. Test extracts PDF text and fails on any `*`.

### G2 — Parse the JD by meaning
- **Blocked by:** G1.
- **Read:** `specs/PIPELINE.md` (stage 1), `parse_jd.py`, `models.py` (`ParsedJD`).
- **Acceptance criteria:** `parse_jd` also returns `role_type` (`ai_ml`, `software_engineering`, `qa`, `data`, `other`) and `requirements`: each with `text`, `kind` (required or preferred), `category` (for example ML/LLM, backend, QA, communication), `weight` (1 to 3) and `related_concepts` (what a recruiter accepts as evidence; "LLM guardrails" also output validation, PII scrubbing, grounding, human-in-the-loop review). The old fields stay. New fields have defaults so old data still loads. Expanded concepts are for matching and ranking only: they are never resume text and no code path writes them into a bullet or the summary (test). Re-record parse_jd replies.

### G3 — Judge facts against concepts
- **Blocked by:** G2.
- **Read:** `specs/PIPELINE.md` (stage 2), `rank.py`, `coverage.py`, `models.py`.
- **Acceptance criteria:** the rank prompt judges each fact against each requirement and its related concepts by meaning, giving a score 0 to 3 and a one-line reason per match (`evidence`); also an `impact` class per fact (`scale`, `outcome`, `reliability`, `other`). Code validates ids and clamps scores. `coverage.json` lists the evidence (fact, score, reason) per requirement. Facts scored 2 or more count as covering. Existing coverage and WEAK_COVERAGE behavior stays. Re-record rank replies.

### G4 — Relevance-first selection with role emphasis
- **Blocked by:** G3.
- **Read:** `rank.py` (`select`), `coverage.py` (`pick_order`), `config.yaml`.
- **Acceptance criteria:** relevance (weighted evidence score) decides first; a real metric only breaks ties. For an AI/ML job, JobPilot's LLM guardrails and evaluation facts outrank dashboard and UI facts. An entry with no direct match gets its highest-impact facts, ordered scale, then outcome, then security or reliability. `role_type` selects an emphasis text (in config) given to the rank and rewrite prompts. Weights live in config.

### G5 — JD-named language first
- **Blocked by:** G1.
- **Read:** `skills.py`, `orchestrator.py`, `config.yaml`.
- **Acceptance criteria:** a programming language the JD names is first in the Languages line and first in each project's tech line where the project uses it, ahead of other items; among several named languages the JD's own order decides. The language list is in config. Only profile items appear.

### G6 — One clear sentence, honest verb
- **Blocked by:** G1.
- **Read:** `specs/GUARDRAILS.md` (5), `rewrite.py`, `validate.py`, `config.yaml` (`validation:`).
- **Acceptance criteria:** the prompt asks for one clear sentence with the verb matching the real action. Validator flags `BAD_FORMAT` for a bullet with more than one sentence, or more commas or "and"s than config allows (run-ons), and for an opening verb whose required evidence word is missing from the cited facts (for example "Audited" without audit in the facts; "Tested" is the fix). The verb map lives in config.

### G7 — Regression fixtures for three job types
- **Blocked by:** G1 to G6.
- **Read:** `specs/TESTS.md`, `tests/test_regression.py` (F8), `fixtures/`.
- **Acceptance criteria:** fixtures for AI/ML (QIMA), software engineering, and a new fictional QA/operations JD. Tests assert: no `*` in output; for the AI job at least 2 selected bullets map to LLM, guardrails or evaluation concepts and the guardrails fact is selected; the JD language is first where required; every bullet cites facts; one page and fill at least 95% (or the explicit `UNDER_FILLED` warning for the small sample profile). `specs/TESTS.md` updated.
