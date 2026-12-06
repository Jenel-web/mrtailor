# Mr. Tailor guide

The reference material behind the [README](../README.md): how to write your profile, what every setting does, and how to drive the app from the command line or over HTTP.

## Writing your profile

The profile is a JSON file validated against [`specs/profile.schema.json`](../specs/profile.schema.json). It is the **only** source of resume content, so be generous: put in everything you have done and let the app choose.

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

- A **fact** is one thing you did (`did`) and, optionally, what came of it (`result`). Real numbers belong in `result`.
- If you are not sure of a number, write it in brackets, for example `[15]`. It is flagged `UNCONFIRMED_NUMBER`, and the export is marked `_DRAFT` until you confirm it.
- Dates are `YYYY-MM`. Projects may have a `status`. A paused project never shows `Present`.
- Put README text for each project in `data/projects/`. It is used as supporting evidence only, and your `facts` win on any conflict.
- Contact details (`basics.phone`, `email`, `links`) are used only when rendering the PDF.
- `data/profile.json` and `data/projects/*` are git-ignored. The app refuses to start if the profile is missing or invalid, and prints the file and the failing field.

## Flags

| Flag | Meaning | Severity |
|---|---|---|
| `NO_METRIC` | The cited facts have no real metric, so the bullet has none | warning |
| `UNCONFIRMED_NUMBER` | Text uses a bracketed placeholder number from a fact, such as `[15]` | danger |
| `NOT_IN_SOURCE` | A number, tool or date is not in the cited source | danger |
| `TOO_LONG` | Bullet is over two lines | warning |
| `BAD_FORMAT` | Missing verb or period, banned phrase or verb, run-on, or contains `[ADD METRIC]` | warning |
| `DUPLICATE_VERB` | Same opening verb as another bullet in the entry, or used more than twice | warning |
| `WEAK_COVERAGE` | Run-level: few JD requirements are covered by the profile | warning |

Flags do not block export. If a danger flag or placeholder remains, export asks you to confirm. Exports go to `output/exports/<run id>/<Name> - Resume.pdf`, and the company name never appears in the file name. The full rule set is in [`specs/GUARDRAILS.md`](../specs/GUARDRAILS.md).

## Configuration

Every tunable lives in [`config.yaml`](../config.yaml). Nothing below is hard-coded.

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

Relative paths resolve against the folder that holds `config.yaml`. The API key itself never goes in the repo: `config.yaml` only holds the *name* of the environment variable (`GEMINI_API_KEY`), read from the shell or the git-ignored `.env`.

## Command-line runner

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

Sample JDs live in `fixtures/jds/`, with sample profiles in `fixtures/`.

## Run log

Every run saves to `output/runs/<timestamp>/`: `jd.txt`, `parsed_jd.json`, `ranking.json`, `rewrite.json`, `validation.json`, `coverage.json`, `resume.html`, `resume.pdf`, and `decisions.json` (your review actions). A failed run leaves an `error.json` that keeps your JD. You can always see why a bullet is there.

## HTTP API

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
  config.yaml            every tunable value
  specs/                 specs (the source of truth)
  docs/                  this guide, the plan, the ticket ledger, README images
  app/
    main.py              FastAPI app factory
    config.py  llm.py  profile.py  models.py  runs.py  cli.py
    pipeline/            parse_jd, rank, coverage, rewrite, summary, skills, validate, render, orchestrator
    review/              review session (actions, undo, re-fit) and export
    web/                 routes for runs, review and UI, plus service layer
    templates/  static/  Jinja2 templates, CSS tokens, vanilla JS
  data/                  your profile and project READMEs (not committed)
  fixtures/              sample profiles and test JDs
  output/                run logs and exported PDFs (not committed)
  tests/                 pytest suite and recorded model replies
```

## Privacy

- Phone, email and links are **never** sent to the model. They are inserted at render time.
- The API key lives in an environment variable or the git-ignored `.env`.
- Your profile, project READMEs and all output are git-ignored.
- The app is local-only: no auth, accounts, telemetry or hosting.
- Recordings used by tests are made only from fixture profiles, never your real one.

What does leave your machine: the JD text and the work-history content of your profile (facts, tech, trimmed README text) go to the Gemini API. Do not put anything in the profile you are not willing to send there.

## Development

Work is tracked as tickets in [`PLAN.md`](PLAN.md) with the ledger in [`state.md`](state.md). Project rules for AI coding agents are in [`CLAUDE.md`](../CLAUDE.md).

## Regenerating the README images

The README screenshots come from a live run on the fictional `fixtures/profile.large.json` against a short fictional backend JD ("Orbit Labs"). The "before" image is the same profile rendered untailored: every entry, in profile order, with the raw fact text. Headless Chromium cannot display an embedded PDF, so in `review.png` the preview pane shows an image of the same rendered page. The run was started without a target, so the top-bar label "Backend Engineer · Orbit Labs" was filled in for the screenshot (it is what the app shows when you type that target). The rewrite stage ran on the fast model because the strong model's free quota was used up that day.
