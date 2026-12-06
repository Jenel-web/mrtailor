<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/logo-dark.svg">
    <img src="docs/images/logo.svg" alt="Mr. Tailor" width="320">
  </picture>
</p>

<h3 align="center">Resumes cut to fit the job, from what you've actually done.</h3>

<p align="center">
Paste a job post. Get a one-page resume tailored to it in about a minute,<br>
with every line traced back to your own experience. Nothing made up.
</p>

<p align="center">
  <img src="docs/images/review.png" alt="The Mr. Tailor review screen: tailored bullets on the left with their source and flags, the one-page resume preview on the right" width="900">
</p>
<p align="center"><sub>The review screen. Each bullet shows where it came from. Two are flagged <b>No metric</b> because the profile had no number for them, and the app says plainly that this candidate has no Kubernetes experience instead of inventing some.</sub></p>

---

## Why this exists

Ask a typical AI tool to tailor your resume and it will "help". It adds skills you don't have, rounds "made it faster" into "made it 40% faster", and lists tools you've never touched. That is a false claim with your name on it, and it tends to come out in the interview.

Mr. Tailor works the other way round. It only uses what's in your own profile, shows you exactly where every line came from, and flags anything it couldn't back up. You approve every bullet before anything is saved.

## Before and after

Same person, same facts, same job post (a backend engineering role).

| Before: everything, untailored | After: Mr. Tailor |
|:---:|:---:|
| <img src="docs/images/before.png" alt="An untailored resume that runs onto a second page" width="400"> | <img src="docs/images/after.png" alt="The tailored one-page resume" width="400"> |
| Spills onto a second page. Every job and project gets equal space, and the strongest results are buried mid-sentence. | Exactly one page. The weakest entries are cut, results lead each bullet, and every number matches the profile word for word. |

[Open the real PDF](docs/images/sample-resume.pdf). It's selectable text, so applicant-tracking systems can read it.

<sub>Both use a fictional sample profile ("Alex Rivera"). No real person's data appears anywhere in this repo.</sub>

## What it checks

Think of it as quality control that runs on every resume:

- **One page, properly filled.** Never spills onto page two, and never leaves the bottom half empty.
- **Every bullet has a source.** Each line points to the entry in your profile it came from.
- **No invented numbers.** If your profile has no figure, the bullet doesn't get one. It's flagged so you can decide.
- **No invented skills, tools, employers or dates.** Anything not in your profile is caught and flagged.
- **Honest about gaps.** If the job asks for something you don't have, it tells you instead of covering it up.
- **Your contact details stay private.** Phone, email and links are added to the PDF at the end and never sent to the AI.
- **You have the final say.** Nothing is exported until you've reviewed it.

## How it works

1. **Paste the job post.** The app reads it, scores your experience against each requirement, and picks the best matches.
2. **Review.** Accept, edit, swap or remove any bullet. The preview and the page-fit meter update as you go, and every change can be undone.
3. **Export.** You get a clean Harvard-style PDF. If anything is still flagged, the app asks you to confirm first.

<p align="center"><img src="docs/images/progress.png" alt="The input screen working through its four steps" width="640"></p>

The design rule underneath: **the AI scores and rewords; plain code decides and verifies.** Gemini rates how relevant each fact is and phrases the bullets. Ordinary, testable Python picks what goes on the page, checks every number and tool against your profile, and measures the real rendered page to make it fit. Details are in [`specs/PIPELINE.md`](specs/PIPELINE.md).

## Try it

You need Python 3.11+ and a free [Gemini API key](https://aistudio.google.com/apikey).

```bash
python -m venv .venv
.venv\Scripts\activate              # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```

Put your key in a `.env` file (copy `.env.example`; it's git-ignored):

```
GEMINI_API_KEY=your-key
```

Start from the sample profile, then make it yours:

```bash
copy fixtures\profile.sample.json data\profile.json        # macOS/Linux: cp
xcopy fixtures\projects data\projects /E /I                 # macOS/Linux: cp -r
uvicorn app.main:create_app --factory --reload
```

Open http://127.0.0.1:8000, paste a job post and press **Tailor resume**.

**No key yet?** Run the whole pipeline on recorded replies, with no key and no network:

```bash
python -m app.cli run fixtures/jds/swintern_amadeus.txt --profile fixtures/profile.sample.json --replay
```

It prints the path to a PDF. The sample profile is small, so expect an `UNDER_FILLED` warning in this demo.

How to write your profile, every config option, the CLI and the HTTP API are covered in [`docs/GUIDE.md`](docs/GUIDE.md).

## Built with

Python · FastAPI · Jinja2 · vanilla JS · Playwright (headless Chromium renders the PDF and measures the page) · Gemini API · local files only, no database.

## Tests

```bash
pytest          # uses recorded Gemini replies: no key, no network
ruff check .
pytest -m live  # optional: against the real Gemini API
```

The suite covers the validator, page fit, selection, export, the web API and the browser screens. It also scans the code for hard-coded secrets.

## Status and limits

The full flow works end to end: paste, tailor, review, export. What's next is a manual check against five real job posts.

- **Free-tier limits.** Gemini's free quota can run out. When it does, the app shows a clear "try again" message, and the CLI has a `--fast` fallback.
- **One format.** US Letter, Harvard style, English only.
- **The profile is a JSON file you edit by hand.** There's no form editor yet.
- **What leaves your machine:** the job post and your work history (not your contact details) go to Gemini. Everything else stays local.
- **No job sites.** It never scrapes, logs in or fills in applications. You paste the text.

## Docs

| | |
|---|---|
| [`docs/GUIDE.md`](docs/GUIDE.md) | Profile format, configuration, CLI, HTTP API, flags, repo layout |
| [`specs/GUARDRAILS.md`](specs/GUARDRAILS.md) | Every resume rule the app enforces |
| [`specs/PIPELINE.md`](specs/PIPELINE.md) | The five pipeline stages and the page-fit loop |
| [`specs/REVIEW_UI.md`](specs/REVIEW_UI.md) | How the review screen behaves |
| [`specs/PRODUCT.md`](specs/PRODUCT.md) | Scope and non-goals |
