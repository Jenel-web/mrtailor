# Mr. Tailor

Local web app that tailors a resume to a job description. See `CLAUDE.md` and `specs/`.

## Install

```
python -m venv .venv
.venv\Scripts\activate          # Windows (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
playwright install chromium
```

Set the Gemini key as an env var (needed for live runs only, never for tests):

```
set GEMINI_API_KEY=your-key     # Windows cmd (PowerShell: $env:GEMINI_API_KEY="your-key")
```

## Run

```
uvicorn app.main:app --reload
```

Then open http://127.0.0.1:8000/health (expect `{"status":"ok"}`).

## Test and lint

```
pytest
ruff check .
```

All settings (models, fonts, margins, fill target, limits, paths) live in `config.yaml`.
