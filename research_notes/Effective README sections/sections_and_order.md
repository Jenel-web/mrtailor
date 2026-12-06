# Effective README sections and order for a solo-dev local web app / portfolio project

## Which sections do authoritative guides recommend, and in what order?

### Takeaway
Guides converge on: name, one-line description, visuals, install, usage, then support/contributing/license. Portfolio-oriented guides put purpose, status and proof (screenshot/demo) before setup and add features, tech stack, limitations and next steps. Standard Readme is the strictest and requires License last.

### Cited Findings
- GitHub says a README should explain what the project does, why it is useful, how to get started, where to get help, and who maintains/contributes. It should hold only what is needed to start using and contributing; longer docs belong in a wiki. — [GitHub Docs: About READMEs](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes)
- GitHub shows a README from `.github`, root, or `docs` (checked in that order). Content beyond 500 KiB is truncated. GitHub auto-generates a table of contents (Outline menu) from headings. Relative links work across branches and clones; keep link text on one line. — [GitHub Docs](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes)
- Make a README order: Name, Description, Badges, Visuals, Installation (with Requirements), Usage, Support, Roadmap, Contributing, Authors/acknowledgment, License, Project status. Description should say what makes it different from alternatives. Visuals: screenshots, GIFs, video. Usage: smallest useful example plus expected output; link longer examples elsewhere. Status note goes at the top if development slowed. — [Make a README](https://www.makeareadme.com/)
- Make a README general tips: write it first; keep in top-level dir; "being too short is the bigger risk" than too long; tailor sections, since not all apply; move detail to a wiki or separate files like CONTRIBUTING.md if it grows unwieldy. — [Make a README](https://www.makeareadme.com/)
- Standard Readme spec order: Title (required), Banner, Badges, Short Description (required; under 120 chars, own line, matching the repo description), Long Description, Table of Contents (required unless README is under 100 lines), Security, Background (motivation, provenance), Install (required; Dependencies subsection if unusual), Usage (required; CLI subsection if applicable), Extra Sections (after Usage, before API), API, Maintainers, Thanks, Contributing (required), License (required, must be the last section, SPDX identifier). — [Standard Readme spec](https://github.com/RichardLitt/standard-readme/blob/main/spec.md)
- Write the Docs beginners' guide template: Title and description with a small code example, Features (brief list), Installation, Contribute (issue tracker/source links), Support, License. It says to decide whether the reader is a user or developer, keep installation basics brief and link to fuller instructions, and warns against FAQs as the main docs because they go stale. — [Write the Docs: Beginner's guide](https://www.writethedocs.org/guide/writing/beginners-guide-to-docs/)
- Practical full-stack checklist order: 1 name and plain-language purpose, 2 current status, 3 tech stack (explain what each part does, not a keyword list), 4 live link only if really deployed, 5 setup/run steps, 6 environment variable names and purpose (never real values), 7 main user workflow, 8 screenshots/diagrams, 9 known limitations ("not a weakness"), 10 next improvements. (Single blog post, not authoritative.) — [DEV: Practical README checklist](https://dev.to/franksmithiii/a-practical-readme-checklist-for-full-stack-projects-h7h)
- Portfolio-screening advice (secondary sources): open with one sentence on what it does and who it is for, then a live link or short GIF/screenshot right away. A good README answers "what does it do, how do I run it, what technologies, where is it live" in under 60 seconds. Add limitations, future improvements and key technical decisions. Replace boilerplate READMEs. — [WebSearch synthesis of DEV/CodeSignal/Scrimba articles](https://dev.to/pickuma/how-to-build-a-portfolio-project-that-survives-a-2026-recruiter-screen-49kp)
- A DEV article on README evaluation states the README is a "screening surface" whose job is to justify further attention, and "proof beats description" (demos, screenshots, GIFs). It is a synthesis of secondary sources with no stated method; the "7 seconds" eye-tracking figure is unidentified, so treat it as rough. — [DEV: How GitHub READMEs are evaluated](https://dev.to/kazkozdev/i-studied-how-github-readmes-are-actually-evaluated-here-are-the-5-things-that-matter-2epd)

### Inferences
- Suggested order for Mr. Tailor (synthesis, not from one source): 1 Title + one-line tagline (under ~120 chars) -> 2 screenshot/GIF of the review screen and a sample PDF (visual proof early) -> 3 short "what it does / why" paragraph (3-5 lines) with a status line -> 4 Features (4-7 bullets, outcome-focused: one-page PDF, fact-ID citations, NO_METRIC / UNCONFIRMED_NUMBER flags, review-and-approve) -> 5 Quick start (prerequisites, install, Playwright browser install, config/API key via env var, run command, open URL) -> 6 Usage (paste JD, review, export; minimal example with expected output) -> 7 How it works (5-stage pipeline in a short list/diagram, plus the truthfulness and privacy guarantees) -> 8 Tech stack (one line each, with what it does) -> 9 Testing (one command) -> 10 Limitations / non-goals (single-user, local, no job-site interaction) -> 11 Roadmap (short) -> 12 Docs links (specs/, docs/PLAN.md) -> 13 License (last) and author/contact.
- Standard Readme's "Contributing" is required but low value for a solo project; a one-line "not accepting contributions / issues welcome" suffices.
- A table of contents is optional on a README under ~100 lines; GitHub's Outline covers it.

### Gaps
- Art of README (Richard Litt/hackergrrl, "cognitive funneling", one-liner, consider the name) could not be fetched (404 on the URLs tried), so its claims are not cited here.
- No authoritative source gives per-section line/word counts; lengths above are inferred from the sources' qualitative advice (short description under 120 chars is the only hard number, from Standard Readme).
- Google developer documentation style-guide README guidance was not retrieved.

## What belongs in the README versus linked docs?

### Takeaway
Keep the README to orientation and getting started (what, why, run, use). Put long specs, architecture detail, contributor workflow and API reference in separate files linked with relative links.

### Cited Findings
- GitHub: README should have only what's needed to start using and contributing; longer documentation belongs in a wiki. — [GitHub Docs](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes)
- Standard Readme: move lengthy long-description material to a Background section; API can link to an external API.md; Contributing section states where to ask questions and whether PRs are accepted. — [Standard Readme](https://github.com/RichardLitt/standard-readme/blob/main/spec.md)
- Make a README: link longer usage examples elsewhere; use separate CONTRIBUTING.md and issue/PR templates for contributor guidance. — [Make a README](https://www.makeareadme.com/)
- Write the Docs: keep basic install steps brief and link to fuller instructions and caveats; do not rely on an FAQ as primary docs. — [Write the Docs](https://www.writethedocs.org/guide/writing/beginners-guide-to-docs/)
- GitHub recognizes community health files CONTRIBUTING.md, CODE_OF_CONDUCT.md, SECURITY.md, SUPPORT.md (looked up in `.github`, root, then `docs`). A license file cannot be a default. — [GitHub Docs: community health files](https://docs.github.com/en/communities/setting-up-your-project-for-healthy-contributions/creating-a-default-community-health-file)
- Relative links (e.g. `docs/PLAN.md`, `specs/PIPELINE.md`) keep working across branches and clones, unlike absolute URLs. — [GitHub Docs](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes)

### Inferences
- For Mr. Tailor: README holds a summary of the pipeline and rules (one sentence each); link `specs/PRODUCT.md`, `specs/GUARDRAILS.md`, `specs/PIPELINE.md`, `specs/REVIEW_UI.md`, `docs/PLAN.md`. Keep the ticket ledger (`docs/state.md`), agent/subagent workflow (CLAUDE.md), manual test guides and fixtures detail out of the README (or one link).
- Omit: user's personal profile data and real contact details in screenshots/sample PDFs (use the fixture profile), API keys, real env var values, placeholder/boilerplate text, exhaustive badge walls, generic FAQs, an unverified live-demo link (the app is local-only, so use screenshots/GIF rather than a "live demo").
- Env vars: list names and purposes only (per the DEV checklist), pointing to a config/example file.

### Gaps
- No authoritative source addresses "local-only" apps specifically (no hosted demo); the screenshot/GIF-substitution advice is inference from the portfolio sources.
- Recruiter-oriented claims come from blogs/career sites, not primary research.
