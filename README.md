# Mr. Tailor

**Tailor a resume to a job description without letting an AI lie for you.**

Mr. Tailor is a local web app. You keep one profile of everything you have done (experience, projects, education, skills). You paste a job description (JD). The app picks the content that matches the job, rewrites it in a strict format, and produces a **one-page, Harvard-style resume PDF**. You review and approve every bullet before anything is exported.

> It is a single-user tool that runs on your machine. It never touches job sites, application forms or any browser other than its own UI.

---

## Table of contents

1. [The problem](#the-problem)
2. [Why this was built](#why-this-was-built)
3. [Our approach](#our-approach)
4. [How it works](#how-it-works)
5. [The rules the app enforces](#the-rules-the-app-enforces)
6. [Review and export](#review-and-export)
7. [Project status](#project-status)
8. [Getting started](#getting-started)
9. [Writing your profile](#writing-your-profile)
10. [Configuration](#configuration)
11. [Command-line runner](#command-line-runner)
12. [Web API](#web-api)
13. [Repository layout](#repository-layout)
14. [Testing](#testing)
15. [Privacy](#privacy)
16. [Non-goals](#non-goals)
17. [Further reading](#further-reading)

---

## The problem

Applying for jobs forces a bad choice.

- **A generic resume gets fewer interviews.** Recruiters and applicant-tracking systems look for the keywords and experience that match the posting. A resume that lists everything in the same order for every job buries the relevant parts.
- **Tailoring by hand is slow.** Re-reading a JD, deciding which projects to lead with, rewording bullets, and then fighting the layout to keep it on one page can take an hour per application. Most people stop doing it after the first few.
- **Generic AI tools fix the speed and break the trust.** Paste a resume and a JD into a chatbot and it will happily add the skills the JD asks for, round "improved performance" into "improved performance by 40%", and invent a tool you never used. On a resume that is a false claim, and it is the kind that surfaces in an interview.
- **One-page layout is its own chore.** Harvard-style resumes are strict: one page, fixed fonts, fixed margins, a specific bullet style. Editing text in a word processor until it fills the page without spilling is tedious and fragile.

## Why this was built

The author is a fresh graduate with real experience and projects, applying to many roles of different kinds (AI/ML, software engineering, QA and operations). Each type of role cares about different things in the same body of work. The author wanted:

1. a resume tailored to each JD in about a minute, not an hour;
2. a hard guarantee that **nothing on the page is missing from their own records**;
3. a human check before anything goes out, because the cost of one false line is high.

The same problem applies to other new graduates who already have experience and projects but no time to rewrite their resume for every posting. That is the intended next audience once the tool is solid for its author.

## Our approach

The core idea: **the AI scores and phrases, code decides and verifies.**

A language model is good at understanding a JD and writing a clean sentence. It is bad at being constrained. So the design takes away everything it should not control.

| Principle | What it means in practice |
|---|---|
| **Closed world of facts** | The model sees only the facts in your profile. It may select, reorder and reword. It may not add skills, employers, tools, dates or numbers. |
| **Every bullet cites its source** | Each generated bullet carries the IDs of the profile facts it came from. Uncited output is rejected. |
| **Code selects, AI scores** | The model rates how relevant each fact is to each JD requirement. Plain code then picks entries and bullets (by JD coverage, within fixed limits). The model cannot choose to include something the code would not. |
| **Deterministic validation** | A non-AI validator re-checks every bullet: cited facts exist, every number appears in the source, every tool name is sourced, the verb matches the real action, the format is right. |
| **No fake numbers** | If a fact has no metric, the bullet is written without one and flagged `NO_METRIC`. The app never writes `[ADD METRIC]` or any placeholder into the resume. |
| **Layout is config, not AI** | Fonts, margins and sizes are fixed in `config.yaml`. Only the content changes to fit the page, through a fit loop that measures the real rendered page. |
| **Human in the loop** | Nothing is exported until you have reviewed it. Flags warn, they do not hide problems, and anything unconfirmed marks the file `_DRAFT`. |
| **Private by construction** | Phone, email and links never go into a prompt. They are inserted into the PDF at render time. |
| **Local and file-based** | JSON profile, local files, no database, no accounts, no hosting. |

When a requirement in the JD is not covered by your profile, the app reports it as uncovered. It does **not** paper over the gap with invented content.

## How it works

Five stages, each its own module with typed input and output, so each can be tested and fixed on its own. State passes between stages as JSON and is saved to a run log.

```
JD text -> 1 parse_jd -> 2 rank -> 3 rewrite -> 4 validate -> 5 render + fit -> review -> export
              (AI)      (AI+code)     (AI)        (code)          (code)
```

1. **`parse_jd` (AI).** Turns the pasted text into structured data: role, role type, required and preferred skills, keywords, responsibilities and weighted requirements (with related concepts used only for matching, never written into the resume).
2. **`rank` (AI + code).** The model scores each profile fact against each requirement by meaning, not just keyword overlap, and proposes the section order and whether a Summary helps. Code then selects entries and bullets greedily by *coverage* (the next bullet that adds the most uncovered, high-weight requirements), with a penalty for repeating a skill already shown. Skills are reordered by relevance. A coverage report lists what is and is not covered, and raises `WEAK_COVERAGE` when it is thin.
3. **`rewrite` (AI).** Rewrites each selected bullet in a strict format from its cited facts and trimmed README evidence. Anything the model wanted to say but could not source goes into a `suggestions` list instead of the resume. The Summary is a separate final call, written from what is actually on the page.
4. **`validate` (code, no AI).** Checks citations, numbers, tool names, summary claims, verbs, length and duplicates, and attaches flags. A bullet with a bad citation is regenerated once.
5. **`render + fit` (code).** Renders HTML/CSS and prints it to PDF with Playwright (headless Chromium). The same render measures how full the page is. The fit loop (max 8 iterations) removes the lowest-ranked content if the page overflows and adds the best unused content if it is under 95% full. Only entry spacing may flex, within a configured range.

### Run log

Every run saves to `output/runs/<timestamp>/`: `jd.txt`, `parsed_jd.json`, `ranking.json`, `rewrite.json`, `validation.json`, `coverage.json`, `resume.html`, `resume.pdf`, and `decisions.json` (your review actions). Nothing is a black box: you can see exactly why a bullet is there.

## The rules the app enforces

These are the non-negotiables. The full list is in [`specs/GUARDRAILS.md`](specs/GUARDRAILS.md).

**Page**
- US Letter, exactly one page, single column, Times-style serif.
- Content fills at least 95% of the usable height and never more than 100%.
- No columns, tables, icons, photos, colors or text boxes. Text is real, selectable text.

**Structure**
- Header: name, then `location | phone | email`, then links.
- Sections: Summary (optional), Education, Technical Skills, Experience, Projects. The AI chooses the order; it cannot remove Education or drop Experience or Projects below their minimums.
- Entries are ordered reverse-chronologically. A paused project never shows `Present`.

**Bullets**
- One sentence, one to two lines, about 200 characters at most, ending with a period.
- Start with a past-tense action verb that matches what was really done. No "Executed", "Utilized", "Leveraged" or "Responsible for". The same opening verb appears at most twice on the page.
- Never "as measured by" or "by doing". No first person. At most two bold phrases, and bold is applied by the renderer (no stray asterisks).

**Truthfulness**
- Numbers, tools and dates must appear in the cited facts, the entry's tech list or your skills, otherwise `NOT_IN_SOURCE`.
- JD keywords are used only where they truthfully describe something in the profile.
- The user's own `facts` win over README text if they disagree.

### Flags

| Flag | Meaning | Severity |
|---|---|---|
| `NO_METRIC` | The cited facts have no real metric, so the bullet has none | warning |
| `UNCONFIRMED_NUMBER` | Text uses a bracketed placeholder number from a fact, such as `[15]` | danger |
| `NOT_IN_SOURCE` | A number, tool or date is not in the cited source | danger |
| `TOO_LONG` | Bullet is over two lines | warning |
| `BAD_FORMAT` | Missing verb or period, banned phrase or verb, run-on, or contains `[ADD METRIC]` | warning |
| `DUPLICATE_VERB` | Same opening verb as another bullet in the entry, or used more than twice | warning |
| `WEAK_COVERAGE` | Run-level: few JD requirements are covered by the profile | warning |

## Review and export

A review screen sits between generation and export (see [`specs/REVIEW_UI.md`](specs/REVIEW_UI.md)).

- The left pane lists every bullet in resume order, with its source chip (`from: <entry> > <fact>`), flag chips, and a word-level diff of your original fact versus the rewrite.
- Per bullet you can **Accept**, **Edit**, **Swap** (pick an alternative from your profile) or **Remove**. Every action can be undone, and every action re-runs the fit loop. If a change would overflow, the app tells you what it removed to keep one page.
- The right pane is a live PDF preview with a page-fit meter.
- Flags do not block export. On **Export PDF**, if any danger flag or placeholder remains, you are asked to confirm. While an unconfirmed bracketed number remains, the file name gets a `_DRAFT` suffix.
- Exports go to `output/exports/<run id>/<Name> - Resume.pdf`. The company name never appears in the file name.

## Project status

Work is tracked as tickets in [`PLAN.md`](docs/PLAN.md) and the ledger in [`state.md`](docs/state.md).

| Area | Status |
|---|---|
| Config, profile loading and validation | Done |
| Render, one-page PDF, fit loop | Done |
| Validator and flags | Done |
| LLM client, `parse_jd`, `rank`, `rewrite`, summary | Done (live Gemini quality not yet fully verified by hand) |
| Pipeline orchestrator, run log, fixture JDs, quality fixes F1 to F8 and G-series | Done |
| Review session (actions, undo, re-fit), export, `_DRAFT` | Done |
| Web API (runs, progress, cancel, review, preview, export) | Done |
| Design tokens, base UI shell, `/styleguide` | Done |
| **Input screen, review screen UI, error and loading states** | **Not built yet (T14 to T20)** |
| Full test pass and manual check on 5 real JDs | Not done yet (T21) |

In short: the whole pipeline, review logic and HTTP API work and are tested. The browser screens that sit on top of them are the next milestone. Until then you can drive the pipeline from the [command line](#command-line-runner) or the [API](#web-api).

## Getting started

### Requirements

- Python 3.11 or newer
- A Gemini API key (the free tier is enough). It is needed only for live runs, never for tests.

### Install

```
python -m venv .venv
.venv\Scripts\activate          # Windows (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
playwright install chromium
```

### Set your key

Copy `.env.example` to `.env` (git-ignored) and put the key after `GEMINI_API_KEY=`. Or set it in the shell:

```
set GEMINI_API_KEY=your-key                # Windows cmd
$env:GEMINI_API_KEY="your-key"             # PowerShell
export GEMINI_API_KEY=your-key             # macOS/Linux
```

The key itself never goes in the repo. `config.yaml` only holds the *name* of the environment variable.

### Add your profile

```
copy fixtures\profile.sample.json data\profile.json
xcopy fixtures\projects data\projects /E /I
```

Then edit both. `data/profile.json` and `data/projects/*` are git-ignored, so your personal data stays off version control. The app refuses to start if the profile is missing or invalid, and prints the file and the failing field.

### Run the app

```
uvicorn app.main:create_app --factory --reload
```

Open http://127.0.0.1:8000/health and expect `{"status":"ok"}`. The component kit is at http://127.0.0.1:8000/styleguide.

## Writing your profile

The profile is a JSON file validated against [`specs/profile.schema.json`](specs/profile.schema.json). It is the **only** source of resume content, so be generous: put in everything you have done and let the app choose.

```json
{
  "id": "acme-intern",
  "organization": "Acme Software",
  "location": "Austin, TX",
  "role": "Software Engineering Intern",
  "start": "2024-06",
  "end": "2024-08",
  "tech": ["Python", "FastAPI", "PostgreSQL"],
  "facts": [
    {
      "id": "acme-intern-1",
      "did": "Built REST endpoints for an internal inventory service.",
      "result": "Cut manual stock lookups from 15 minutes to under 1 minute.",
      "tech": ["FastAPI", "PostgreSQL"]
    },
    {
      "id": "acme-intern-3",
      "did": "Fixed bugs reported by the support team in the invoice export."
    }
  ]
}
```

Guidelines:

- A **fact** is one thing you did (`did`) and, optionally, what came of it (`result`). Real numbers belong in `result`.
- If you are not sure of a number, write it in brackets, for example `[15]`. It will be flagged `UNCONFIRMED_NUMBER` and the export will be marked `_DRAFT` until you confirm it.
- Dates are `YYYY-MM`. Projects may have a `status`; a paused project never shows `Present`.
- Put README text for each project in `data/projects/`. It is used as supporting evidence only; your `facts` win on any conflict.
- Contact details (`basics.phone`, `email`, `links`) are used only when rendering the PDF.

## Configuration

Every tunable lives in [`config.yaml`](config.yaml). Nothing below is hard-coded.

| Section | Controls |
|---|---|
| `llm` | Model names (`model_fast` for stages 1 to 2, `model_strong` for rewrite), temperature, timeout, retries and backoff, which model each stage uses |
| `page` | Page size, margins, font family and fallback, name and body sizes, line height, spacing |
| `fit` | Fill range (95% to 100%), entry-spacing range, loop iteration cap |
| `content` | Bullets per entry, max bullet length, bold limits, summary limits, README token budget |
| `coverage` and `selection` | Requirement weights, weak-coverage thresholds, how many entries and bullets are kept |
| `skills` | Language ordering rules and generic tech to omit |
| `validation` | Banned verbs and phrases, technique words that must be sourced, verb-evidence rules, run-on limits |
| `role_focus` | What each kind of job (AI/ML, software engineering, QA, data, other) values most |
| `paths` | Profile, schema, projects, output, runs and exports folders |
| `export` | File name pattern and the `_DRAFT` suffix |

Relative paths resolve against the folder that holds `config.yaml`.

## Command-line runner

For development and for running the pipeline before the browser screens exist:

```
python -m app.cli run fixtures/jds/swintern_amadeus.txt --profile fixtures/profile.sample.json
```

It prints the PDF path and every warning.

| Flag | Effect |
|---|---|
| `--profile PATH` | Use another profile (default is `paths.profile`) |
| `--fast` | Rewrite with the fast model, for when the strong model's quota is used up (lower quality) |
| `--replay` | Answer every model call from `tests/recorded/`. No key, no network |
| `--record` | Call Gemini and save each reply to `tests/recorded/`. Refuses to run on your real profile, because recordings are committed. Use a fixture profile |

Five sample JDs live in `fixtures/jds/` (AI/ML, backend, full-stack, QA/operations and software engineering), with sample profiles in `fixtures/`.

## Web API

| Method and path | Purpose |
|---|---|
| `GET /health` | Liveness check |
| `POST /runs` | Start a run from pasted JD text (returns 202) |
| `GET /runs/{id}/progress` | Stage-by-stage progress |
| `POST /runs/{id}/cancel` | Cancel a running pipeline |
| `GET /runs/{id}/review` | The review model: bullets, flags, provenance, coverage |
| `GET /runs/{id}/bullets/{bid}/alternatives` | Alternative bullets for a swap |
| `POST /runs/{id}/bullets/{bid}/{action}` | Accept, edit, swap or remove a bullet |
| `POST /runs/{id}/undo` | Undo the last action |
| `GET /runs/{id}/preview.pdf` | Current PDF preview |
| `POST /runs/{id}/export` | Export the PDF (confirmation and `_DRAFT` handled here) |
| `GET /styleguide` | UI component kit |

Pasted JDs longer than `web.max_jd_chars` are refused with a clear message.

## Repository layout

```
mr-tailor/
  CLAUDE.md              project rules for AI coding agents
  docs/                  plan and ticket ledger
    PLAN.md              the plan and tickets
    state.md             ticket ledger and protocol
  config.yaml            every tunable value
  specs/                 specs (the source of truth)
  app/
    main.py              FastAPI app factory
    config.py  llm.py  profile.py  models.py  runs.py  cli.py
    pipeline/            parse_jd, rank, coverage, rewrite, summary, skills, validate, render, orchestrator
    review/              review session (actions, undo, re-fit) and export
    web/                 routes for runs, review and UI, plus service layer
    templates/  static/  Jinja2 templates, CSS tokens, vanilla JS
  data/
    profile.json         your profile (not committed)
    projects/*.md        README text per project (not committed)
  fixtures/              sample profiles and test JDs
  output/                run logs and exported PDFs (not committed)
  tests/                 pytest suite and recorded model replies
```

Stack: Python 3.11+, FastAPI, Jinja2, plain HTML/CSS with a little vanilla JS, Playwright for PDF and fit measurement, the Gemini API through `google-genai`, local files only.

## Testing

```
pytest
ruff check .
```

- The default suite uses **recorded model replies**, so it needs no API key and no network.
- Tests cover config, profile validation, layout and fit, the validator, selection and coverage, language ordering, export, the orchestrator, the web API, import boundaries between layers, and a scan that no secrets are hard-coded.
- Live tests against the real Gemini API are opt-in: `pytest -m live`.

Passing tests does not prove the output reads well. Open the PDFs and check them yourself, especially on real JDs.

## Privacy

- Phone, email and links are **never** sent to the model. They are inserted at render time.
- The API key lives in an environment variable or the git-ignored `.env`.
- Your profile, project READMEs and all output are git-ignored.
- The app is local-only: no auth, accounts, telemetry or hosting.
- Recordings used by tests are made only from fixture profiles, never your real one.

What does leave your machine: the JD text and the work-history content of your profile (facts, tech, trimmed README text) go to the Gemini API. Do not put anything in the profile you are not willing to send there.

## Non-goals

- Filling in or submitting job applications; interacting with any job site.
- A Chrome extension, or scraping a JD from a URL (you paste the text).
- Accounts, logins, multi-user, hosting, payments.
- Local LLMs (possible later).
- A form-based profile editor (you edit the JSON).
- Fetching GitHub repos (README text is pasted into the profile).
- Cover letters, other resume styles, other languages.

## Further reading

| File | Read it for |
|---|---|
| [`specs/PRODUCT.md`](specs/PRODUCT.md) | Scope, non-goals, what "done" means |
| [`specs/GUARDRAILS.md`](specs/GUARDRAILS.md) | Resume format and content rules (the most important file) |
| [`specs/PIPELINE.md`](specs/PIPELINE.md) | The five stages, validation and the fit loop |
| [`specs/REVIEW_UI.md`](specs/REVIEW_UI.md) | The review-and-approve screen |
| [`specs/DESIGN.md`](specs/DESIGN.md) | Colors, type, spacing, components |
| [`specs/TESTS.md`](specs/TESTS.md) | Tests, fixtures, acceptance checks |
| [`specs/MILESTONES.md`](specs/MILESTONES.md) | The build order |
| [`specs/profile.schema.json`](specs/profile.schema.json) | The profile data structure |
