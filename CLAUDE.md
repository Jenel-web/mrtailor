# Mr. Tailor

Mr. Tailor is a local web app that tailors a resume to a job description. The user keeps a profile of everything they have done (experience, projects, education, skills) in a JSON file. They paste a job description (JD). The app uses Gemini to pick the best-matching content, rewrite it in a strict format, and produce a **one-page Harvard-style resume PDF**. A review-and-approve screen sits between generation and export.

It is a single-user tool for now. It never interacts with job sites, forms or browsers other than its own UI.

## Read these first

**Before anything else, read `state.md`** (ticket ledger and protocol). The plan and tickets are in `PLAN.md`.

All specs live in `specs/`. Read the file that matches your task before writing code.

| File | Read it when you work on |
|---|---|
| `specs/PRODUCT.md` | Scope, non-goals, what "done" means |
| `specs/GUARDRAILS.md` | Resume format and content rules (the most important file) |
| `specs/profile.schema.json` | The profile data structure |
| `specs/PIPELINE.md` | The 5 pipeline stages, validation and the page-fit loop |
| `specs/REVIEW_UI.md` | The review-and-approve screen and its behavior |
| `specs/DESIGN.md` | Colors, type, spacing and components |
| `specs/TESTS.md` | Tests, fixtures and acceptance checks |
| `specs/MILESTONES.md` | The 2-week build order |

## Stack

- Python 3.11+, FastAPI, Jinja2 templates, plain HTML/CSS with a little vanilla JS (HTMX is fine).
- PDF: render the resume as HTML/CSS and print it to PDF with Playwright (headless Chromium). The same render is used to measure page fit.
- AI: Gemini API (free tier is enough). Model names live in config, never in code.
- Data: local files only. No database.

## Non-negotiable rules

1. **Never invent facts.** The AI may select, reorder and reword content from the profile. It may not add skills, employers, tools, dates or numbers. Every bullet must cite the profile fact IDs it came from.
2. **Never invent numbers.** If a metric is missing, output the placeholder `[ADD METRIC]` and flag it.
3. **The resume is exactly one page** and fills at least 95% of the usable height. Fonts, margins and sizes are fixed by config. Only content changes to make it fit.
4. **Keep personal contact details out of AI prompts** (phone, email, links). Insert them at render time.
5. **No scraping and no form filling.** The JD is pasted text.
6. **Keep the app local.** Do not add auth, accounts or hosting in v0. Do not hard-code the user's personal data in code.
7. **The UI is not the resume.** The UI uses a sans-serif font. Only the PDF uses the Times-style serif.

## Layout of the repo

```
mr-tailor/
  CLAUDE.md
  specs/                 specs (this folder is the source of truth)
  app/                   FastAPI app, pipeline, templates, static files
  data/
    profile.json         the user's profile (not committed)
    projects/*.md        README text for each project
  fixtures/              test JDs and a sample profile
  output/                generated PDFs and run logs
  tests/
```

## Working style

- Build in the order in `specs/MILESTONES.md`. Keep each pipeline stage a separate, testable module.
- When a spec is unclear or two specs conflict, stop and ask instead of guessing.
- Run the tests before saying something is done.
