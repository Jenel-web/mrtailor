# Mr. Tailor

Mr. Tailor is a local web app that tailors a resume to a job description. The user keeps a profile of everything they have done (experience, projects, education, skills) in a JSON file. They paste a job description (JD). The app uses Gemini to pick the best-matching content, rewrite it in a strict format, and produce a **one-page Harvard-style resume PDF**. A review-and-approve screen sits between generation and export.

It is a single-user tool for now. It never interacts with job sites, forms or browsers other than its own UI.

## Read these first

**Before anything else, read `docs/state.md`** (ticket ledger and protocol). The plan and tickets are in `docs/PLAN.md`.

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
2. **Never invent numbers.** If a metric is missing, write the bullet without a metric clause and flag it `NO_METRIC` in the review screen. Never write `[ADD METRIC]` or any placeholder in resume text. A bracketed number in a profile fact (for example `[15]`) is unconfirmed: it is flagged `UNCONFIRMED_NUMBER`, and export asks for confirmation and adds `_DRAFT` while any remain.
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

## Verification and manual testing workflow

Project subagents (`.claude/agents/`):

| Name | Purpose |
|---|---|
| `ticket-gatekeeper` | Before starting a ticket: returns the brief for the next ticket (scope, specs, acceptance criteria). |
| `ticket-reviewer` | Before marking a ticket DONE: checks every acceptance criterion, runs pytest and ruff, checks `docs/state.md`. |
| `layout-fit-verifier` | After a change to the resume template, render module, fit loop or config page values: checks one page, 95-100% fill, fonts and Harvard format. |
| `privacy-and-config-auditor` | After a change to prompts, the LLM client, config, profile loading or text sent to Gemini: checks no contact details in prompts and no hard-coded config, keys or personal data. |
| `truthfulness-auditor` | After a change to the rewrite stage, validator, prompts, models or fixtures that touch resume content: checks the code cannot invent facts, numbers, tools or dates. |

1. **Subagents run on everything.**
   - Run `ticket-gatekeeper` before starting any ticket.
   - Run `layout-fit-verifier`, `privacy-and-config-auditor` and `truthfulness-auditor` after any change in their area (see the table). Run each again after fixing what it found.
   - Run `ticket-reviewer` before calling any ticket done.
   - Never skip one because the change is small. If you did not run one, say which and why.
   - Report each subagent's result in the final message.
2. **Describe what changed for the user.** Write a short scenario with real inputs: how someone used the app before this change, and how they use it now. Not a list of files edited.
3. **Give a way to test it by hand.** Write a numbered guide the user can follow without reading code:
   - the exact commands to start the app, and exact inputs to copy and paste;
   - what they should see when it works, and what a failure looks like;
   - 3 edge cases worth trying, and how to reset state between tries (for example which `output/` files to delete);
   - focus on what automated tests miss: screens, PDFs, real runs against the live Gemini API, and anything that depends on their machine or data.
4. **Be honest about status.** Keep "automated checks passed" separate from "verified by hand". Never say something works only because tests pass. End with what is untested and the known risks.
5. **Where it goes.** Put the scenario and the manual test guide in the final message of every ticket, and also in `docs/state.md` under a "Manual test notes" heading for that ticket.

Final report template for every ticket:

- What changed (scenario)
- Subagents run and results
- Automated checks
- How to test it yourself (steps)
- Not yet verified / risks
