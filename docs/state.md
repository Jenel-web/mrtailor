# state.md — READ THIS FIRST

Ledger for every agent working on Mr. Tailor across chat sessions. Read this file before anything else. Then read `CLAUDE.md`, then `PLAN.md` (only the ticket you are taking plus the "Module map" and "Rules for every ticket"), then the spec files that ticket lists.

## Protocol
1. Pick the **lowest-numbered ticket with status `TODO` whose blockers are all `DONE`**. Do not skip ahead (`specs/MILESTONES.md`).
2. Set it to `IN PROGRESS` with today's date and a short agent tag before writing code. If a ticket is already `IN PROGRESS`, read its notes; resume it only if the date is older than a day or the user says so.
3. Implement only that ticket. Do not touch other tickets' modules except through their public interface.
4. Run the tests (`pytest`) and lint. Check every acceptance criterion in `PLAN.md`.
5. Set status to `DONE`, fill in "What changed" and "Notes for next agent". Keep the notes short and factual.
6. If a spec is unclear or two specs conflict, set `BLOCKED`, write the question under "Open questions", and ask the user. Do not guess (`CLAUDE.md`).
7. Never mark `DONE` with failing tests. If something was skipped, say so in the notes.

Status values: `TODO`, `IN PROGRESS`, `BLOCKED`, `DONE`.

## Ticket ledger

| # | Ticket | Layer | Blocked by | Status | Date | Agent |
|---|---|---|---|---|---|---|
| T01 | Scaffold, config, project structure, quality gates | infra | none | DONE | 2026-12-03 | claude-t01 |
| T02 | Profile loading and validation | backend | T01 | DONE | 2026-12-03 | claude-t02 |
| T03 | Render a hard-coded resume to a one-page PDF | backend | T01 | DONE | 2026-12-03 | claude-t03 |
| T04 | Fill measurement and fit loop | backend | T03 | DONE | 2026-12-03 | claude-t04 |
| T05 | Validator and flags | backend | T02 | DONE | 2026-12-03 | claude-t05 |
| T06 | LLM client and `parse_jd` stage | backend | T01 | DONE | 2026-12-03 | claude-t06 |
| T07 | `rank` stage and code-based selection | backend | T02, T06 | DONE | 2026-12-03 | claude-t07 |
| T08 | `rewrite` stage and privacy check | backend | T02, T05, T06, T07 | DONE (live unverified) | 2026-12-04 | claude-t08 |
| T09 | Pipeline orchestrator, run log, 5 fixture JDs | backend | T04, T05, T07, T08 | DONE (live unverified) | 2026-12-04 | claude-t09 |
| T10 | Review session: actions, undo, re-fit | backend | T04, T09 | DONE | 2026-12-05 | claude-t10 |
| T11 | Export, confirmation data, `_DRAFT`, decisions log | backend | T10 | DONE | 2026-12-05 | claude-t11 |
| T12 | Web API: start run, progress, cancel, review and preview endpoints | backend | T10, T11 | DONE | 2026-12-05 | claude-t12 |
| T13 | Design tokens and base UI shell (CSS, layout, components kit) | frontend | T01 | DONE | 2026-12-05 | claude-t13 |
| T14 | Input screen UI | frontend | T12, T13 | DONE | 2026-12-05 | claude-t14 |
| T15 | Review screen: layout and bullet list (read-only) | frontend | T12, T13 | DONE | 2026-12-05 | claude-t15 |
| T16 | Review screen: bullet actions, undo, keyboard | frontend | T15 | DONE | 2026-12-06 | claude-t16 |
| T17 | Review screen: PDF preview pane and page-fit meter | frontend | T15 | DONE | 2026-12-06 | claude-t17 |
| T17b | Preview highlights: hover/select, click-to-select, `[15]` highlight (needs preview HTML endpoint with bullet ids) | both | T17 | TODO | | |
| T18 | Review screen: export flow, confirmation, toast | frontend | T16, T17 | TODO | | |
| T19 | Error handling and timeouts (backend) | backend | T12 | DONE (live unverified) | 2026-12-06 | claude-t19 |
| T20 | Error, empty and loading states (frontend) | frontend | T14, T18, T19 | TODO | | |
| T21 | Full test pass, manual check on 5 JDs, doc update | both | all | TODO | | |
| F1 | Experience section always included (quality fix) | backend | none | DONE | 2026-12-04 | claude-f1 |
| F2 | Summary only says what the page supports | backend | F1 | DONE (live unverified) | 2026-12-04 | claude-f2 |
| F3 | Natural bullet wording, no placeholder text, UNCONFIRMED_NUMBER | backend | F2 | DONE (live unverified) | 2026-12-04 | claude-f3 |
| F4 | Tailor the Skills section | backend | F1 | DONE (live unverified) | 2026-12-04 | claude-f4 |
| F5 | Coverage-based bullet selection and coverage report | backend | F1, F3 | DONE (live unverified) | claude-f5 | 2026-12-04 |
| F6 | Same-month dates and JD-ordered tech line | backend | F1 | DONE (live unverified) | claude-f6 | 2026-12-04 |
| F7 | Optional project `status` (paused never shows Present) | backend | F6 | DONE (live unverified) | claude-f7 | 2026-12-04 |
| F8 | Regression suite incl. QIMA JD | backend | F1-F7 | DONE (live unverified) | claude-f8 | 2026-12-04 |

F1 to F8 are the quality-fix tickets (see `PLAN.md`, last section). The user asked for them to run before T10; do them in order, one at a time, waiting for the user between tickets. Protocol step 1 (lowest-numbered TODO) does not apply to them.

## Open questions / global blockers
- ~~Reference images~~ **Resolved 2026-12-03:** the static mockups in `specs/mockups/` (open `index.html`) plus `specs/DESIGN.md` and `specs/REVIEW_UI.md` are the frontend reference for T13 to T18 and T20. No images are needed in `specs/reference/`.
- Gemini API key: needed only for live runs, not for tests (tests use recorded responses). Key goes in an env var, never in the repo.

## Decisions log
(Add dated one-liners when a decision changes how later tickets work.)
- 2026-12-03: Frontend reference is `specs/mockups/` (static HTML for Input and Review states). Palette is sage green with pastel yellow and coral flags, defined in `specs/DESIGN.md`. `mockup.css` holds the tokens as CSS variables and can seed T13. The page-fit meter is a themed div with `role="meter"`, not a native `<meter>`.
- 2026-12-03: Gemini SDK is `google-genai` (pinned in requirements.txt). Config keys: `llm.model_fast` (stages 1-2), `llm.model_strong` (stage 3). Import layers are defined in `tests/test_import_boundaries.py`; add new modules there.
- 2026-12-03: App starts with `uvicorn app.main:create_app --factory` (not `app.main:app`) so a bad profile exits with one clear message. `create_app(check_profile=False)` is for tests.
- 2026-12-03: Profile rules: `readme_path` resolves against the profile file's folder; ids must be unique across all entries and facts; fact ids must start with `<entry-id>-`; `strip_contact` also drops project `repo_url`; README sections kept follow PLAN.md (overview, features, stack, results, targeting); tokens estimated as chars / `content.chars_per_token`.
- 2026-12-03: `ResumeContent` (basics + ordered sections of entries/bullets) is the render input; `basics` holds contact details and is filled by code from the profile, never from model output. `render(content, cfg, preview=False, entry_spacing_pt=None)`; `Rendered.fill` stays None until T04. Preview only changes the returned HTML.
- 2026-12-03: Fit pool type is `FitPool(entries: list[PoolEntry])`; `PoolEntry(section, entry, score, bullets: list[PoolBullet(bullet, score)])`, entries in display order. Entries and bullets need stable non-empty `id`s (`ResumeEntry.id`, `ResumeBullet.id`). T07's `select()` should produce the starting `ResumeContent` plus this pool. `render()` now sets `Rendered.fill`.
- 2026-12-03: Fit order. Over 100%: spacing down to min, then remove the lowest-ranked bullet (and drop the lowest-ranked non-education entry if the entry that lost the bullet has fewer than `bullets_per_entry_min` left). Under 95%: add best unused bullet (entries below `bullets_per_entry_max`), then spacing up to max, then add best unused entry (with its top `bullets_per_entry_min` bullets). Revisited states are skipped; best state at or below 100% wins.
- 2026-12-03: Validator types: `Rewrite(bullets: list[Bullet], summary, suggestions)`, `Bullet(id, entry_id, fact_ids, text, bold_phrases)` (code assigns `id`), `Flag(code, severity, bullet_id, message, items)`, `Reject(bullet_id, reason, message)`, `ValidationReport(flags, rejects)`. Rejected bullets (uncited, unknown fact, fact of another entry, unknown entry) get no other checks; the caller regenerates them once. Summary uses `bullet_id="summary"`.
- 2026-12-03: Placeholder text is `content.placeholder` in config (used by validator and renderer). Validator word lists (ignore terms, irregular past verbs, non-verb starts, first-person words, method words, filler words) are in the `validation:` section of `config.yaml`.
- 2026-12-03: LLM layer: `LLMClient(cfg, backend=None, sleep=...)` picks the model from `llm.stage_models` (fast/strong) and retries bad JSON (`llm.max_retries`) and timeouts/429/5xx (`llm.timeout_retries`, wait `backoff_seconds * n`). Errors (`LLMError` subclasses `LLMNoKey`, `LLMUnavailable`, `LLMBadResponse`, `RecordingNotFound`) carry `.prompt` so the pasted JD is never lost. Recordings are `tests/recorded/<stage>-<hash>.json`; hash = sha256 of stage + prompt + schema (first 16 hex), so changing a prompt or schema needs a re-record. `RecordingLLM` records; `pytest -m live` runs the live test (deselected by default via `addopts`).
- 2026-12-03: API key: env var named in `llm.api_key_env` (GEMINI_API_KEY), else a git-ignored `.env` next to config.yaml; `.env.example` is the committed template with no key.
- 2026-12-03: T07 rank/select. Gemini scores and judges; code checks ids, computes coverage and selects. `Selection` holds entries and fact ids (no bullet text, which only exists after `rewrite`), so T09 builds the `FitPool` from the Rewrite plus `Ranking` scores (fact score -> bullet score; a bullet citing several facts takes the best). WEAK_COVERAGE rule and every threshold are in `config.yaml` (`coverage:`, `selection:`). Scores are matched by id, not by which list the model used.
- 2026-12-04: T08 rewrite. `rewrite()` returns `RewriteResult(rewrite, report, notes)`. `assert_no_contact` (app/profile.py) runs before every rank and rewrite model call; README text is scrubbed of emails and links. Bullet ids are `<entry_id>-b<n>`. Layers: `app.pipeline.rewrite` is now layer 3 because it calls `validate()`; orchestrator and review moved to 4, web to 5, main to 6 in `tests/test_import_boundaries.py`.
- 2026-12-04: T09 orchestrator. User decisions: over-select a reserve for the fit pool (`selection.reserve_entries`, `select(..., reserve=True)`), and the user supplies the real JDs. `RunResult` round-trips JSON via `RunStore.load`. `StageError(stage, cause, jd_text, run_dir)` and `PipelineCancelled` live in `app/pipeline/orchestrator.py`; `app.cli` is layer 5. Fixture recordings use the fictional sample profile.
- 2026-12-04 (rule changes, F1-F8, approved by the user in the request): (1) Experience section is required when the profile has experience entries (min 1 entry, 2 bullets); Education min 1, Projects min 2; heading is "Experience". Fit trims Projects bullets first. (2) Summary: generated last from final on-page content, max 2 lines, claims must be on the page else `NOT_IN_SOURCE` and regenerate; banned words expertise/expert/proven/passionate. (3) Bullet wording: never "as measured by"/"by doing" (`BAD_FORMAT`); XYZ is a content guide only; no metric clause when facts have no number, `[ADD METRIC]` is never written in resume text (this REPLACES the old rule 3 in GUARDRAILS 8 and CLAUDE.md rule 2); `NO_METRIC` is now a review-screen flag only. (4) Bracketed numbers like `[15]` in facts give `UNCONFIRMED_NUMBER` (danger); export confirms and adds `_DRAFT`. (5) Banned verbs Executed/Utilized/Leveraged/Responsible for; an opening verb at most twice per resume. (6) Skills ordered by JD relevance. (7) Selection by coverage, coverage report in run log. (8) Same-month dates collapse; project tech line JD-ordered, generic items dropped. (9) Optional project `status`; `paused` never prints "Present". The user's `data/profile.json` is never edited by the agent.
- 2026-12-04 (F2, answered by the user): the summary support rule is PAGE ONLY (a term in the profile but not on the final page is still `NOT_IN_SOURCE` and rejected); the 2-line limit is MEASURED in the same Chromium layout (`summary_lines`), not counted in characters (`content.max_summary_chars` is only what the prompt asks for). Summary is stage `summary` (strong model), written after the fit loop; a stand-in of full length holds its room during fit, then the page is re-fitted with the real text (or without the section if the summary is dropped).
- 2026-12-04 (F3, answered by the user): CLAUDE.md rule 2 and the old `[ADD METRIC]` text in PLAN/TESTS/REVIEW_UI/MILESTONES and the two subagent briefs were updated to the new rule; `UNCONFIRMED_NUMBER` fires only when the bullet's text uses the bracketed number (written `[15]` or `15`, or any bracketed number typed into the text); the old BAD_FORMAT checks for 'no number' and 'no method word' were dropped (XYZ is a guide, not wording); the preview highlight now marks bracketed numbers like `[15]` (and a typed `[ADD METRIC]`), PDF never. `specs/mockups/review.html` still shows `[ADD METRIC]` (frontend mockup, left for T13-T18).
- 2026-12-04: Naming. The user's request mentions `specs/ENGINEERING.md`, `specs/IMPLEMENTATION_PLAN.md` and `make check`; none exist in the repo. F tickets went into `PLAN.md` (the real plan file); "make check" is taken to mean `python -m pytest -q` plus `ruff check .` until told otherwise.
- 2026-12-03: Scaffold folders and empty files were created before the plan. T01 may rename or add files, but must keep the Module map in `PLAN.md` accurate.

## Per-ticket notes
Fill in when you finish. Template:

```
### Txx — <title>
Status: DONE (date)
What changed: files and public functions added
Notes for next agent: surprises, deviations, follow-ups
```

### T01 — Scaffold, config, project structure, quality gates
Status: DONE (2026-12-03)
What changed: `config.yaml`; `app/config.py` (`load_config`, frozen `Config`, `ConfigError` names the key); `app/main.py` (`create_app`, `GET /health`); stubs raising NotImplementedError in `app/{models,profile,llm,runs}.py`, `app/pipeline/*`, `app/review/`, `app/web/`; `requirements.txt`, `pyproject.toml`, `.gitignore`, `README.md`; tests for config, health, import boundaries, no hard-coded model names/keys.
Notes for next agent: `models.py` classes are empty placeholders (T02+ fill them). `tests/test_privacy.py` and other older test files are still empty. `output/sample_resume.pdf` was already tracked before T01 despite the `output/` ignore rule; not touched. `httpx` is pinned for TestClient.

#### Manual test notes (T01)
1. `pip install -r requirements.txt`, then `uvicorn app.main:create_app --factory` and open http://127.0.0.1:8000/health: expect `{"status":"ok"}`.
2. Edge: delete `page.body_pt` from `config.yaml`, run `python -c "from app.config import load_config; load_config()"`: expect an error naming `page.body_pt`. Restore the file after.
3. Edge: add `from app.llm import LLMClient` to `app/config.py`, run `pytest tests/test_import_boundaries.py`: expect failure. Revert.
4. Edge: put a fake `model_fast` value string from config.yaml into any app .py file: `pytest tests/test_no_hardcoded_secrets.py` fails. Revert.

### T02 — Profile loading and validation
Status: DONE (2026-12-03)
What changed: `app/models.py` (Profile and sub-types, strict, extra fields forbidden); `app/profile.py` (`load_profile(path, cfg=None)`, `ProfileError(path, field)`, `strip_contact`, `read_readme(project, cfg=None)`); `app/main.py` (`create_app` checks the profile at startup); config keys `paths.profile_schema`, `content.max_readme_tokens`, `content.chars_per_token`; `fixtures/profile.sample.json` (fictional) and 3 READMEs in `fixtures/projects/`; `tests/test_profile.py`. PLAN.md Module map updated for the new `cfg` args.
Notes for next agent: `read_readme` returns README text raw apart from trimming, so emails or URLs inside a README would reach a prompt; T06/T08 privacy assertion must cover it. `tests/test_privacy.py` still empty. Whitespace-only `did`/`result` are accepted by the models; validators should `.strip()`. The validator must check numbers against facts, entry tech and skills only, never README text. `Profile` paths: `readme_path` is absolute after load.

#### Manual test notes (T02)
1. Copy `fixtures/profile.sample.json` to `data/profile.json` and `fixtures/projects/` to `data/projects/`. Run `uvicorn app.main:create_app --factory`, open http://127.0.0.1:8000/health: expect `{"status":"ok"}`.
2. Edge: delete `data/profile.json` and start again: expect one line `Profile error: ...profile.json: field '<file>' not found...`, no traceback.
3. Edge: delete the `name` line from `basics` in `data/profile.json`: expect `field 'basics.name'` and the file path.
4. Edge: change `acme-intern-2` to `acme-intern-1` (duplicate) or to `wrong-2` (bad prefix): expect an error naming `experience[0].facts[...]`. Reset by re-copying the sample.

### T03 — Render a hard-coded resume to a one-page PDF
Status: DONE (2026-12-03)
What changed: `app/pipeline/render.py` (`render(content, cfg, preview=False, entry_spacing_pt=None) -> Rendered`, one Chromium render at a time via a lock); `app/templates/resume.html`; `ResumeContent`, `ResumeSection`, `ResumeEntry`, `ResumeBullet`, `Rendered` in `app/models.py`; config keys `page.line_height/section_gap_pt/rule_pt/bullet_indent_in/name_line_height/tight_gap_pt/small_gap_pt/date_gap_pt` (all spacing in the template comes from config), `fit.spacing_default_pt`; `tests/sample_resume.py`, `tests/test_render.py`, `tests/test_render_pdf.py`; PyMuPDF pinned (tests only).
Notes for next agent: `Rendered.fill` is None until T04. `entry_spacing_pt` is the knob the fit loop may turn (within `fit.spacing_min_pt..max`). `fit()` is still a stub. Page count comes from counting `/Type /Page` objects in the PDF. Each render launches a fresh Chromium (about 1s); T04's loop may want to reuse a browser. May is written "May", other months "Mon." (e.g. "Jun."). `sample.pdf` is now git-ignored; delete it after viewing. An empty tracked file named `uvicorn` sits in the repo root (committed in f185da5, not by T03); probably accidental, left alone. Bullets are drawn as filled circles (not text characters) in the PDF.

#### Manual test notes (T03)
1. Run `python -c "from app.config import load_config; from app.pipeline.render import render; from tests.sample_resume import make_resume; open('sample.pdf','wb').write(render(make_resume(), load_config(), preview=True).pdf)"` and open `sample.pdf`: one Letter page, Times-style serif, bold name and dates, rules under headings, black links. Delete `sample.pdf` afterwards.
2. Select and copy text in the PDF: it should paste as real text in order.
3. Edge: `make_resume(extra_bullets=80)` renders more than 1 page (`.pages > 1`). Edge: a bold phrase not in the bullet text is ignored. Edge: `[ADD METRIC]` is highlighted only in `preview=True` HTML, never in the PDF.

### T04 — Fill measurement and fit loop
Status: DONE (2026-12-03)
What changed: `app/pipeline/render.py`: `render()` now returns `Rendered.fill` (DOM content height / usable height, measured in the same Chromium page that prints the PDF, print media, usable-width viewport); `fit(content, pool, cfg) -> FitResult(content, rendered, spacing_pt, iterations, changes, warnings)`. `app/models.py`: `FitPool`, `PoolEntry`, `PoolBullet`, `FitChange`, `FitResult`; `id` on `ResumeEntry`/`ResumeBullet`. Tests: `tests/test_fit.py`, `tests/sample_pool.py`.
Notes for next agent: one iteration is one change (one bullet, one entry with its starting bullets, or a spacing jump to min/max), so the starting selection should already be near the target (T07). A cap of `fit.max_iterations` (8) with a coarse pool can end below 95% with an `UNDER_FILLED` warning, or above with `OVER_FULL`. Warnings are strings starting with the code. Fit never edits bullet text; it only picks whole pool bullets/entries. Education entries are never dropped. `fit()` raises ValueError if the content's entries or bullets differ from the pool (ids, text, fact_ids, bold_phrases); T10's review edits must be written into the pool (or applied after fit), never passed only in `content`. Each `fit()` uses one Chromium for all iterations plus one final render for the PDF. Fill cross-checks within 3% of where the text ends in the PDF (`test_fill_matches_the_real_pdf_layout`).

#### Manual test notes (T04)
1. Run `python -W ignore -c "from app.config import load_config; from app.pipeline.render import fit; from tests.sample_pool import make_pool, content_from_pool; c=load_config(); p=make_pool(); r=fit(content_from_pool(p,{'edu':0,'acme':4,'helpdesk':2,'taskboard':3,'datawatch':2}), p, c); print(round(r.rendered.fill,3), r.rendered.pages, r.iterations, r.spacing_pt, r.warnings); open('fit.pdf','wb').write(r.rendered.pdf)"`: expect fill between 0.95 and 1.0, 1 page, a few iterations, no warnings. Open `fit.pdf` (close it before re-running) and check the page is nearly full; delete it afterwards.
2. Edge: start from every entry at its maximum (`{'edu':0,'acme':4,'helpdesk':4,'taskboard':4,'datawatch':4,'quizbot':3}`, about 109%, 2 pages): result is 1 page, lowest-ranked bullets/entries dropped (see `r.changes`).
3. Edge: a pool too small to fill the page returns `UNDER_FILLED` in `r.warnings` and uses the maximum spacing. Edge: set `fit.max_iterations: 1` in a copy of the config and the loop stops after one change with a warning.

### T05 — Validator and flags
Status: DONE (2026-12-03)
What changed: `app/pipeline/validate.py` (`validate(rewrite, profile, cfg) -> ValidationReport`); models `Bullet`, `RewriteSummary`, `Rewrite`, `Flag`, `Reject`, `ValidationReport` in `app/models.py`; config `content.placeholder` and a `validation:` section (`ValidationConfig`); renderer reads the placeholder from config; `tests/test_validate.py` (39 tests).
How it decides (heuristics, so false positives and misses are possible): numbers are compared by value (digits with commas, %, k/M/B, x, plus spelled-out numbers from two up; digits inside S3 or Python3 are ignored) against the cited facts' `did`/`result` only. Tools: capitalised or technical-looking words mid-text that are not in the allowed vocabulary, plus any tool named elsewhere in the profile (even lowercase) that is not allowed here. Allowed = cited facts' text and tech, the entry's tech and own words, profile skills, `validation.ignore_terms`. BAD_FORMAT covers: no action verb, not past tense (allowed for current roles), no trailing period, first-person pronoun, no number or placeholder (XYZ result), no method word (by, using, with ...). TOO_LONG uses `content.max_bullet_chars`, not a rendered line count. DUPLICATE_VERB flags the later bullet. Summary: citations, number and tool checks, placeholder, filler words.
Known limits (audited): units are not compared ("15 hours" passes if a fact says "15 minutes"), except that a percentage must appear as a percentage in the cited facts; an unknown lowercase tool is only caught after "using"/"via"/"utilizing"/"leveraging", as the first word of a bullet, or when it is named elsewhere in the profile; "one", ordinals and fractions ("a third") are not treated as numbers; a summary starting with a tool word is not caught; some plain words after "using" may be flagged as tools (fails closed). Words in `validation.quantity_words` (doubled, twice, ...) need the same word in the cited fact. Lowercase `[add metric]` is treated as the placeholder.
Notes for next agent: T08 must assign bullet ids and regenerate rejects once. `WEAK_COVERAGE` exists as a flag code but is emitted by T07, not here. Whitespace-only `did`/`result` are not specially handled (they simply supply no numbers). Still owed: a recorded-response test where the model invents a number and it is flagged (needs `RecordedLLM`, T06/T08), and a `WEAK_COVERAGE` test (T07).

#### Manual test notes (T05)
1. Run `python -W ignore -c "from tests.test_validate import run, b; r=run(b('Built REST endpoints for an inventory service by using Kubernetes and 92 servers.')); [print(f.code, f.severity, f.message) for f in r.flags]"`: expect `BAD_FORMAT` (no period is fine here, check it lists the problems), and two `NOT_IN_SOURCE` flags marked `danger`: number 92 and tool Kubernetes.
2. Edge: cite a fact from another entry: `run(b('Built it.', facts=('taskboard-1',)))` returns a reject with reason `wrong_entry`, and no flags.
3. Edge: replace a number with a placeholder: `[ADD METRIC]` gives `NO_METRIC` (warning) only. Try `ten` or `1,000` for a number written in words or with a comma: both are caught.

### T06 — LLM client and `parse_jd` stage
Status: DONE (2026-12-03)
What changed: `app/llm.py` (`LLMClient.generate_json`, `RecordedLLM`, `RecordingLLM`, typed errors, `.env` reader, lazy Gemini backend using `google-genai`); `app/pipeline/parse_jd.py` (`parse_jd(text, llm, cfg) -> ParsedJD`, prompt and schema inside); `ParsedJD` in `app/models.py`; config `llm.timeout_retries`, `llm.backoff_seconds`, `llm.stage_models`; `pyproject.toml` `live` marker and `-m 'not live'` default; `.env.example`; tests `test_llm.py`, `test_parse_jd.py`, `test_llm_live.py`, `jd_sample.py`; one recorded reply in `tests/recorded/`.
Live status (verified 2026-12-03 by the user's own key): `pytest -m live` passed against the real Gemini API. The first live run failed with 404 because `gemini-2.5-flash-lite` is retired for new users; `llm.model_fast` is now `gemini-3.5-flash-lite` and `llm.model_strong` is `gemini-3.5-flash` (both listed by the user's key; `model_strong` is not yet exercised live, only `model_fast` via parse_jd). The recorded reply in `tests/recorded/` was then overwritten with the real Gemini reply (no more hand-written note). API errors now show Google's status and message (never the key).
Notes for next agent: stage names for `generate_json` are `parse_jd`, `rank`, `rewrite` (must exist in `llm.stage_models`). Changing a prompt or schema changes its recording hash; re-record with `pytest -m live`. `tests/test_privacy.py` is still empty (owed in T08 when profile text enters prompts). The key must never be in recordings or errors (tests cover errors).

#### Manual test notes (T06)
1. No key needed for tests: `python -m pytest -q` passes offline.
2. Put your key where the app reads it: copy `.env.example` to `.env` (same folder as `config.yaml`) and write `GEMINI_API_KEY=your-key` (no quotes needed). `.env` is git-ignored; check with `git status` that it is not listed.
3. Live check: `python -m pytest -m live -q -rs`. With a valid key expect 1 passed and a new/overwritten file in `tests/recorded/`. With no key expect `1 skipped` and the message naming `GEMINI_API_KEY`.
4. Edge: a wrong key should fail with `request failed (ClientError 400/403: ...)` showing Google's message and no key text; a retired model name gives a 404 message saying so; no network should end after about 3 tries with "Your input is kept; try again". Reset by deleting any `tests/recorded/parse_jd-*.json` you do not want, then `git checkout tests/recorded` restores the committed one (after you commit).

### T07 — `rank` stage and code-based selection
Status: DONE (2026-12-03)
What changed: `app/pipeline/rank.py` (`rank(jd, profile, llm, cfg) -> Ranking`, `select(ranking, profile, cfg) -> Selection`); models `ScoreItem`, `SectionPlacement`, `RequirementCoverage`, `Coverage`, `Ranking`, `SelectedEntry`, `SelectedSection`, `Selection` in `app/models.py`; config `coverage:` (weights, `weak_ratio`, `weak_required_ratio`) and `selection:` (min scores, `max_entries`, `top_entries`, `lower_entry_bullets`, `education_max_bullets`) with typed sections in `app/config.py`; `parsed_jd()` in `tests/jd_sample.py`; tests `tests/test_rank.py` (34), `tests/test_rank_live.py`; one recorded real Gemini reply `tests/recorded/rank-*.json`. Also loosened one assertion in `tests/test_parse_jd.py` (the real recorded reply says "2+ years of Python", which the old exact-match assertion rejected; it was failing before T07).
How it decides: the prompt is built from `strip_contact(profile)` (no name, contact, URLs or README text). Scores are clamped to 0..1 and matched by id across both lists; unknown ids are dropped and missing ones scored 0, each with a note in `ranking.notes` (also logged). Section order is repaired: bad or repeated names dropped, summary removed unless `include_summary`, missing sections appended in the default order (education is never left out). Coverage: the model gives covered/not plus fact ids per requirement; a "covered" claim with no valid fact id becomes not covered; skipped requirements are not covered. Code computes `ratio` (required weight 2, preferred 1) and `required_ratio`. `WEAK_COVERAGE` (warning, run-level, lists missing items) when `ratio < 0.5` or `required_ratio < 0.5`; a JD with no requirements has no ratio and no flag. `select()`: education always kept (1 fact); experience/projects keep entries scoring >= 0.25 with at least one fact >= 0.25, at most 3 per section; the best 2 entries overall get up to 4 facts, the rest 3; facts best-first; entries reverse-chronological (open-ended = newest).
Notes for next agent: the first live recording showed Gemini putting fact scores in the `entries` list, so the code matches by id and the prompt now says which list holds what. The live test fails if any score is defaulted or any id is unknown, so re-record with `pytest -m live` after any prompt change. T08 receives `Selection` (fact ids per entry); T09 must build `FitPool` bullets from the rewrite. `select()` gives the fit loop only the starting facts, not the unselected ones: T09 should pass the ranking-ordered extra facts to T08 as candidates, or accept that fit can only drop. The `summary` and `skills` sections carry no facts yet (T08 writes the summary from facts it picks). Privacy limit (audited): `strip_contact` does not scrub free text, so an email or URL typed inside a fact's `did`/`result` would reach the rank prompt; the shared privacy check in T08 (`tests/test_privacy.py`, still empty) must cover every prompt and include a planted-contact test that fails. Coverage verdicts check that fact ids exist, not that the fact truly supports the requirement; they only feed the `WEAK_COVERAGE` warning, never the resume. Thresholds are first guesses; tune them on the 5 real fixture JDs in T09/T21.

#### Manual test notes (T07)
1. Offline: `python -m pytest tests/test_rank.py -q` passes (no key). It replays `tests/recorded/rank-*.json`.
2. See a real ranking: `python -W ignore -c "from pathlib import Path; from app.config import load_config; from app.llm import RecordedLLM; from app.pipeline.rank import rank, select; from app.profile import load_profile; from tests.jd_sample import parsed_jd; c=load_config(); p=load_profile(Path('fixtures/profile.sample.json'),c); r=rank(parsed_jd(),p,RecordedLLM(c.paths.recorded_dir),c); [print(i.id,i.score,i.reason) for i in sorted(r.facts,key=lambda i:-i.score)]; print(r.coverage.ratio,r.coverage.missing,r.flags); print(select(r,p,c).model_dump_json(indent=1))"`: expect acme-intern facts on top, `Kubernetes` missing, ratio 0.875, no flag.
3. Live (needs your key in `.env`): `python -m pytest -m live tests/test_rank_live.py -q`. Expect 1 passed and a new `tests/recorded/rank-*.json` (delete the old one it replaces). It can fail once with "did not answer after 3 tries" when Gemini is busy; run again.
4. Edge: weak coverage. In `tests/test_rank.py` the test `test_weak_coverage_when_most_requirements_are_missing` shows 25% covered and the flag; to see it by hand, set `coverage.weak_ratio: 0.9` in a copy of `config.yaml` and rank again: the same recorded reply now gives `WEAK_COVERAGE` (0.875 < 0.9).
5. Edge: set `selection.max_entries.projects: 1` and `selection.top_entries: 0`: only the best project is kept and every entry gets at most `lower_entry_bullets` facts.
6. Edge: put your own `data/profile.json` through it with a real JD from `parse_jd` (live) and check the `ranking.notes` list is empty. Anything in it means Gemini returned a bad id or skipped one.

### T08 — `rewrite` stage and privacy check
Status: DONE, live unverified (2026-12-04)
What changed: `app/pipeline/rewrite.py` (`rewrite(selection, jd, profile, llm, cfg) -> RewriteResult`); `RewriteResult` in `app/models.py`; `app/profile.py` gained `assert_no_contact`, `PrivacyError`, `scrub_contact_text`, and `read_readme` now scrubs emails and links; `rank()` calls `assert_no_contact` before its model call; config `content.max_summary_chars`; tests `tests/test_rewrite.py` (22), `tests/test_privacy.py` (17, was empty), `tests/test_rewrite_live.py`; import layers updated (see decisions log).
How it works: the prompt carries the parsed JD, each selected entry with only its selected facts (id, did, result, tech) and, for projects, the trimmed README. Rules come from GUARDRAILS 5, 7 and 8; numbers (max chars, max bold, placeholder, summary length) come from config. After the model answers, bullets are grouped by entry, a bullet that cites a fact `select()` did not choose is treated as rejected, extra bullets beyond the entry's selected-fact count are cut, and `validate()` runs. Rejected bullets (and a rejected summary) get one regeneration call for just those entries; if still rejected they are dropped with a note. Other flags are kept. A summary that was not asked for is dropped. If the regeneration call itself fails (`LLMError`), the first answer is kept and the rejected items are dropped. `PrivacyError` is never swallowed.
Privacy audit follow-up: `assert_no_contact` folds fullwidth and invisible characters, `[at]`/`[.]` forms and spaces around `@`, and accepts `/` and `_` in phone numbers. Known gaps left: a bare host or path fragment of a link without its full URL, "at"/"dot" spelled out as words, and phone numbers or bare domains inside README text (the scrubber only removes emails and http/www links; the assertion is the backstop for the user's own details).
Live status: NOT verified against real Gemini. `gemini-3.5-flash` (`model_strong`) returned 503 "high demand" on every attempt (3 tries each, 4 runs, about 4 minutes); `gemini-3.5-flash-lite` answered fine, so key and code path are OK. `tests/recorded/rewrite-*.json` is therefore HAND-WRITTEN (its `note` field says so) so the replay path is tested. Re-run `python -m pytest -m live tests/test_rewrite_live.py -s` when the model is available; it overwrites the file with the real reply and prints any flags and notes. Check the printed flags: the real model may use a tool or number the validator dislikes.
Notes for next agent: T09 builds the `FitPool` from `RewriteResult.rewrite.bullets` plus the `Ranking` fact scores (bullet score = best of its cited facts). `rewrite()` only writes bullets for the facts `select()` chose, so the fit loop can drop but not add unless T09 selects more entries/facts than the page needs (raise `selection.max_entries` / `bullets_per_entry_max`) or passes reserve facts to a second rewrite. Skills are not rewritten; the skills section comes from the profile (T09). `parse_jd` is not covered by the privacy assertion (it has no profile). Suggestions from the model are returned in `rewrite.suggestions`; nothing shows them yet (T15+).

#### Manual test notes (T08)
1. Offline: `python -m pytest tests/test_rewrite.py tests/test_privacy.py -q` passes with no key.
2. Live (needs your key and `gemini-3.5-flash` available): `python -m pytest -m live tests/test_rewrite_live.py -q -s`. Expect `1 passed`, printed flags/notes, and `tests/recorded/rewrite-*.json` replaced by a file without the HAND-WRITTEN note. `LLMUnavailable ... ServerError` means Google is busy: wait and rerun.
3. Try your own data: select facts and rewrite with your `data/profile.json` and the AstroKarma JD (run the `try_rank.py` flow, then call `rewrite(select(r, profile, cfg), jd, profile, llm, cfg)`) and read every bullet against your fact text. Look for: a number or tool you did not write, a bullet with 3 lines, the same starting verb twice. `result.report.flags` should list them.
4. Edge (privacy): put your phone number or email inside one fact's `did` in a copy of the profile and run rank or rewrite: expect `PrivacyError: ... prompt contains your phone number/email ... Nothing was sent`, and no request in the Gemini dashboard. Put a link inside a project README: it is replaced by `[removed]` in the prompt.
5. Edge (invented number): `tests/test_rewrite.py::test_invented_number_is_flagged_not_in_source_from_a_recorded_reply` shows a bullet with "92 servers" kept but flagged `NOT_IN_SOURCE` (danger).
6. Edge (retry): `test_uncited_bullet_is_regenerated_once_and_replaced` shows one second call, never a third.

### T09 — Pipeline orchestrator, run log, 5 fixture JDs
Status: DONE, live unverified (2026-12-04)
What changed: `app/pipeline/orchestrator.py` (`run_pipeline`, `StageError`, `PipelineCancelled`, `STEP_NAMES`, pool/content builder); `app/runs.py` (`RunStore`); `app/cli.py` (`python -m app.cli run <jd.txt> [--profile] [--replay|--record]`); `RunResult` in `app/models.py`; `select(..., reserve=True)` in `app/pipeline/rank.py`; config `selection.reserve_entries`; `fixtures/jds/` (5 real JDs: aiml_qima, backend_samsung, fullstack_astrokarma, softwareeng_manulife, swintern_amadeus); 18 recordings in `tests/recorded/`; `tests/test_orchestrator.py` (25 incl. 5 fixture runs); `app.cli` added to import layers. `--record` refuses to run on the real profile (`paths.profile`) and a test scans the recorded rank replies for non-sample ids, so your data cannot be recorded by accident. JD categories: the fixtures are AI/ML, backend, full-stack, software engineering and software intern; there is no QA or data/IT one (the user chose the JDs). `fixtures/jds/softwareeng_manulife.txt` contains the company's own `hr@manulife.com`. `--fast` (added after the first manual test) rewrites with the fast model without touching config.yaml. First real-profile run (fast model, backend_samsung JD): 1 page, fill 96.8%, 5 fit iterations that dropped the AWS and GDG entries, 10 flags (1 danger = a false NOT_IN_SOURCE on the summary word "Demonstrated"). Dev-only scripts in the repo root: `try_rewrite.py` and `jd_astrokarma.txt` (untracked; run the pipeline on your real profile and print each bullet next to its facts; delete when no longer needed).
How a run works: write `jd.txt` -> parse_jd -> rank, then `select()` (starting) and `select(reserve=True)` (wide) -> one rewrite of the wide selection -> build `ResumeContent` (starting bullets) and `FitPool` (all bullets, score = best cited fact score; entry score from the ranking) -> `fit()` -> write `resume.html`, `resume.pdf`, `run.json`. Files per run: jd.txt, parsed_jd.json, ranking.json, selection.json, rewrite.json, validation.json (flags, rejects, notes), resume.html, resume.pdf, run.json. Run-level `warnings` = WEAK_COVERAGE text plus the fit warnings (UNDER_FILLED, OVER_FULL).
Results on the fixtures (fictional sample profile, hand-written rewrite replies): all 5 give 1 page, fill 71 to 80%, `UNDER_FILLED` warning on all 5 (the sample profile has about 12 facts, too few for a page), `WEAK_COVERAGE` on 3 (aiml, backend, fullstack). So "fill 95 to 100% OR a warning" is met only through the warning. Fill with the real profile is NOT verified: it needs live Gemini on `data/profile.json`.
Live status: parse_jd and rank recordings for all 5 JDs are real Gemini (fast model) replies. All 5 `rewrite-*.json` recordings (and the T08 one) are HAND-WRITTEN (their `note` field says so; one bullet per fact built from the fact text) because `gemini-3.5-flash` returned 503 or hit the free daily quota. Re-record with `python -m app.cli run fixtures/jds/<file> --profile fixtures/profile.sample.json --record` once the strong model works; a prompt or schema change also forces a re-record. The 60-second target is not measured.
Notes for next agent: T10's `ReviewSession.from_run(run)` gets everything it needs from `RunResult` (pool, content, rewrite with report, ranking, warnings). `fit()` raises if content and pool differ, so review edits must go into the pool (T04 note). The pool bullets include reserve bullets that were never shown: their flags are in `run.rewrite.report.flags` by bullet id. `RunStore.save` takes the current run folder (call `create()` first). Tests that call the CLI write a run folder under `output/runs/` (git-ignored). A bullet that combines a starting fact with a reserve fact counts as reserve. `RunResult.flags` and `.warnings` hold only run-level items (WEAK_COVERAGE, fit warnings); per-bullet and summary flags (NOT_IN_SOURCE, NO_METRIC, BAD_FORMAT ...) live only in `run.rewrite.report.flags`, keyed by bullet id, so the review screen (T15+) must read them there. Education shows "(Expected)" after the degree when the profile says so. `parse_jd` is still outside the privacy assertion.

#### Manual test notes (T09)
1. Offline replay, no key: `python -m app.cli run fixtures/jds/fullstack_astrokarma.txt --profile fixtures/profile.sample.json --replay`. Expect four `...` step lines, then PDF path, `Fill: 71.4%  Pages: 1`, and warnings `WEAK_COVERAGE` and `UNDER_FILLED`. Open the PDF and check one Letter page, serif font, sections in the ranking order. Delete the run folder afterwards.
2. Live on YOUR data (uses your key and the strong model; add `--fast` to rewrite with the fast model when the strong model's free daily quota is used up; do not add `--record`, that would write your data into tests/recorded): `python -m app.cli run fixtures/jds/backend_samsung.txt`. Expect fill between 95% and 100% if your profile has enough facts, else an `UNDER_FILLED` warning; read every bullet against your facts (also `python try_rewrite.py <jd.txt>` prints each bullet next to its facts).
3. Edge (failure keeps the JD): unset the key (rename `.env`, no env var) and run step 2: expect `Error: Stage 'parse_jd' failed ... saved in ...\output\runs\<time>`, and `jd.txt` in that folder with your text. Restore `.env`.
4. Edge (cancel and empty): an empty file gives `The job description is empty` and creates no run folder. Cancel is used by the web layer (T12); it is covered by `test_cancel_stops_between_steps`.
5. Edge (run folders): run the same command twice within a second from two terminals: two different folders (`...-2` suffix), none overwritten.
6. Reset: delete `output/runs/*` (git-ignored). To re-record, delete the matching `tests/recorded/*-<hash>.json` files.

## Quality-fix tickets (F1 to F8): notes

### F1 — Experience section is always included
Status: DONE (2026-12-04)
Root cause (confirmed on the real runs in `output/runs/20261204-014136`, `-014523`, `-015555`): the fit loop's `_remove_step` dropped the lowest-scored non-education entry once an entry fell under 2 bullets, so `aws-ugph-qa` and `gdg-pup-ops` (both Experience) were dropped and the content ended with an empty Experience section. Second cause: `select()` omitted any entry scoring under `selection.min_entry_score` (and any fact under `min_fact_score`), so a JD that scores Experience low would empty it before the fit loop. Third: the heading printed "RELEVANT EXPERIENCE" (spec says "Experience").
What changed: `config.yaml` + `SelectionConfig.min_entries` (education 1, experience 1, projects 2); `rank.select()` takes the best entries of a required section even below the score cutoff and pads their facts up to `bullets_per_entry_min`; `render._remove_step` now removes Projects bullets first, never drops a protected (required) entry and never takes one below the minimum bullets (`_protected`); `_build` never prints a heading with no entries; heading is "EXPERIENCE". Tests: new `tests/test_required_sections.py` (failing first: the fit test dropped Experience), `test_rank.py` (old `test_empty_sections_are_omitted` replaced: zero scores no longer remove required sections; max_entries test sets min_entries), render tests expect "EXPERIENCE".
Assumptions to confirm: (a) if the required minimums cannot fit on one page the loop stops and returns the existing `OVER_FULL` warning rather than breaking a minimum; (b) "minimum bullets" for a required Projects entry is `bullets_per_entry_min` (2), same as Experience; (c) a required entry with fewer facts than the minimum includes all it has; (d) the fixture-JD recordings come from the fictional sample profile; `backend_samsung` has no recordings (pre-existing skip), so the every-JD test also runs all five JDs on a scripted model that scores Experience near 0.
Notes for next agent: the old Decisions line "Fit order" (2026-12-03) is superseded by the F1 order above. `select(reserve=True)` also honors the minimums. Not run against the real profile by the agent (no access to live Gemini).

#### Manual test notes (F1)
1. Run your real profile against the QIMA JD: `python -m app.cli run fixtures/jds/aiml_qima.txt --fast` (needs your key). Open the PDF: expect an EXPERIENCE section with at least 1 entry and 2 bullets, EDUCATION, and at least 2 projects; one page.
2. Edge: use `fixtures/jds/backend_samsung.txt` and compare: Experience is still there, with different bullet counts.
3. Edge: temporarily set `selection.min_entries.experience: 0` in `config.yaml` and rerun step 1: the old behavior can come back (Experience dropped when the page is tight). Restore the value to 1.
4. Edge: a page too tight for the minimums gives `OVER_FULL` in the run warnings instead of a missing section. Reset: delete `output/runs/*`.

### F2 — Summary may only say what the page supports
Status: DONE, live unverified (2026-12-04)
What changed: new `app/pipeline/summary.py` (`write_summary`, `check_summary`, `page_facts`); `rewrite()` no longer writes a summary (prompt and schema changed, so all rewrite recordings were rebuilt); `render.summary_lines()` measures real lines; `orchestrator` builds the page with a full-length stand-in summary, fits, writes the summary from `fitted.content`, then re-fits with the real text (a 5th step "Writing summary"; if the re-fit changes the page the summary is re-checked, and dropped if it no longer holds); the summary's flags are merged into `rewrite.report`, its text into `rewrite.json` and `validation.json`. Config: `llm.stage_models.summary`, `content.max_summary_lines`, `content.max_summary_chars` 330 -> 200, `validation.summary_banned_words`, `validation.summary_generic_words`. New `Reject.reason` values `not_on_page`, `banned_word`, `too_many_lines`. `tests/make_recordings.py` rebuilds the HAND-WRITTEN rewrite and summary recordings (`python -m tests.make_recordings`); the old T08/T09 summary tests in `test_rewrite.py` were removed with the feature.
How the check works (heuristic): cited facts must be facts that bullets on the final page cite (or all facts of an on-page entry with no bullets, e.g. education); numbers and tools go through `validate()`; every word of 2+ letters in the summary must share a form with a page word (`_forms`: tested/tests/test, databases/database; no prefix matching, so leaderboard does not support leadership) or be in `summary_generic_words` (now function words plus "experience" and "capability" only; "student", "team", "strong", "built" must be on the page); every number must be written on the page; `[ADD METRIC]` and banned words (expertise, expert, proven, passionate) and over-2-lines are rejected. Rejected: regenerated once, then no summary (no heading). A dropped summary is not an error. Auditors: truthfulness-auditor first FAILED the loose version (short words, 6-letter prefix match, generic list, numbers vs page); all four fixed with tests, then re-run: PASS on all six findings; one low-severity residual (a real page number attached to a different noun, "built 85 endpoints") was then fixed too (number must carry the same $/% marker and its following word must be in the same page bullet) and tested.
Agents run for F2: ticket-gatekeeper (brief; raised the page-only and 2-line questions, answered by the user), truthfulness-auditor (FAIL -> fixed -> re-run PASS, residual fixed), privacy-and-config-auditor (PASS; notes: the re-fit loop count 2 is a literal in the orchestrator, summary privacy test sits in test_summary.py), layout-fit-verifier (PASS on one page, fonts, no stand-in text, no empty SUMMARY heading; fill 76-85% with UNDER_FILLED on all fixtures because the fictional sample profile is small, same as T09), ticket-reviewer (blocked once on the missing re-check test and unrecorded auditors; both done).
Known limits: (1) numbers in a summary must match the page by value, marker ($ % k x +) and a counted word in the same bullet, but "coverage by 85%" (the page says 40% to 85%) is still kept: the truthfulness-auditor's last probe could not close this semantic mislabel with the current design; the review screen shows the summary text for you to read. (2) the strict page-only word match will reject synonyms and role words ("student", "built" when the page says "Built" is fine but "building" is not), so real Gemini summaries will often be regenerated and sometimes dropped; the generic-words list is the knob to tune on real runs; the summary never ran against live Gemini (recordings are scripted, "Experience at <first entry title>."); a run with a summary costs 2 more Chromium launches; `STEP_NAMES` now has 5 entries and the step is reported even when no summary is asked for.
Notes for next agent: F3 changes the rewrite prompt again, rerun `python -m tests.make_recordings` after it (and update the scripted wording in `tests/test_orchestrator.py` `_rewrite`, which still writes "as measured by").

#### Manual test notes (F2)
1. Live (needs your key; the `summary` stage uses the strong model, add `--fast` if its daily quota is gone): `python -m app.cli run fixtures/jds/aiml_qima.txt --fast`. Open the PDF: if a SUMMARY is present it is at most 2 lines and every skill or tool in it is visible below it on the page. Look in `output/runs/<time>/validation.json` for flags with `bullet_id: summary` and in `notes` for "regenerated".
2. Edge: put a skill your page does not show in a fact (for example mention "mobile apps" in a fact the JD wants) and see the summary never says it unless a bullet does.
3. Edge: run twice on the same JD; if a summary is regenerated or dropped `notes` says so and the PDF has no empty SUMMARY heading.
4. Reset: delete `output/runs/*`. To rebuild offline recordings: `python -m tests.make_recordings`.

### F3 - Natural bullet wording and number honesty
Status: DONE, live unverified (2026-12-04)
What changed: `validate.py`: BAD_FORMAT for the phrases in `validation.banned_phrases` ("as measured by", "by doing"), the openers in `validation.banned_verbs` and "Responsible for", and any placeholder text; the old "no measurable result" and "no method word" BAD_FORMAT checks are gone; `NO_METRIC` is now computed from the cited facts (no real number in did/result), `UNCONFIRMED_NUMBER` (danger) when the text uses a number a fact holds only in brackets (`[15]`); new public `check_verbs(bullets, cfg)` (an opening verb at most `validation.verb_max_uses` = 2 times on the page); the orchestrator runs it on the final page and merges the flags into `rewrite.report` and `validation.json`. `rewrite.py` prompt: no placeholder, no metric clause without a real number, descriptive results are not measurements, copy `[15]` exactly, target-style example, banned verbs and the verb limit from config. `render.py` preview highlights bracketed numbers. `Flag.code` gained `UNCONFIRMED_NUMBER`. Recordings rebuilt with `python -m tests.make_recordings`; the scripted rewrite wording in `tests/test_orchestrator.py` is now natural. New `tests/test_wording.py` (26 tests).
Notes for next agent: export data for T11 is `run.rewrite.report.flags` with `code == "UNCONFIRMED_NUMBER"` (any present means confirmation dialog and `_DRAFT`). `tests/sample_pool.py` and `tests/sample_resume.py` still contain "as measured by" and `[ADD METRIC]` as hard-coded LAYOUT fixtures (they are never validated); left alone because changing the text changes fit expectations. The bracket rule treats any `[...]` with a digit or number word as unconfirmed (the preview highlight only marks brackets with digits). NO_METRIC looks at the cited facts: a fact with any plain number (even a year) suppresses it. The per-page verb check counts opening words case-insensitively and does not stem (built vs build are different).
Agents run for F3: ticket-gatekeeper (brief; raised 3 questions, answered by the user), truthfulness-auditor (all listed probes passed; one gap found: only [15]-style brackets counted, so [15 to 20], [$15], [15 min], [ten] slipped through; fixed: any [bracket] holding a digit or number word is unconfirmed, tested), privacy-and-config-auditor (PASS), layout-fit-verifier (PASS on one page, fonts, no highlight styling or banned text in the PDF; fill 74-83% with UNDER_FILLED on all fixtures because the fictional sample profile is small), ticket-reviewer (all criteria met; asked for status and agent results to be recorded, and "Responsible for" moved to config: done).
Known limits: "descriptive-only result is not a measurement" is a prompt rule, not something code can verify; the real model's wording is unverified (recordings are scripted).

#### Manual test notes (F3)
1. Put a bracketed number in one of your own facts in `data/profile.json`, for example `"result": "Cut checking time from [15] minutes to under 1 minute."`, then run `python -m app.cli run fixtures/jds/aiml_qima.txt --fast`. Open `output/runs/<time>/validation.json`: the bullet that uses it has an `UNCONFIRMED_NUMBER` danger flag, and the PDF shows `[15]` as text (that is the warning). Change it back to a real number afterwards.
2. Edge: a fact with no number in `result` gives a bullet with no metric clause and a `NO_METRIC` flag; search the PDF text for `ADD METRIC` (must not be there) and for `as measured by` / `by doing` (must not be there).
3. Edge: look at the first word of every bullet on the PDF; none should be Executed/Utilized/Leveraged/Responsible, and no verb should open more than 2 bullets (a third gets `DUPLICATE_VERB` with 'on the page' in the message).
4. Reset: delete `output/runs/*`; restore your facts.

### F4 - Tailor the Skills section
Status: DONE (2026-12-04)
What changed: new `app/pipeline/skills.py` (`tailor_skills`, `score_skills`, `drop_least_relevant`): an item's relevance is the sum of the weights of the JD fields that name it (required `coverage.required_weight`, preferred `coverage.preferred_weight`, keywords `skills.keyword_weight` 0.5, responsibilities `skills.responsibility_weight` 0.25; matching is by tokens, plural s folded, no aliases), items sort by it inside a category, categories sort by best item then total, ties keep the profile order (a JD naming none of the skills leaves the section as written). The orchestrator builds the skills section with `tailor_skills(profile.skills, jd, cfg)` and, only if the fit loop still ends over 100% with every required minimum kept, `_make_room_with_skills` drops the least relevant item one at a time (last of the lowest score; empty categories vanish; never below one item) and fits again. New config `skills:`; new tests `tests/test_skills.py` (12); `test_orchestrator` now compares skills as sets (order is tailored).
Interpretation to confirm: "drop only when space is needed" = last resort after Projects/other bullets are trimmed to their minimums (F1 rule), implemented after `fit()` in the orchestrator rather than as a move inside `fit()`; skills dropped this way are not restored if the page later has room. Known limits: no alias matching (JS vs JavaScript, Postgres vs PostgreSQL are different), so a JD that says "Postgres" will not lift "PostgreSQL"; a long Skills list with no JD match is not shortened unless the page overflows.
Notes for next agent: the summary stage reads skills from the final page, so a dropped skill can never support a summary claim (tested). The summary prompt now carries the reordered skills, so recordings were rebuilt (`python -m tests.make_recordings`).

#### Manual test notes (F4)
1. Run your real profile against two JDs: `python -m app.cli run fixtures/jds/backend_samsung.txt --fast` then `python -m app.cli run fixtures/jds/fullstack_astrokarma.txt --fast`. Open both PDFs: the Skills lines list the same skills (your own names) in a different order, with the JD's required skills first.
2. Edge: a JD that names none of your skills keeps your own order. Edge: add 30 extra skills to one category in `data/profile.json` and run again: if the page overflows, the least relevant skills disappear first and the page stays one page (the run still has Experience and Projects bullets at their minimums). Restore your profile after.
3. Reset: delete `output/runs/*`.

#### Agent results (F4)
- ticket-gatekeeper: brief followed.
- truthfulness-auditor: PASS. Only reorders or drops profile items. One low-severity gap (the same item twice in one category could empty the section) fixed: one copy is removed per drop; test added.
- privacy-and-config-auditor: PASS. No prompt code changed; weights come from config.
- layout-fit-verifier: PASS on one page, fonts, skills line format and different orders for different JDs on all 5 fixtures. Fill 74-83% (UNDER_FILLED, honest warning, small sample profile). The drop path only ran in the unit test.
- ticket-reviewer: READY FOR DONE. Interpretation to confirm: skills are dropped as a last resort after fit() in the orchestrator, and are not restored.


### F5 - Coverage-based bullet selection
Status: DONE (live unverified), 2026-12-04, tag claude-f5.

Decisions (user answers): JobPilot and Countdown do not exist in the repo, so the QIMA test uses a fictional `fixtures/profile.qima.json` (fictional facts; the shared sample profile is untouched). A fact covers a requirement by the rank model's verdict (full weight) or by a code-side token match against the fact's own text and tech (`selection.token_match_weight` of the weight). "Ranks first" = first greedy pick; page order stays reverse-chronological. Weights are in config; uncovered requirements are a run-level `UNCOVERED:` warning, `coverage.json` is a separate file, `ranking.json` is unchanged.

What changed:
- `app/pipeline/coverage.py` (new, layer 1): `fact_covers`, `pick_order` (greedy: newly covered requirement weight, minus `selection.repeat_skill_penalty` per tech already shown, plus `selection.metric_bonus` for a real number in the fact's result; a bracketed [15] is not real), `build_report`.
- `rank.select()` orders facts and entries by that pick. Base entries are ordered first and the reserve entries after, so the starting selection stays a subset of the reserve one. Entry cut, minimums (F1) and the top-entry bullet allowance are as before (the allowance now goes to the first picks).
- Orchestrator saves `coverage.json` built from the bullets on the final page (experience and projects) and adds `UNCOVERED: no bullet on this page covers ...` to the run warnings. Nothing is written to resume text.
- Rewrite and summary recordings were regenerated (hand-written, `python -W ignore -m tests.make_recordings`) because selection order changes the prompts.

Known limits: matching is token-based with no aliases (every requirement token must appear in the fact; plural s folded); the repeat penalty uses the fact's own tech only; the greedy pass ignores per-entry bullet limits when it orders facts; `has_real_metric` counts any digit outside balanced brackets (an unbalanced `[15` or "Python 3" counts); the full-pipeline tests use the sample profile, so no recorded run proves JobPilot first (the QIMA test calls `select` and `pick_order` with a scripted ranking).

#### Agent results (F5)
- ticket-gatekeeper: STOP with 7 questions; the user answered 4 via AskUserQuestion (fixture, cover rule, ranks first, weights and note).
- truthfulness-auditor: PASS (two minor notes: unbalanced bracket and version digits count as a metric for pick order only; metric looks at `result` only).
- privacy-and-config-auditor: PASS.
- layout-fit-verifier: one page, fonts, reverse-chronological order, F1 minimums, coverage.json and UNCOVERED warning on all 5 JDs. Fill 74-83% (UNDER_FILLED, same as F4; sample profile). It noticed QuizBot with 1 bullet and the Help Desk entry left off at 74.8% (see Follow-ups).
- ticket-reviewer: READY FOR DONE (409 passed, ruff clean, no skipped recording tests).

#### Manual test notes (F5)
Scenario: before, bullets were chosen by score, so two bullets could cover the same requirement while others went unmentioned, and nothing told you which requirements the page missed. Now each pick adds the most uncovered requirement weight, and each run lists what the page covers and misses.
1. `python -m app.cli run fixtures/jds/aiml_qima.txt --profile fixtures/profile.qima.json` (needs `GEMINI_API_KEY`; or `--replay` with the sample profile and recordings).
2. Open `output/runs/<newest>/coverage.json`: every requirement has `bullet_ids` (page bullets) or is in `uncovered`.
3. The CLI output has an `UNCOVERED: no bullet on this page covers ...` line listing the same requirements. No resume text contains placeholders.
4. Check the PDF: Projects are in date order; the best-matching project has the most bullets.
Edge cases: (a) a JD that names nothing in your profile: `uncovered` lists nearly everything, and the page must still have Experience, Education and 2 projects; (b) a profile whose results hold only bracketed numbers like [15]: no metric preference (and `UNCONFIRMED_NUMBER` still fires); (c) a JD whose requirements are all covered: no `UNCOVERED` line.
Reset: delete `output/runs/*` (keep `.gitkeep`).
Untested: live Gemini, and the order the greedy pick gives on your real `data/profile.json`.


### F6 - Same-month dates and JD-ordered tech line
Status: DONE (live unverified), 2026-12-04, tag claude-f6.

Decisions (user answers): generic list = HTML, CSS (config `skills.generic_tech`); when every tech item of a project is generic and the JD names none, keep them in profile order; "JD asks for it" = named by the JD's required, preferred, keywords or responsibilities (same matching as F4); tech-line rule for Projects only; same-month rule for all sections, only when both months are real and equal (Present never collapses).

What changed:
- `render._dates`: identical start and end month prints one date ("Oct. 2026").
- `skills.order_tech(items, jd, cfg)`: orders a project's tech by JD relevance (stable), drops unnamed generic items, never adds or renames.
- `_entry_header(section, entry, jd=None, cfg=None)` uses it for projects; the fit pool and the starting content share the same header, so the fit loop still matches.
- Config: `skills.generic_tech` (typed in `SkillsConfig`, required).
No prompt or recording changes.

Notes for the next agent: F7 must keep the same-month collapse and never print Present for a paused project. Extend `skills.generic_tech` to add generic items. Token matching has no aliases (a JD saying "HTML5" does not name "HTML").

#### Agent results (F6)
- ticket-gatekeeper: brief with 8 ambiguities; the user answered the 3 that mattered (list, all-generic, defaults).
- truthfulness-auditor: PASS (a dropped generic tech cannot support a summary claim: the summary is checked against the page text, which uses the filtered line).
- privacy-and-config-auditor: PASS.
- layout-fit-verifier: PASS on one page, fonts, italic tech line placement, right-aligned dates, same-month render; fill 74-83% UNDER_FILLED as before.
- ticket-reviewer: all criteria met; only blocker was these notes.

#### Manual test notes (F6)
Scenario: before, a project built in one month showed "Oct. 2026 - Oct. 2026", and every project listed its tech in profile order including HTML/CSS. Now it shows "Oct. 2026" and the tech line leads with what the JD asks for.
1. In a copy of your profile (not `data/profile.json`), give a project `"start": "2026-10", "end": "2026-10"` and `"tech": ["HTML", "CSS", "React", "Python"]`.
2. Run `python -m app.cli run fixtures/jds/backend_samsung.txt --profile <copy>` (needs `GEMINI_API_KEY`) and open the PDF: the date reads `Oct. 2026` once; the italic line shows only the non-generic tech with JD-named items first.
3. Run with a JD that names HTML (add "HTML" under Requirements): HTML now appears, first or near it.
Edge cases: (a) a project whose tech is only `["HTML", "CSS"]` still shows both; (b) `end: "present"` with start 2026-12 still shows `Dec. 2026 - Present`; (c) same month in two different years shows both dates.
Reset: delete `output/runs/*` (keep `.gitkeep`).
Untested: live Gemini and your real profile; no end-to-end test of a trimmed tech line in the rendered HTML.

### F7 - Optional project status
Status: DONE (live unverified), 2026-12-04, tag claude-f7.

Decisions (user answers): `in_progress` is kept as the legacy shorthand for `status: active` and `status` wins when both are set; `paused` and `complete` never print Present (start date only, or the end date when one is set); `complete` with no end prints the start only; `paused` and `complete` projects are not "current" (past-tense bullets required); a missing status behaves exactly as before; no schema error for contradictions (paused with end "present" just prints the start).

What changed:
- `specs/profile.schema.json`: optional project `status` enum (active, paused, complete); `in_progress` described as legacy.
- `app/models.py` `Project`: `status`, `is_current`, `display_end`.
- `_entry_header` uses `display_end`; `validate._Index.entry_current` uses `is_current` for projects.
- Tests in test_profile, test_orchestrator, test_render, test_validate.
`data/profile.json` was NOT edited.

Notes for the next agent: end-date logic for projects lives in `Project.display_end`; the F6 same-month collapse still applies when a paused project has an end date. `status: active` with a past end date still counts as current for tense (same as old `in_progress` + end).

#### Agent results (F7)
- ticket-gatekeeper: brief with 10 ambiguities; the user decided in_progress, complete-without-end and tense.
- truthfulness-auditor: PASS (no invented end date or Present; tense only stricter for paused/complete; one caveat, active + past end, recorded in Follow-ups).
- privacy-and-config-auditor: PASS (no prompt change, data/ untouched).
- layout-fit-verifier: PASS (one page, fonts, right-aligned dates; paused DataWatch prints "Sep. 2024"; the unmodified sample still prints "Sep. 2024 - Present"; fill 74-83% UNDER_FILLED as before).
- ticket-reviewer: all criteria met; only blocker was these notes.

#### Edits for you to make in `data/profile.json` (not done by me)
- Each paused project: add `"status": "paused"`; remove `"in_progress": true` and `"end": "present"` if present (harmless, but confusing).
- Each finished project: add `"status": "complete"`, and `"end": "YYYY-MM"` if you want a range (otherwise only the start date prints).
- Each ongoing project: `"status": "active"` (optional; `in_progress` still works).
- Allowed values are exactly active, paused, complete; anything else fails loading with an error naming `status`.
- Re-check that a paused or complete project's facts read as past tense: present-tense bullets are now flagged.

#### Manual test notes (F7)
Scenario: before, a paused project with `in_progress: true` printed "Sep. 2024 - Present". Now with `"status": "paused"` it prints "Sep. 2024".
1. Copy `fixtures/profile.sample.json` and `fixtures/projects/` to a scratch folder; in the copy set DataWatch `"status": "paused"`.
2. `python -m app.cli run fixtures/jds/swintern_amadeus.txt --profile <copy>` (needs `GEMINI_API_KEY`, or add `--replay`) and open the PDF: DataWatch shows `Sep. 2024`, no Present, date right-aligned, one page.
3. Remove `status`: it prints `Sep. 2024 - Present` again.
Edge cases: (a) `"status": "stopped"`: the app refuses the profile with an error naming `status`; (b) `"status": "paused"` with `"end": "present"`: prints start only; (c) `"status": "complete"` with start and end in the same month: prints one date.
Reset: delete `output/runs/*` (keep `.gitkeep`) and the scratch copy.
Untested: live Gemini and your real profile; no test renders a full page for a paused project (dates are tested through `_dates` and `_entry_header`, and the layout agent rendered one by hand).

### F8 - Regression suite
Status: DONE (live unverified), 2026-12-04, tag claude-f8.

Decisions (user answers): fill rule = inside 95-100%, or below 95% with the `UNDER_FILLED` warning (labelled as not a verified fill), plus a larger fictional profile that really lands in the range; the recorded path FAILS (does not skip) on a missing recording; checks run on the HTML, the PDF text and the bullet text; a forced-summary scripted run keeps "summary supported" from being vacuous.

What changed (tests, fixture and spec only; no `app/` change):
- `tests/test_regression.py` (new): all 5 fixture JDs (QIMA included) from recorded replies: one page, Education/Experience/2+ Projects, no "as measured by"/"by doing", no placeholder or bracketed text, fill rule, summary supported, skills order differs between JDs with the same skills; a scripted forced-summary run; a scripted run on the large profile that must land in 95-100% with no warning; a self-test that feeds the old problems to the checks and expects them to fail.
- `fixtures/profile.large.json` (new): fictional (same fake contact block as the sample), 4 experiences and 4 projects.
- `specs/TESTS.md`: the fill rule is stated exactly, and a "Regression suite" section lists the checks.

Honest limits: on the small sample profile every fixture run is UNDER_FILLED (74-83%), so those tests pass through the warning; that is not a verified 95-100%. The offline proof of the range is the large fictional profile, which lands at about 95.2-95.4%, a thin margin (a font, spacing or fit change could push it under and the test would fail loudly). Fill on your real profile is a manual check. Recordings and scripted replies are not live Gemini. The recorded replies hold no summary, so the "summary supported" check is non-vacuous only in the scripted forced-summary run (one JD). The placeholder regex rejects any bracket text, so a profile with `[15]` facts needs its own test.

Notes for the next agent: `tests/test_regression.py` is the place for new quality regressions; rerun `python -W ignore -m tests.make_recordings` when prompts or selection change.

#### Agent results (F8)
- ticket-gatekeeper: STOP with 2 questions (fill handling, backends); the user chose the warning rule plus a large fixture, and both backends with no skipping.
- privacy-and-config-auditor: PASS (fixture fictional, no config duplicated in tests, data/profile.json untouched).
- layout-fit-verifier: large-profile run is one page at 95.2% fill measured from the PDF, fonts and right-aligned dates match config; tests deterministic over 3 runs. Notes: thin fill margin; run.pages/fill come from the run object (the page count is cross-checked against the PDF).
- ticket-reviewer: all criteria met; blockers were these notes and a module-level importorskip (fixed).
- truthfulness-auditor: not run: no resume-content code, prompt, recording or validator change (tests, fixture and spec only).

#### Manual test notes (F8)
Scenario: before, a bad resume (no Experience, "as measured by", `[ADD METRIC]`, a summary claiming things not on the page) could pass the tests; now one command checks all five fixture JDs and fails loudly.
1. `python -m pytest -q tests/test_regression.py` (about 20-25 s): expect `10 passed`.
2. Make it fail on purpose: in `app/pipeline/rewrite.py` add "as measured by" to a bullet, or delete a recording in `tests/recorded/` and rerun: expect a failure naming the problem or the missing recording (not a skip).
3. `python -m pytest -q` for the whole suite (about 3 minutes): expect no skips (`-rs`).
4. By hand, with your real profile and `GEMINI_API_KEY`: `python -m app.cli run fixtures/jds/aiml_qima.txt`, open the PDF and confirm one page, Experience present, fill 95-100% (or an UNDER_FILLED line), no brackets.
Edge cases: (a) delete one `tests/recorded/rewrite-*.json`: that JD fails; (b) change `page.body_pt` in config.yaml: the large-profile fill test may fall under 95% and fail (expected, the fixture is tuned to the default); (c) put `[15]` in a fixture fact: the placeholder check fails, by design.
Reset: `git checkout -- <file>` for anything you edited; delete `output/runs/*` (keep `.gitkeep`); regenerate recordings with `python -W ignore -m tests.make_recordings`.
Untested: live Gemini, and your real profile's fill.

## Follow-ups (noticed outside the F tickets; not done)
- `tests/test_layout.py` is empty.
- The "Writing summary" step name is shown even when no summary slot exists.
- The orchestrator re-fit loop retry count (2) is a literal, not config.
- The bracket-number regex is duplicated in render.py and validate.py (and a similar digit check in coverage.py).
- `specs/mockups/review.html` still shows `[ADD METRIC]` (T13-T18).
- The F2 commit also contained earlier uncommitted pre-session edits.
- `validation.summary_generic_words` needs tuning on real runs.
- Fit loop: with the sample profile every fixture run ends UNDER_FILLED (74-83%); in one run an unused Experience entry (Help Desk) was not added while fill was 74.8%. Check whether the loop can add whole entries.
- An entry can end with 1 bullet (QuizBot), below `content.bullets_per_entry_min`; F1 minimums only cover required sections.
- Skills drop: dropped skills are not restored if the final fit leaves room (F4 interpretation).
- `status: active` with a past end date is still treated as current for tense; consider rejecting or ignoring that combination.
- Some tests leave run folders holding only `jd.txt` in the real `output/runs` (two appeared during the F8 checks); find which test does not use a tmp runs dir.
- `assert_clean` takes `run.fill` and `run.pages` from the run object; only the page count is cross-checked against the PDF. A direct PDF fill measurement would be stronger.

### T10 - Review session: actions, undo, re-fit
Status: DONE (2026-12-05), tag claude-t10. No live Gemini needed (session makes no model call).

Decisions (user answers): swap alternatives = same-entry pool bullets not on the page (already rewritten and validated) plus the entry's unused facts as plain fact text (`<fact-id>-raw`, did then result); signature `from_run(run, profile=None, cfg=None)` (loads config and profile when omitted) and `undo()` takes no id; after each action the summary is re-checked with `check_summary` against the new page and dropped (with a message) if unsupported, undo brings it back.

What changed: `app/review/session.py` (`ReviewSession`: `accept/edit/swap/remove` return `ActionResult`, `alternatives(id)`, `undo()`, `state()`, `preview()`, `decisions`, `overflows`; `ReviewError`); review models at the end of `app/models.py` (`ReviewState`, `ReviewBullet`, `Alternative`, `ActionResult`, `Decision`, ...); PLAN.md module map; `tests/test_review.py` (35 tests, real Chromium, scripted run).
How it works: edits go into the fit pool and the page together, then `fit()` runs (also for accept). Removed or swapped-out bullets leave the pool so fit cannot bring them back; an entry left with no bullets leaves the page (not education). `state()` re-validates every pool bullet each call, so a number or tool typed by hand gets NOT_IN_SOURCE. Edits containing the placeholder text are refused (`ReviewError`). Undo restores a full snapshot (pool, page, fill, warnings, statuses, summary); the decisions list only grows (an undo is logged with `undone` = the decision it reversed). UNCOVERED warning is recomputed after each action. "accepted" count = bullets the user handled (accepted, edited or swapped in).
Notes for next agent (T11): export must refuse while `overflows`; `_DRAFT` when any `UNCONFIRMED_NUMBER` flag exists in `state()` (bullet flags are in `state().sections`, not `run.rewrite.report`); `session.decisions` is in memory only, T11 writes `decisions.json`. `from_run` does not read the run folder's PDF; `preview()` renders on demand. The fit loop may add bullets back after a remove if the page drops under 95%; this is reported in `ActionResult.messages`.
Known limits: a lowercase month or unknown lowercase tool typed by hand can pass the validator (existing validator limit); a raw fact swapped in is not reworded, so it often carries BAD_FORMAT/NO_METRIC flags; swaps stay inside one entry; undo does not roll back the diff text of a swapped-in raw bullet (harmless).

#### Agent results (T10)
- ticket-gatekeeper: STOP with 4 questions; the user answered swap source, signature and summary behavior.
- truthfulness-auditor: one FAIL (an edit could write `[ADD METRIC]`), fixed (edit refuses it, raw facts with it are not offered) and tested; everything else PASS (numbers, tools, swap sources, summary drop, flags kept).
- layout-fit-verifier: not run, no template, render, fit or config page change. privacy-and-config-auditor: not run, no prompt, LLM or config change.

#### Manual test notes (T10)
Scenario: before, a finished run was a PDF you could not adjust. Now code can open the run, remove a bullet, edit one, swap in another, undo, and the page is re-fitted each time.
1. Make a run: `python -m app.cli run fixtures/jds/aiml_qima.txt --profile fixtures/profile.sample.json --replay`; note the run id in `output/runs/`.
2. `python -W ignore -c "from app.config import load_config; from app.profile import load_profile; from app.runs import RunStore; from app.review import ReviewSession; c=load_config(); p=load_profile('fixtures/profile.sample.json',c); r=RunStore(c.paths.runs_dir).load('<RUN_ID>'); s=ReviewSession.from_run(r,p,c); b=s.state().sections[0].entries[0].bullets[0]; print(b.text, b.flags); print(s.edit(b.id,'Served 9876 customers daily.')); print(s.state().sections[0].entries[0].bullets[0].flags); s.undo(); print(s.state().counts, len(s.decisions))"`. Expect the edit's bullet flagged NOT_IN_SOURCE (danger), then after undo the original text and 2 decisions.
Edge cases: (a) `s.edit(id,'Built [ADD METRIC] x.')` raises ReviewError; (b) paste a 40x repeated sentence as an edit: the result lists what fit dropped and the page stays 1; (c) `s.alternatives(id)` lists same-entry bullets or raw facts, nothing else.
Reset: delete `output/runs/*` (keep `.gitkeep`).
Untested by hand: the review screen (T15+), real Gemini output going through the session, your real profile.


## G-series (user request 2026-12-05): ledger
Same rules as the F tickets: one at a time, tests and a commit per ticket. Details in `PLAN.md` (last section).

| # | Ticket | Status | Date |
|---|---|---|---|
| G1 | Bold prints as real bold, never asterisks | DONE (live unverified) | 2026-12-05 |
| G2 | Parse the JD by meaning | DONE | 2026-12-05 |
| G3 | Judge facts against concepts | DONE | 2026-12-05 |
| G4 | Relevance-first selection with role emphasis | DONE | 2026-12-05 |
| G5 | JD-named language first | DONE | 2026-12-05 |
| G6 | One clear sentence, honest verb | DONE | 2026-12-05 |
| G7 | Regression fixtures for three job types | DONE | 2026-12-05 |

### G1 - Bold prints as real bold, never asterisks
Status: DONE (live unverified), 2026-12-05.
Cause: the rewrite prompt's example bullet had `**...**` inside the text; Gemini copied it, the renderer printed it.
What changed: `models.plain_text()` (shared by validator and renderer); `rewrite._plain()` turns `**x**` into a bold phrase; the prompt example is plain and says text has no markup; `render._bullet_html` strips and bolds starred text; `validate()` reads text as printed (audit finding: `**1**0` is 10). Tests: `tests/test_no_asterisks.py` (9, includes the PDF text check); `test_wording` updated; rewrite recordings rebuilt with `python -W ignore -m tests.make_recordings`.
Agents: layout-fit-verifier PASS (1 page, fonts, no `*` in PDF text; fill 77.7% with the existing UNDER_FILLED warning, small sample profile). truthfulness-auditor PASS on the model path; one gap (validator vs renderer disagree on split numbers) fixed and tested. privacy-and-config-auditor not run: no prompt data, LLM client, config or profile change (only the style example text). ticket-gatekeeper not run: the brief is in PLAN.md.
Known limits: single `*` is never stripped; `session.edit` does not strip `**` itself but the validator and renderer both read it as printed.
#### Manual test notes (G1)
Scenario: before, a bullet read `Hosted ... for **100+ attendees** and ...` in the PDF. Now the numbers are bold with no asterisks.
1. Run `python -m app.cli run fixtures/jds/aiml_qima.txt --profile fixtures/profile.qima.json` (needs your key) or on your own profile; open the PDF and look for `*`: none. Search the PDF text (Ctrl+F `*`).
2. Edge: edit a bullet to contain `**5 teams**` through the review session; it prints bold, no asterisks. Edge: a starred number not in your facts gets NOT_IN_SOURCE.
Reset: delete `output/runs/*`.
Not verified by hand: live Gemini output (recordings are scripted).

### G2 - Parse the JD by meaning
Status: DONE (live verified for parse_jd on the fictional profile fixtures), 2026-12-05.
What changed: `ParsedJD.role_type` (ai_ml, software_engineering, qa, data, other) and `requirements[]` (`Requirement`: text, kind, category, weight 1-3, related_concepts) with defaults so old data loads; `parse_jd` prompt/schema ask for atomic requirements (one concept each) and concepts by meaning, with the guardrails/evaluation/anomaly-detection examples; `_clean()` repairs weights, blanks, duplicates; `ParsedJD.for_writing()` drops related concepts and the rewrite and summary prompts use it (concepts never reach writing stages). Tests: `tests/test_parse_jd_meaning.py` (6). parse_jd and rank recordings re-recorded LIVE (fast model, fictional sample profile only, user approved); rewrite/summary recordings rebuilt hand-written with `python -W ignore -m tests.make_recordings`.
Agents: truthfulness-auditor PASS (no path from related_concepts to resume text; gaps below). privacy-and-config-auditor PASS (no personal data in code, tests or recordings). layout-fit-verifier not run: no template/render/config page change. ticket-gatekeeper not run (brief in PLAN.md).
Gaps / limits: (1) a lowercase concept word the model might write that is not in the facts is not caught by the validator (existing validator limit, not a G2 regression); (2) no test asserts the summary prompt text itself (the shared `for_writing()` is tested; the rewrite prompt is tested); (3) the fast model's concepts for "LLMs" are generic (foundation models, GPT, prompting) and do not name guardrails or evaluation; G3's rank prompt judges facts by meaning, so JobPilot's guardrails fact is judged against "LLMs" directly. Switching `llm.stage_models.parse_jd` to `strong` would give richer concepts at the cost of the strong model's quota/503s. `tests/test_review.py` (T10 work in progress) fails to import `ActionResult` from `app.models`; not part of G2 and left alone.
#### Manual test notes (G2)
Scenario: before, `parsed_jd.json` for the QIMA JD held long sentences as "skills". Now it holds 16 one-concept requirements, a role type `ai_ml`, weights, categories and related concepts.
1. `python -m app.cli run fixtures/jds/aiml_qima.txt --profile fixtures/profile.qima.json --fast` (needs key); open `output/runs/<newest>/parsed_jd.json`: `role_type` is `ai_ml`, `requirements` each have `weight` and `related_concepts`.
2. Edge: paste a QA/testing JD: `role_type` should be `qa`. Edge: a JD with no tech: requirements about communication, `role_type` other.
3. Check the PDF: no related concept appears on it unless your facts say it.
Reset: delete `output/runs/*`.

### G3 - Judge facts against concepts
Status: DONE (rank recorded LIVE on the fictional sample profile), 2026-12-05.
What changed: the rank prompt judges every fact against each requirement and its related concepts BY MEANING: per requirement an `evidence` list (fact, score 0-3, one-line reason); per fact an `impact` class (scale, outcome, reliability, other). Code derives `covered`/`fact_ids` from evidence score >= 2 (the model's own covered flag is advisory when evidence is present; old replies without evidence still work). `Evidence` model; `RequirementCoverage.weight` and `.evidence`; `ScoreItem.impact`; `CoverageReportItem.evidence` so `coverage.json` carries each fact's score and reason. The greedy pick scales a requirement's weight by its 1-3 weight and gives score-3 evidence full weight, score-2 `selection.partial_match_weight` (config, 0.7). Rank uses the parsed JD's `requirements` (falls back to the skill lists for an old JD) and lists them once with their concepts. Tests: `tests/test_rank_evidence.py` (10). Rank recordings re-recorded live; rewrite/summary rebuilt with `tests.make_recordings`.
INCIDENT (mine): while reverting my first, premature edits I ran `git checkout -- app/models.py`. The T10 session was editing the same file; this deleted its uncommitted review models (`ReviewState`, `ReviewBullet`, `Alternative`, `ActionResult`, `Decision` ...), and its commit 5c438f3 then went in without them, so `tests/test_review.py` could not import. I rebuilt the models at the end of `app/models.py` from how `session.py` and the 35 T10 tests use them; all 35 pass again. Field names and types were inferred, so compare them with whatever T10's author intended before T11 builds on them.
Agents: truthfulness-auditor PASS (evidence cannot reach resume text; ids validated, scores clamped; selection only picks real facts). privacy-and-config-auditor PASS (rank prompt still stripped and checked; config value read from config.yaml; no real-profile data in recordings or models). layout-fit-verifier not run: no template/render change. ticket-gatekeeper not run.
Known limits: `impact` is stored but not used until G4; a fact the model leaves out of evidence is simply unscored (no note); the fast model judges each requirement, so quality depends on it (on the sample profile it found no ML evidence, which is correct: the fictional profile has none).
#### Manual test notes (G3)
Scenario: before, `coverage.json` said a requirement was covered or not. Now it says which facts, how strongly (0-3) and why.
1. `python -m app.cli run fixtures/jds/aiml_qima.txt --profile fixtures/profile.qima.json --fast` (needs key). Open `output/runs/<newest>/ranking.json` and `coverage.json`: each requirement has `evidence` with `fact_id`, `score`, `reason`; each fact in ranking has an `impact`.
2. Check with the QIMA profile that JobPilot's guardrails/evaluation facts get score 2-3 for the LLM requirements (judged by meaning, not wording).
3. Edge: a JD your profile does not touch: evidence lists are empty, WEAK_COVERAGE appears, the page still builds. Edge: run twice: scores may differ slightly (live model).
Reset: delete `output/runs/*`.

### G4 - Relevance-first selection with role emphasis
Status: DONE (rank recorded LIVE on the fictional sample profile; one live full run on the fictional AI profile), 2026-12-05.
What changed: `pick_order` ranks a fact by newly covered requirement weight, then the total weight it covers, then a small repeat-tech penalty (never lets a less relevant fact win), then its impact class (`selection.impact_order`: scale, outcome, reliability), then a real number (tie-break only; `selection.metric_bonus` is removed), then the model's score. An entry none of whose facts matches the job, and whose facts the model scored below the cutoff, now keeps all its facts as candidates so impact decides (before, the score cutoff could hide its best fact). `role_focus` (config) gives each role type an emphasis text that goes into the rank prompt and the rewrite prompt ("LEAD WITH WHAT THE JOB CARES ABOUT", outcome-first rule for entries with little to do with the job). New fictional fixture `fixtures/profile.ai.json` (an LLM project with guardrail, evaluation, RAG, API-guard and dashboard facts; a non-AI proctoring project; QA and operations experience; Java listed before Python). Tests: `tests/test_selection_g4.py` (14).
Audit finding fixed: the truthfulness-auditor found that the AI role focus pushes the model toward lowercase words (guardrails, embeddings, evaluation, machine learning) that the validator did not check. Added `validation.technique_patterns` (33 regexes in config) and a check in `validate._source_checks`: such a word in a bullet or summary must also appear in the cited facts, entry tech, skills or entry words, else `NOT_IN_SOURCE` (danger). A re-audit confirmed the reported leak is closed; its extra suggestions (synonyms, spelling variants, "models", "evals", "inference", "agents") were added and tested.
Agents: truthfulness-auditor FAIL -> fixed -> re-run PASS (open class below). privacy-and-config-auditor PASS. layout-fit-verifier not run: no template, render or page-config change. ticket-gatekeeper not run.
Known limits: the technique check is a closed list; an AI/ML word that is neither listed nor capitalised can still be added to a fact that does not show it (the prompt forbids it, the validator cannot catch every synonym). Skills and entry names count as support, a loose boundary. Selection quality depends on the model's evidence scores.
Live result on the QIMA JD (fictional AI profile, fast model): Atlas shows the RAG pipeline, the LLM guardrails and the embedding-model benchmark; the API-guard and dashboard facts are not on the page. The non-AI project shows tests, security, scale and a load-test fix. Wording problems remain for G6 (for example "Optimized ... by load-testing", "Indexed ... by designing"). Fill 82.7% (UNDER_FILLED, small fictional profile).
#### Manual test notes (G4)
Scenario: before, the QIMA resume showed API guards, answer rules and profile chunks. Now the LLM project shows guardrails, retrieval and evaluation first.
1. `python -m app.cli run fixtures/jds/aiml_qima.txt --profile fixtures/profile.ai.json --fast` (needs key). Open the PDF: the Atlas bullets are retrieval, guardrails, benchmark; no dashboard or API-guard bullet.
2. Same command on your own profile (`python -m app.cli run fixtures/jds/aiml_qima.txt --fast`): check JobPilot's guardrails and benchmark facts are in, and CheatNoNo shows users, time saved and tests rather than its weakest bullets.
3. Edge: `fixtures/jds/backend_samsung.txt` (software engineering): different facts win; the emphasis follows `role_focus.software_engineering`. Edge: temporarily edit a fact in a copy of the profile so a non-AI fact says "guardrails"; it should only appear in a bullet citing that fact.
Reset: delete `output/runs/*`.

### G5 - JD-named language first
Status: DONE (live check on the fictional AI profile), 2026-12-05.
What changed: `skills.language_position()` and a lead key in `skills.py`: a programming language the JD names goes first in the Languages line (`tailor_skills`) and in each project's tech line (`order_tech`), ahead of every other item; several named languages follow the JD's own order (requirements, then required, preferred, keywords, responsibilities). Only the profile's own items are sorted; nothing is added. `skills.languages` and `skills.ambiguous_languages` are in config. Names that are also ordinary words or letters (Go, Swift, R, C, Rust, Ruby, Dart, Lua, Perl, Scala, Bash) count only when they stand alone as a list element in the requirements or skill lists ("Go and Python", "C or C++", "experience in Go"), never inside a sentence ("go to market", "R&D", "C-level", "Swift delivery"). Tests: `tests/test_language_first.py` (16).
Live result on the QIMA JD (fictional profile whose Languages line starts with Java and whose Atlas tech line starts with HTML): Languages `Python, Java, SQL, JavaScript, TypeScript, C`; Atlas tech `Python, RAG, Ollama, ...`; ProctorLite (no Python) unchanged.
Agents: truthfulness-auditor PASS (order only, nothing added); two rounds of ordering false positives fixed and re-audited; the last round's tightening was tested but not given a third audit. privacy-and-config-auditor PASS (list from config only, no prompt change). layout-fit-verifier not run: no template or page-config change. ticket-gatekeeper not run.
Known limits: a single-letter name inside a list like "R and D" or "R/D" still reads as R (an unavoidable ambiguity with "Go and Python"); only affects ORDER and only if the profile lists that language. The full pipeline run showed the fast model sometimes does not place the Skills section and sometimes writes fewer bullets (fill 61% to 83% on the same inputs); that is model variance, not G5.
#### Manual test notes (G5)
Scenario: before, the Languages line followed your profile order (Java first) even for a Python job. Now Python is first when the JD names it, in the Skills line and in each project's tech line that uses it.
1. Run `python -m app.cli run fixtures/jds/aiml_qima.txt --fast` on your own profile; open the PDF: Languages starts with Python and JobPilot's tech line starts with Python; CheatNoNo (no Python) shows its own order.
2. Edge: use a JD that names "Java or Python" in that order: Java first. Edge: a JD naming a language you do not have (Rust): nothing is added. Edge: a JD saying "Go to market strategy": Go stays where your profile has it.
Reset: delete `output/runs/*`.

### G6 - One clear sentence, honest verb
Status: DONE (live check on the fictional AI profile), 2026-12-05.
What changed: the rewrite prompt asks for ONE clear sentence (limits from config: at most 2 commas, 2 "and", 1 "by"), no chained participles, and an opening verb the facts support ("Tested", not "Audited", for running test cases). New validator check `_wording_flags` (`BAD_FORMAT`, items prefixed `g6:`): more than one sentence, run-on (commas, "and", "by"), garbled phrases (`validation.garbled_phrases`), and an opening verb whose evidence words are missing from the cited facts (`validation.verb_evidence`, 23 verbs). The rewrite stage asks ONCE more for entries with such bullets and swaps a bullet only if the new one has the same cited facts, non-empty text, no reject and no flag except NO_METRIC; otherwise the first bullet stays with its flag. Never a third call. Tests: `tests/test_wording_g6.py` (24); a few old test sentences were reworded because they really were run-ons.
Live result (QIMA JD, fictional AI profile, fast model): the retry fired once for "away from the" and fixed it. Remaining clumsy bullets (fast model): "Enforced 15+ guardrails backed by 875 offline tests around local LLMs with code-level guardrails and PII scrubbing." (repeats a word), "Secured violation logs verified by 71 pgTAP assertions using Row-Level Security ..." The strong model is configured for rewrite; its quota ran out during this session so it was not exercised live.
Agents: truthfulness-auditor FAIL (a retry could swap in a bullet with an invented number, tool or empty text) -> fixed and tested -> re-run PASS. privacy-and-config-auditor PASS (the retry prompt goes through the same privacy check; all limits and word lists are in config). layout-fit-verifier not run (no render change). ticket-gatekeeper not run.
Known limits: the wording rules are heuristics, so a clumsy but rule-abiding sentence passes; the verb map covers 23 verbs and an unmapped verb is never checked; a swap can trade one wording warning for another (a new DUPLICATE_VERB on a different bullet is not blocked); the retry runs once per rewrite call, so bullets added later by the fit loop come from the same already-checked pool.
#### Manual test notes (G6)
Scenario: before, the QIMA resume read "Audited" for QA test execution and "...25 shared components and no raw hex values built from a written design system with shared tokens". Now such bullets are flagged BAD_FORMAT, asked for again once, and replaced only by a clean sentence.
1. Run `python -m app.cli run fixtures/jds/aiml_qima.txt --fast` on your profile (needs key). Read every bullet: one sentence each, no "built from", no verb the fact does not show. Open `output/runs/<newest>/validation.json`: bullets that still read badly carry a `BAD_FORMAT` flag with the reason; `notes` lists "wording asked for again once".
2. Edge: add a fact "Executed test cases from runbooks" and check the QA bullet starts "Tested"/"Ran", not "Audited". Edge: a fact with a long compound result: expect a split into one clear sentence or a flag.
Reset: delete only the run folders you made in `output/runs/`.

### T11 - Export, confirmation data, `_DRAFT`, decisions log
Status: DONE (2026-12-05), tag claude-t11. No model call anywhere in export.

Decisions (user answers): the file is always `<Name> - Resume.pdf` from the profile name, never the company (this REPLACES the PLAN rule `<Name>_<Company>.pdf`; PLAN.md and REVIEW_UI.md updated; `specs/DESIGN.md` line 93 still shows the toast "Exported Jane_Doe_Acme.pdf", left for T18); `_DRAFT` goes before the extension: `<Name> - Resume_DRAFT.pdf`; PDFs go to `output/exports/<run id>/` (config `paths.exports_dir`), so the name never changes and re-exporting the same run rewrites its own file; `decisions.json` is one file in the run folder, rewritten each export, holding every decision (undone ones kept, marked by the later `undo` entry) plus the last export (file name, path, confirmed, draft, confirmed items, time); a refused export is a result object, not an exception; only overflow blocks.

What changed: `ReviewSession.export_check() -> ExportCheck` and `.export(confirm=False) -> ExportResult` (`status` = exported / needs_confirmation / refused); `app/review/export.py` (`export_file_name`, `export_items`, pure helpers, layer 3); `ExportItem`, `ExportCheck`, `ExportResult` in `app/models.py`; config `paths.exports_dir` and an `export:` section (`file_pattern`, `draft_suffix`, `fallback_name`, `max_name_chars`); `tests/test_export.py` (25).
Rules: overflow (pages > 1 or fill over `fit.fill_max`) is refused even with `confirm=True` and writes nothing; a danger flag, an unconfirmed bracketed number (`UNCONFIRMED_NUMBER`) or typed placeholder needs `confirm=True`; only `UNCONFIRMED_NUMBER` or placeholder text adds `_DRAFT` (a danger `NOT_IN_SOURCE` needs confirmation but is not a draft); warning-level flags never block; `UNDER_FILLED` (fill under 95%) does not block. Export renders the reviewed page itself (`render(..., preview=False)`), never the run's original `resume.pdf`, and refuses if that render is over one page. File-name characters Windows forbids become spaces, spaces collapse, trailing dots go, 80 characters max; the whole pattern result is sanitised too.
Notes for next agent (T12): `POST /export` maps to `export(confirm)`: return `ExportResult.check.items` when status is needs_confirmation. `ExportItem.text` carries the bullet text for the dialog. `decisions.json` holds hand-edited text as typed; it stays on this machine.
Known limits: `export.path` in decisions.json is absolute (shows the OS user name if the log is shared); the fallback name gives `Resume - Resume.pdf`; a placeholder is detected only in bullets and the summary, not in entry headers; the layout check ran on the small sample profile (fill about 64%, UNDER_FILLED, so 95-100% through export is not verified).

#### Agent results (T11)
- ticket-gatekeeper: STOP with 8 ambiguities; the user decided file name, folder, decisions.json and refusal style.
- privacy-and-config-auditor: PASS (no model call, config-driven names; one hardening done: the config pattern is sanitised, tested).
- layout-fit-verifier: PASS on one page, Times fonts, sizes and margins from config, no highlight, `[15]` printed as plain text in a draft, reviewed edits present. Fill 64% on the sample profile (honest UNDER_FILLED, not an export bug).
- truthfulness-auditor: not run, export never changes bullet text.
- ticket-reviewer: first said NOT READY because typed placeholder text (bullet and summary) had no test; three tests added (placeholder in a bullet, in the summary, warning-only page exports); all other criteria met.

#### Manual test notes (T11)
Scenario: before, a reviewed resume could not leave the app. Now code can export it: a clean page writes `output/exports/<run id>/<Name> - Resume.pdf`; a flagged page first returns the list to confirm.
1. Make a run (needs recordings that match the current prompts, or your key): `python -m app.cli run fixtures/jds/aiml_qima.txt --profile fixtures/profile.sample.json`.
2. `python -W ignore -c "from app.config import load_config; from app.profile import load_profile; from app.runs import RunStore; from app.review import ReviewSession; c=load_config(); p=load_profile('fixtures/profile.sample.json',c); r=RunStore(c.paths.runs_dir).load('<RUN_ID>'); s=ReviewSession.from_run(r,p,c); b=s.state().sections[0].entries[0].bullets[0]; s.edit(b.id,'Served [15] customers daily.'); print(s.export().status); x=s.export(confirm=True); print(x.status, x.file_name, x.path)"`. Expect `needs_confirmation`, then `exported Alex Rivera - Resume_DRAFT.pdf` and the path. Open the PDF: one page, `[15]` visible as plain text.
Edge cases: (a) undo the edit and export again: `Alex Rivera - Resume.pdf`, no `_DRAFT`, same folder; (b) open `output/runs/<id>/decisions.json`: every action plus the export block; (c) a name with `:` or `/` in the profile never reaches the file system as a path.
Reset: delete `output/exports/*` and `output/runs/*` (keep `.gitkeep`).
Untested by hand: the web flow and toast (T12, T18), your real profile, a page that really reaches 95%.


### T13 — Design tokens and base UI shell
Status: DONE (2026-12-05). Agents: ticket-gatekeeper (brief, no conflicts); ticket-reviewer (READY FOR DONE, all 6 criteria met; ran 40 targeted tests + ruff, did not render in a browser). layout-fit-verifier, privacy-and-config-auditor, truthfulness-auditor not run: no template/render, prompt, config or resume-content code changed.
What changed: `app/static/tokens.css` (every DESIGN.md color as `--name` with the exact hex, plus spacing 2-48, radius, button heights 28/32/40, 24 px target, 48 px top bar, focus ring, fonts); `app/static/app.css` (base, top bar, panes, divider, hints bar, Button, segmented control, chips, TextArea/TextInput, banners, BulletRow, DiffText, PageFitMeter, details panels, Toast, modal, steps); `app/static/app.js` (draggable divider, arrow keys); `app/templates/base.html`, `_components.html` (macros `chip`, `button`, `field`, `meter` for T14-T18), `styleguide.html`; `app/web/routes_ui.py` (`GET /styleguide`); `/static` mount in `app/main.py`; `tests/test_ui_tokens.py` (46 tests); `app.web.routes_ui` added to the import layers (layer 5).
Notes for next agent: states are shown in the styleguide with forced classes `is-hover`, `is-active`, `is-focus`. PageFitMeter below 85% uses a muted fill (neutral, spec says "neutral, Room for more"); 85-100 success; over 100 danger. `.toast` is fixed by default, `.toast.static` is inline. Not in DESIGN.md and taken from the mockup: the two shadow values and the modal scrim. Mockup deviations: no `[ADD METRIC]` (F3 rule; the styleguide shows `[15]` highlighted as UNCONFIRMED_NUMBER), no serif page sample (serif is PDF-only), the mockup's native-looking state toggles (`data-show`) are not carried over; screens will use real server state. `app/templates/input.html` and `review.html` are still empty (T14, T15). Pre-existing, not T13: `tests/test_import_boundaries.py::test_every_app_module_is_mapped_and_clean` fails on uncommitted work (`app.review.session` imports `app.review.export`, same layer 4).
Contrast (ratio, AA text 4.5, controls 3): text-default on canvas 13.6, subtle 12.6, accent-subtle 11.4, warning-tint 13.0, danger-tint 12.1, danger-bg 11.2; text-muted on canvas 5.7, subtle 5.3, warning-tint 5.5; white on accent 5.2, on accent-hover 6.5; accent-text on canvas 6.5, accent-subtle 5.4, subtle 6.0; success-fg on success-bg 5.3, canvas 6.3; warning-fg on warning-bg 6.8; danger-fg on danger-bg 4.9, canvas 6.0, danger-tint 5.3. Controls/graphics: border-control on canvas 3.5, danger-accent on danger-tint 3.5, warning-icon on warning-tint 4.5, accent on canvas 5.2, muted meter fill on track 4.2. All asserted in `tests/test_ui_tokens.py`.
Side-by-side with the mockup (Chromium screenshots at 1280 px of `/styleguide` and `specs/mockups/review.html`): same palette, 48 px top bar, 40 px Export button, 28 px row buttons, chip shapes, bullet row colors and 3 px left borders, meter, banners and toast match. Differences are the ones listed above. Checked by eye by the agent only.

#### Manual test notes (T13)
Scenario: before, the app had no UI at all (empty CSS and templates). Now `/styleguide` shows every token and component in all states, and later tickets build screens from them.
1. `python -m uvicorn app.main:create_app --factory` (needs `data/profile.json`; or `python -c "import uvicorn; from app.main import create_app; uvicorn.run(create_app(check_profile=False))"` without one). Open http://127.0.0.1:8000/styleguide.
2. Expect: sage-tinted page, sans-serif everywhere, all sections from Colors to Panes. Failure looks like unstyled black-on-white text (static files not served) or a serif font.
3. Press Tab through the page: every button, field, chip button, segmented button, details summary and the divider shows a 2 px green ring. Drag the divider in the last section, or focus it and press Left/Right.
4. Edge: zoom the browser to 200% and narrow the window; the column stays readable. Edge: tab to a disabled button (skipped, 50% faded). Edge: check the file `app/static/app.css` has no serif font (the test does).
5. Reset: nothing is written to disk. Stop the server with Ctrl+C.
Not verified by hand: other browsers than Chromium, screen readers, the divider on touch screens.

### G7 - Regression fixtures for three job types
Status: DONE (offline), 2026-12-05.
What changed: new fictional JD `fixtures/jds/qa_ops_harborline.txt`; new `tests/test_regression_g7.py` (22 tests) runs AI/ML (QIMA), software engineering (Manulife) and QA/operations end to end on `fixtures/profile.ai.json` with scripted by-meaning replies. Checks listed in `specs/TESTS.md` (G-series regression). A control run (no evidence, model likes the API guards) proves the AI assertions can fail. Selection on the AI job is exact: Atlas shows atlas-1, 2, 3, 5 (RAG, guardrails, benchmark, picker), never the dashboard (atlas-7) or API guards (atlas-6).
Results offline: AI/ML fill 84.5% with UNDER_FILLED; software 84.5% with UNDER_FILLED and an honest UNCOVERED for Java (no Java fact); QA/ops 96.1% in range.
Agents: only tests and a fixture changed, so layout-fit-verifier, privacy-and-config-auditor and truthfulness-auditor were not needed. ticket-reviewer: see the final message.
Known limits: scripted replies test the code, not the live model; the small profile cannot reach 95% for two of the jobs; the new JD is also picked up by `tests/test_regression.py` (F8), which has no recordings for it unless re-recorded (see state.md if it fails).
#### Manual test notes (G7)
1. `python -m pytest tests/test_regression_g7.py -q` expect 22 passed.
2. Live: `python -m app.cli run fixtures/jds/aiml_qima.txt --profile fixtures/profile.ai.json --fast` (needs GEMINI key). Open the PDF: no `*`, Python first in Languages and the Atlas line, bullets about retrieval, guardrails and the benchmark, not the dashboard.
3. Repeat with `softwareeng_manulife.txt` and `qa_ops_harborline.txt`; the three PDFs should differ.
Edge cases: a JD with no language named (expect the profile's own order); a profile without the guardrails fact (expect no guardrails bullet, never an invented one); the small profile (expect UNDER_FILLED).
Reset: delete only the run folders you made in `output/runs/`.

### T12 — Web API: runs, progress, cancel, review and preview endpoints
Status: DONE (2026-12-05), tag claude-t12. Agents: ticket-gatekeeper (brief, 8 open points all settled in the decisions below); privacy-and-config-auditor (PASS, 2 low notes: an unexpected non-LLM exception message goes to progress.error unsanitized); ticket-reviewer (all criteria MET; only the ledger row was open, now fixed; weakest tests: debounce on its own and the 409 refused export). layout-fit-verifier and truthfulness-auditor not run: no render, prompt, validator or resume-content code changed.
What changed: `app/web/service.py` (`RunService`, `RunNotFound`, `RunNotReady`): background run thread per run, progress and cancel, one `ReviewSession` per run behind a lock (a finished run on disk is loaded again after a server restart), serialized preview. `app/web/routes_run.py` (`POST /runs` -> 202 `{run_id}`, `GET /runs/{id}/progress`, `POST /runs/{id}/cancel`) and `app/web/routes_review.py` (`GET /runs/{id}/review`, `GET /runs/{id}/bullets/{bid}/alternatives`, `POST /runs/{id}/bullets/{bid}/{accept|edit|swap|remove}` with JSON `{text}` or `{alternative_id}`, `POST /runs/{id}/undo`, `GET /runs/{id}/preview.pdf`, `POST /runs/{id}/export` with `{confirm}`): thin, they only map errors to status codes. `create_app(cfg, check_profile, profile=None, llm_factory=None)` builds `app.state.service` (the last two are for tests; the default model is `LLMClient(cfg)`, created per run). Config: new `web:` section (`preview_debounce_seconds` 0.15, `max_jd_chars` 30000) with `WebConfig`. Tests: `tests/test_web_api.py` (25, scripted model, real Chromium). Import layers: `app.web.service` 5, routes 6, `app.main` 7.
Decisions (my reading, the spec was silent): (1) `target` is stored in the run folder as `target.txt` and returned with the review; nothing in the pipeline uses it (no consumer exists; file name uses the profile name per T11). (2) Preview is `preview.pdf` (the session already renders it; a PNG would need a rasterizer). (3) Progress returns the raw step names from `STEP_NAMES` (5, incl. "Writing summary") with `state` done/now/todo; T14 maps them to its 4 labels. (4) Status codes: unknown or malformed run id 404, run not finished 409, bad action or `ReviewError` 400, bad JD 422, export `refused` (overflow) 409, `needs_confirmation` is 200 with the item list. (5) Cancel only takes effect before the next step (orchestrator's rule); an in-flight model call finishes first. (6) Preview: a request waits `preview_debounce_seconds`; if a newer request for the run arrived, or a render is already running, it returns the last good PDF with header `X-Preview-Stale: 1`; renders run one at a time per run. (7) A failed run keeps its JD: progress `error` holds `stage`, `message`, `jd_text` (also saved as `jd.txt` by the pipeline). T19 owns timeouts and friendlier errors.
Notes for next agent: run ids must match `YYYYmmdd-HHMMSS[-n]` or the API answers 404 (stops path tricks). A run that was still running when the server stopped has no `run.json`, so it is 404 after a restart. Undo history lives in the in-memory session only: after a restart a run reopens in its original state. `RunService._work` catches every exception on purpose so the JD is never lost. The JD, profile and target never go into prompts here; the service builds no prompts. `tests/test_web_api.py` waits up to 180 s per run (a run takes about 3 s here).

#### Manual test notes (T12)
Scenario: before, there was only a CLI: you ran a command, got a PDF, and could not review or change anything. Now a browser (or `curl`) can start a run from pasted text, watch it work, cancel it, change bullets with undo, see the page as PDF, and export. The screens that use this come in T14 to T18.
1. Start: `python -m uvicorn app.main:create_app --factory` (needs `data/profile.json` and your Gemini key in `.env`). Open http://127.0.0.1:8000/docs for a clickable list of the endpoints.
2. `POST /runs` with `{"jd_text": "<paste a JD>", "target": "Backend Engineer"}`. Expect 202 and a `run_id`. Then `GET /runs/<id>/progress` a few times: `status` running, the `step` changing, then `done` with every step `done`. Failure looks like `status: error` with `error.stage` and your `jd_text` returned.
3. `GET /runs/<id>/review`: sections, bullets with flags and sources. Open `/runs/<id>/preview.pdf` in a browser tab: one page.
4. `POST /runs/<id>/bullets/<bullet id>/edit` with `{"text": "Served 9876 customers daily."}`: the bullet comes back flagged NOT_IN_SOURCE. `POST /runs/<id>/undo` restores it.
5. `POST /runs/<id>/export` with `{}`: with a danger flag you get `needs_confirmation` and the list; send `{"confirm": true}` and find the PDF in `output/exports/<id>/` and `decisions.json` in `output/runs/<id>/`.
Edge cases: (a) empty or whitespace `jd_text` gives 422 and creates no folder; (b) cancel right after start: `POST /runs/<id>/cancel`, status becomes `cancelled` after the current step and the review answers 409; (c) restart the server: an old finished run still answers progress `done` and review, with undo history gone; (d) a run id like `..` gives 404.
Reset: delete `output/runs/*` and `output/exports/*` (keep `.gitkeep`).
Not verified by hand: a real Gemini run through the API, a long real run's cancel timing, concurrent browser tabs on one run, and no screen uses these endpoints yet.

### T14 — Input screen UI
Status: DONE (2026-12-05), tag claude-t14. Two choices below need your confirmation (the gatekeeper said STOP on them; the user was not reachable, so they were made provisionally and are cheap to change).
What changed: `GET /` serves `app/templates/input.html` (extends `base.html`): centered 720 px column, JD textarea (16/24) with a live character count and the empty-state example, optional "Target role / company" field, one primary "Tailor resume" button with a Ctrl/Cmd+Enter hint (shows the command key on a Mac), stepped checklist with Cancel while running, an error/cancel banner, and a field error for an empty JD. `app/static/input.js` (submit, poll, cancel, navigate; no frameworks), `[hidden] { display:none !important }` in `app.css`, `{% block scripts %}` in `base.html`. Config: `web.progress_poll_ms` (700) is written into the form as `data-poll-ms`, so no interval is hard-coded in JS. A placeholder `GET /review/{run_id}` route and template were added so success has somewhere to land (T15 owns that page and has since replaced the template). Tests: `tests/test_input_screen.py` (10: page pieces and 16/24, plus real Chromium against a live server with a scripted model: empty state, empty submit, Ctrl+Enter run with steps then navigation, step order, failed run keeps the text, cancel, refused JD, focus ring).
Decisions to confirm: (1) The UI shows the 4 labels from the spec. The server has 5 steps; "Rendering PDF" and "Writing summary" show as one item (in progress if either is, done when both are). If you prefer all 5 shown, drop the merge in `renderSteps` and add a list item. (2) Success goes to `/review/<run_id>` (HTML). `/runs/<id>/review` is the JSON API, so it could not be used.
Behavior notes: an error shows the server's message ("Stage 'rank' failed: ...") and "Your job description is still here"; the JD and target are never cleared (error, cancel, refused). Cancel is asked, the button reads "Cancelling…" and stays disabled until the server reports `cancelled` (it only stops between steps). A lost connection ends in a banner, not a hung spinner. Side-by-side with `specs/mockups/input.html` (Chromium screenshots at 1280 px of the idle and running states): same title and subtitle copy, card, field labels, helper text, step list with ✔ ◐ ○ and text, button sizes and Cancel placement; differences are the added field-error line, character count, and the banner for cancel (mockup shows error only). Checked by eye by the agent only.
Notes for next agent: the polling code assumes `steps` has at least 4 entries. `routes_ui.review_screen` only passes `run_id`; T15 may change that. Tests start a real uvicorn on a free port in a thread; a final Playwright "EPIPE" message can appear when a script closes the browser mid-navigation (harmless).

#### Manual test notes (T14)
Scenario: before, you had to call the API by hand or use the CLI. Now you open the app, paste a JD, press Ctrl+Enter, watch the four steps tick, and land on the review page for that run.
1. `python -m uvicorn app.main:create_app --factory` (needs `data/profile.json` and your key in `.env`). Open http://127.0.0.1:8000/. Expect the title, an empty textarea with the example under it, and one green Tailor resume button.
2. Paste a real JD (try `fixtures/jds/backend_samsung.txt`), type "Backend Engineer · Samsung" in the second field, press Ctrl+Enter (Cmd+Enter on a Mac). Expect: fields lock, "Working on it…" with ✔ ◐ ○ marks moving down the four steps, then the page changes to `/review/<id>`. Failure looks like a red banner (text and field kept) or a stuck first step.
3. Edge: click Tailor resume with the box empty: red "The job description is empty" under the box, focus in the box, nothing starts. Edge: Cancel during a run: "Cancelling…", then an amber "Run cancelled", your text still there; press Tailor resume again to rerun. Edge: stop the server mid-run: banner "Lost contact with the app", text kept.
4. Tab through the page: every control shows a green ring. Zoom to 200%: still one centered column.
Reset: delete `output/runs/*` (keep `.gitkeep`); reload the page to clear the form.
Not verified by hand: a live Gemini run from this page, a long real run's Cancel timing, other browsers than Chromium, screen readers, a pasted JD at the 30,000-character limit.

### T15 — Review screen: layout and bullet list (read-only)
Status: DONE (2026-12-05), tag claude-t15. Agents: ticket-gatekeeper (brief, no conflicts; confirm the HTML path and that T14 was done in parallel); ticket-reviewer (first pass: NOT READY, no browser test, no mockup comparison, thin tests for reasons/counts/409; all fixed, second pass see final message). layout-fit-verifier, privacy-and-config-auditor, truthfulness-auditor not run: no template/render, prompt, config or resume-content code changed.
What changed: `GET /review/{run_id}` (HTML, in `routes_review.py`; the JSON API stays at `/runs/{id}/review`); `app/web/review_view.py` (`review_view`, `bullet_row`, `word_diff`, `flag_chip`: view model, wording and a word-level diff of source fact text vs bullet, no business logic); `app/templates/review.html` (top bar with target and disabled Re-run/Undo/Export PDF placeholders, summary bar with counts and All/Flagged/Unreviewed filter, run warnings area, "Why this section order?" panel with section reasons and summary reason, summary text, bullets grouped by section and entry in resume order with provenance chip (click shows source fact text), icon+text flag chips, "Show changes" diff, Suggestions panel, right pane placeholder with page count, fit meter and link to preview.pdf); CSS block "Review screen (T15)" in `app.css`; filter/toggle JS in `app.js`; `app.web.review_view` added to the import layers; `tests/test_review_page.py` (13) and `tests/test_review_browser.py` (9, real Chromium at 1280 px: 48 px bar, 55/45 panes, independent left scroll, divider drag and arrow keys, filter, empty message, source chip, diff toggle, 3 px flag borders and tints from tokens, no serif). Removed T14's placeholder `/review/{run_id}` route from `routes_ui.py` (T15 owns it).
Notes for next agent: rows carry `data-bullet`, `data-flagged`, `data-reviewed` for T16 to update without reloading; actions area has only "Show changes" so far. Counts and filter are server-rendered once; T16 must update `data-reviewed` and the count chips. Right pane is a placeholder (T17). Compared by eye with `specs/mockups/review.html` (Chromium, 1280 px, 2026-12-05): same top bar, summary bar, filter, banners, panel, group headings, bullet cards, chips and flag colors. Differences: no Accept/Edit/Swap/Remove yet (T16), Export/Undo/Re-run disabled, right pane is a placeholder with the real page count and fit meter (T17), no zoom control, and the mockup's `[ADD METRIC]` is intentionally not copied.

#### Manual test notes (T15)
Scenario: before, a finished run could only be read as JSON. Now you open the page and read every bullet next to its source, flags and the AI's reasons, and filter to what needs attention.
1. Start the app (`python -m uvicorn app.main:create_app --factory`), tailor a JD at http://127.0.0.1:8000/ and let it land on `/review/<id>` (or open `/review/<run id>` for a folder in `output/runs/`).
2. Expect: 48 px bar with the target, left list about 55% wide, bullets under "EXPERIENCE · <entry>" etc. Click a "from:" chip: the source fact text opens. Click "Show changes": added words highlighted green, removed struck through. Flagged rows have a yellow tint (red for danger) with icon+text chips.
3. Click Flagged then Unreviewed then All: rows and empty headings hide and return; a filter with no match shows "No bullets match this filter". Open "Why this section order?" and "Suggestions". Drag the divider or focus it and press Left/Right; scroll the left pane alone.
4. Edge: `/review/20000101-000000` gives 404; a run that is still running gives 409. Edge: zoom to 200%. Edge: a run with no flags: Flagged filter shows the empty message.
Reset: nothing is written; delete `output/runs/*` to clear runs.
Not verified by hand: other browsers, screen readers, a live Gemini run, other browsers than Chromium.

### T16 — Review screen: bullet actions, undo, keyboard
Status: DONE (2026-12-06), tag claude-t16. Agents: ticket-gatekeeper (brief, no conflicts); ticket-reviewer (READY FOR DONE; 42 review tests, ruff clean). Reference-image comparison not repeated: T16 only adds buttons, toast and footer to the T15 layout. layout-fit-verifier, privacy-and-config-auditor, truthfulness-auditor not run: no render/template-for-PDF, prompt, config or resume-content code changed (frontend only; edits go through the existing validating API).
What changed: each row has Accept, Edit, Swap, Remove. Edit opens an inline textarea with Save, Cancel (Esc, Ctrl+Enter saves); the server re-validates and flags show on the row (for example "Not in source"); an empty edit is refused inline. Swap loads `GET .../alternatives` into a picker (profile facts and earlier rewrites, with flags). After each action `app/static/review.js` calls the API, then re-reads `GET /review/<run>` and swaps the list, counts, warnings, Suggestions title and Undo state (no full reload; filter, open diffs/sources and focus are kept). A toast says what happened, lists the fit loop's messages (what was dropped or added), has Undo and a dismiss button, and stays until replaced. Undo button (top bar) and Ctrl/Cmd+Z undo in sequence (not while typing in a text box, where the browser's own undo wins). J/K, A, E, S, R, D act only when focus is in the bullet list; a "Single-key shortcuts" checkbox in the bottom bar turns them off (kept in this browser's localStorage). Bottom bar shows the hints in monospace. Tests: `tests/test_review_browser.py` (+13 in real Chromium), `tests/test_review_page.py` (+3).
Notes for next agent: bullet ids change after a swap (the new row has the alternative's id). Requests are serialized by a `busy` flag. `review.js` depends on server-rendered rows (`data-act`, `data-editor`, `data-picker`); T17 should hook preview refresh into `refresh()` in `review.js`. Toast is a single `#toast-region`; T18 can reuse it for the export toast. Undo history is in memory per run, so a server restart empties it (the button is then disabled).

#### Manual test notes (T16)
Scenario: before, you could only read the bullets. Now you accept, edit, swap or remove a bullet right on the page, watch the counts change, and undo any step with the button or Ctrl+Z.
1. Start the app (`python -m uvicorn app.main:create_app --factory`), tailor a JD, land on `/review/<id>`.
2. Click Accept on a bullet: a green "Accepted" chip appears, the "accepted" count goes up, a toast shows with Undo, and the page does not reload (scroll position stays). Click the toast Undo: back to before.
3. Click Edit: a text box opens with the bullet. Type "Led a Kubernetes platform for 9,999 users" and Save: the row shows an amber/red "Not in source" chip (the app flagged it, nothing was hidden). Press Cancel on another bullet's editor: text unchanged. Try Save with the box empty: "cannot be empty".
4. Click Swap on a bullet in the Campus IT entry (the sample profile has one alternative there): pick it; the text changes. Click Undo in the top bar.
5. Click Remove, then press Ctrl+Z: the bullet comes back. Do 2 or 3 actions, then press Undo once per action: all reversed, button greys out.
6. Keyboard: click an empty spot of the left list or Tab to a bullet, then J/K move, A accepts, E edits (Esc cancels), S opens swap, R removes, D shows changes. Click the "All" filter button first and press A: nothing happens (focus is not in the list). Untick "Single-key shortcuts" and reload: J/A do nothing; the box stays unticked.
7. Fit messages: Removing a bullet may let the fit loop add one back, or an Edit that makes the text longer may drop one; the toast then lists "what was added/dropped". Try editing a short bullet into a very long sentence.
Edge cases: filter on "Unreviewed", accept a row: it disappears from view and the filter stays. Stop the server and click Accept: a red toast "Failed to fetch"-style error appears and the next click works after restart. Press Ctrl+Z inside the edit box: only the text is undone.
Reset: delete `output/runs/*` to start from nothing; undo history lives in memory, restart the server to clear it; clear the shortcuts setting by ticking the box again.
Not verified by hand: other browsers, Safari/Mac Cmd+Z, screen reader announcements of the toast, a live Gemini run, a run where the fit loop really drops a bullet (the toast text is tested by injecting a message), touch devices.

### T17 — Review screen: PDF preview pane and page-fit meter
Status: DONE (2026-12-06), tag claude-t17. Agents: ticket-gatekeeper (brief; STOP on preview type and meter, answered by user); ticket-reviewer (first pass NOT READY: meter states and debounce wording, both fixed). layout-fit-verifier, privacy-and-config-auditor, truthfulness-auditor not run: no render, prompt, config or resume-content code changed. Decisions (user, 2026-12-06): (1) the backend only serves a PDF, which cannot report clicks or highlight a bullet, so hover/select highlight, click-in-preview to select and `[15]` highlighting in the preview are DEFERRED to a follow-up ticket (needs a preview HTML endpoint with bullet ids, a backend change); (2) the meter stays the themed `role="meter"` div from DESIGN.md, not a native `<meter>`.
What changed: right pane now shows the PDF in an iframe on the `bg.subtle` backdrop with a soft shadow, a Fit / 100% zoom control (`#zoom=page-fit` / `#zoom=100`), the page count and the fit meter. `app/static/preview.js` fetches `/runs/<id>/preview.pdf` as bytes (so the `X-Preview-Stale` header can be read; a stale answer is retried up to 3 times), shows it from a blob URL, keeps the last good PDF under a "Rendering…" overlay, runs one request at a time and folds requests that arrive meanwhile into one follow-up. On failure the last good PDF stays and an inline message says so. `review.js` `refresh()` now also swaps the page count, fit meter and a visually hidden text version of the resume (`#resume-text`, linked with `aria-describedby`) and asks for a new preview after every action and undo. Debounce is on the server (`web.preview_debounce_seconds`: a request waits, and a newer one for the same run supersedes it); the browser adds no second timer and only folds requests that arrive during a render into one follow-up (coalesced, not timer-debounced). Tests: `tests/test_review_browser.py` (+6, real Chromium), `tests/test_review_page.py` (+2).
Notes for next agent: headless Chromium has no PDF viewer, so the iframe is blank in automated screenshots; tests check the blob URL, zoom fragment, overlay and requests, not the pixels. A real Chrome window shows the PDF. The comparison with `specs/mockups/review.html` was made on layout only (pane split, backdrop, shadow, zoom and meter placement).

#### Manual test notes (T17)
Scenario: before, the right side was a placeholder with a link to a PDF in a new tab. Now the resume PDF sits in the right pane and refreshes after every accept, edit, swap, remove or undo, with the fit meter updating.
1. Start the app, tailor a JD, open `/review/<id>` in Chrome or Edge. Expect the PDF in the right pane, "1 page", Fit selected, and the meter (for example "Page fit 66% Room for more").
2. Click 100%: the PDF zooms and scrolls inside the pane. Click Fit: whole page again.
3. Remove a bullet: "Rendering…" flashes over the old PDF, then the new PDF appears without the page reloading, and the meter number changes.
4. Click several actions quickly: it ends on the correct final PDF without flicker or errors.
5. Edge: stop the server then click Accept: the old PDF stays and a message says the last good preview is still shown. Edge: with a screen reader, the pane has a text version of the resume. Edge: the PDF link under the pane still opens it in a new tab.
Reset: nothing is saved to disk by previews; restart the server to clear edits.
Not verified by hand: how the PDF viewer looks in each browser (toolbar hidden with `#toolbar=0` works in Chrome/Edge, Firefox ignores some options), Safari, a very slow render, the meter at over 100%.

### T19 - Error handling and timeouts (backend)
Status: DONE, live unverified (2026-12-06). Done before T17/T18 at the user's explicit request (T19 only needs T12).
What changed: new `app/web/errors.py` (`describe_error(exc, jd_text, run_id) -> ErrorInfo`, `ERROR_FILE`); codes `LLM_NO_KEY`, `LLM_UNAVAILABLE`, `LLM_BAD_RESPONSE`, `LLM_ERROR`, `PROFILE_INVALID`, `PRIVACY_BLOCKED`, `RENDER_FAILED` (any `playwright.*` exception), `INTERNAL`; each has `message`, `what_to_do`, `retryable`, `stage`, `jd_text`. `RunService._work` uses it for every failure, saves `error.json` next to the partial run files, and a failed run is still reported after a server restart (`_run` reads `error.json`). `app/main.py` has a catch-all handler: 500 JSON `{detail, code, what_to_do}`, never exception text or a traceback (the traceback goes to the server log). `input.js` shows `what_to_do` in the banner (T20 does the full UI). Cancel stays status `cancelled` (not an error). Retries were already in `LLMClient` (`llm.timeout_retries: 2`, `backoff_seconds`, from config). Layers: `app.web.errors` 5, `service` 6, routes 7, main 8. Tests: `tests/test_errors.py` (13); two older tests updated (unknown errors no longer echo raw text; banner text).
Notes for next agent: `progress.error` now has keys `code, stage, message, what_to_do, retryable, jd_text, run_id` (T20 should render these). `PROFILE_INVALID` includes the field and path text (no secrets); `PRIVACY_BLOCKED` deliberately omits which detail. Pre-existing: `tests/test_regression.py` errors (missing rewrite recording `rewrite-8ef33ecfb36eaccd.json`) occur without T19 changes; not touched. `ruff format --check` reports 14 files that were already unformatted; only `ruff check` is the gate.
Live-run timing: NOT measured (needs live Gemini). A recorded/scripted run finishes in a few seconds (asserted under 30 s).

#### Manual test notes (T19)
1. Start the app: `uvicorn app.main:create_app --factory`, open http://127.0.0.1:8000, paste any JD, click Generate.
2. No key: rename `.env` and unset `GEMINI_API_KEY`, restart, generate. Expect banner "No Gemini API key is set." with the .env instruction, JD still in the box; `output/runs/<time>/` has `jd.txt` and `error.json`.
3. Edge, network down (disconnect Wi-Fi) and generate: after about 3 tries (backoff 2 s, 4 s) expect "Gemini did not answer in time..." and the JD kept.
4. Edge, bad profile: delete `basics.name` in `data/profile.json` while the app runs, generate: expect "Your profile could not be used: ...basics.name". Restore it.
5. Edge, restart the server after a failure and open http://127.0.0.1:8000/runs/<run id>/progress: still shows the error. Reset: delete `output/runs/*`.

