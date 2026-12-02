# PRODUCT

## Goal
Given a pasted job description and a stored profile, produce a truthful, one-page, Harvard-style resume PDF tailored to that job, after the user reviews and approves it.

## User
- Now: the author, as a personal tool.
- Next: fresh graduates who already have experience and projects and are applying for jobs.

## Problem
Resumes that are not tailored to a job description get fewer interviews, and tailoring by hand for every application is slow. Generic AI tools can invent claims. Mr. Tailor selects only from facts the user has entered.

## How it works
1. The user maintains a profile (`data/profile.json`) with all experience, projects, education and skills, including README text for projects.
2. The user pastes a JD.
3. The app parses the JD, ranks profile content, rewrites bullets, and renders a one-page PDF.
4. The user reviews every bullet (accept, edit, swap, remove), then exports.

## In scope (v0)
- JSON profile, validated against `profile.schema.json` at startup.
- Pasted-text JD input.
- AI choice of whether to include a Summary and of section order, with a one-line reason for each.
- XYZ-style bullets, strict one-page layout with a fill target.
- Review-and-approve screen with inline flags and per-bullet provenance.
- PDF export and a per-run log.

## Non-goals (v0)
- Filling in or submitting job applications. Never interact with job sites.
- Chrome extension.
- Scraping a JD from a URL.
- Accounts, logins, multi-user, hosting, payments.
- Local LLMs (add later if wanted).
- A form-based profile editor (the profile is edited as a JSON file).
- Fetching GitHub repos (README text is pasted into the profile instead).
- Cover letters, other resume styles, other languages.

## Success
- Paste a JD and get a reviewed one-page PDF in under a minute.
- Nothing in the PDF is missing from the profile; missing metrics are visibly flagged.
- The author is satisfied with the output on 5 real JDs.
