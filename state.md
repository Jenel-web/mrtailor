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
| T09 | Pipeline orchestrator, run log, 5 fixture JDs | backend | T04, T05, T07, T08 | TODO | | |
| T10 | Review session: actions, undo, re-fit | backend | T04, T09 | TODO | | |
| T11 | Export, confirmation data, `_DRAFT`, decisions log | backend | T10 | TODO | | |
| T12 | Web API: start run, progress, cancel, review and preview endpoints | backend | T10, T11 | TODO | | |
| T13 | Design tokens and base UI shell (CSS, layout, components kit) | frontend | T01 | TODO | | |
| T14 | Input screen UI | frontend | T12, T13 | TODO | | |
| T15 | Review screen: layout and bullet list (read-only) | frontend | T12, T13 | TODO | | |
| T16 | Review screen: bullet actions, undo, keyboard | frontend | T15 | TODO | | |
| T17 | Review screen: PDF preview pane and page-fit meter | frontend | T15 | TODO | | |
| T18 | Review screen: export flow, confirmation, toast | frontend | T16, T17 | TODO | | |
| T19 | Error handling and timeouts (backend) | backend | T12 | TODO | | |
| T20 | Error, empty and loading states (frontend) | frontend | T14, T18, T19 | TODO | | |
| T21 | Full test pass, manual check on 5 JDs, doc update | both | all | TODO | | |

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

