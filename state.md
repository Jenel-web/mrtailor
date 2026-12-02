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
| T05 | Validator and flags | backend | T02 | TODO | | |
| T06 | LLM client and `parse_jd` stage | backend | T01 | TODO | | |
| T07 | `rank` stage and code-based selection | backend | T02, T06 | TODO | | |
| T08 | `rewrite` stage and privacy check | backend | T02, T05, T06, T07 | TODO | | |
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

