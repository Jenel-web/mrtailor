# PIPELINE

Five stages. Each is its own module with typed input and output, so each can be tested and fixed alone. State passes between stages as JSON and is saved to the run log.

```
JD text ─▶ 1 parse_jd ─▶ 2 rank ─▶ 3 rewrite ─▶ 4 validate ─▶ 5 render + fit ─▶ review ─▶ export
              (AI)        (AI+code)    (AI)       (code)          (code)
```

## Config
`config.yaml` holds: model names (one cheap/fast for stages 1-2, one stronger for stage 3), temperature, page and font values from `GUARDRAILS.md`, fill target, max bullets, max bullet length, retry counts, paths. Never hard-code any of these.

## Stage 1: parse_jd
- Input: pasted JD text.
- Output: `{ role, company?, required_skills[], preferred_skills[], keywords[], responsibilities[], seniority? }`.
- Ask Gemini for strict JSON (response schema). Retry once on invalid JSON.

## Stage 2: rank
- Input: parsed JD plus profile (with contact details removed).
- Output: every profile entry and fact with a relevance score (0 to 1) and a one-line reason, plus:
  - `section_order`: ordered list of sections with a one-line reason each.
  - `include_summary`: boolean with a reason.
  - `coverage`: JD requirements covered vs. not covered by the profile.
- Section order and summary decision are made by the AI under the rules in `GUARDRAILS.md` section 3 and 7.
- Selection (which entries and facts make the cut) is done in code, within the bullet limits. The AI scores; code selects.
  - Required sections first (`GUARDRAILS.md` section 3): Experience at least 1 entry and 2 bullets, Education 1, Projects 2. Relevance decides order and bullet count, never whether the section exists.
  - Bullets are chosen by coverage, not top-N by score: repeatedly pick the bullet that adds the most uncovered, high-weight JD requirements, minus a penalty for a skill already shown, plus a small preference for facts with a real metric.
  - Skills: categories and items are reordered by JD relevance (code, profile skills only, names untouched).
  - The coverage report (each requirement, the bullets covering it, uncovered ones) is saved in the run log and shown as a run-level note. Uncovered requirements are never filled with invented content.
- If coverage is low, add the `WEAK_COVERAGE` flag.

## Stage 3: rewrite
- Input: the selected entries with their facts (and trimmed README text as evidence), plus the parsed JD.
- Output per bullet: `{ entry_id, fact_ids[], text, bold_phrases[] }` and a `suggestions[]` list for anything the AI wanted to say but could not source.
- The summary is a separate, last call (stage 3b): input is the final selected content on the page (after the fit loop), output `{ text, fact_ids[] }`. If the fit loop changes the page afterwards, the summary is checked again against the final content.
- Prompt rules (all come from `GUARDRAILS.md` sections 5 and 8):
  - Use only the provided facts. Cite fact IDs for every bullet.
  - XYZ shape, action verb first, past tense, no first person.
  - No metric clause when the cited facts have no real number; never write `[ADD METRIC]`. Never write "as measured by" or "by doing". Opening verb matches the real action; banned verbs per `GUARDRAILS.md` section 5.
  - Use JD keywords only where they are true.
- README input is trimmed to title, overview, features, stack and results (target under 600 tokens per project). The user's `facts` win on conflict.
- Phone, email and links are never sent to the model.

## Stage 4: validate (code, no AI)
For each bullet and the summary:
1. Cited fact IDs exist and belong to the entry (else reject and regenerate).
2. Every number in the text appears in the cited facts' `did` or `result`. Otherwise `NOT_IN_SOURCE`.
3. Every tool or technology name appears in the cited facts, the entry's `tech`, or the profile's skills. Otherwise `NOT_IN_SOURCE`.
4. The cited facts have no real metric: `NO_METRIC`. A cited fact holds a bracketed number such as `[15]`: `UNCONFIRMED_NUMBER` (danger). Text contains `[ADD METRIC]`, "as measured by", "by doing" or a banned opening verb: `BAD_FORMAT`.
4a. Summary only: every claim term must appear in the on-page content or the profile, else `NOT_IN_SOURCE` and reject/regenerate; max 2 lines; banned words ("expertise", "expert", "proven", "passionate") rejected.
5. Length, starting verb, trailing period and duplicate-start checks (an opening verb at most twice across the resume), then `TOO_LONG`, `BAD_FORMAT`, `DUPLICATE_VERB`.
- Bullets with failed check 1 are regenerated once. Other flags are kept and shown to the user.

## Stage 5: render and fit
- Render the resume from an HTML/CSS template using fixed config values, in Playwright.
- Measure the content height against the usable page height.
- Fit loop (maximum 8 iterations):
  - Over 100%: remove Projects bullets first (lowest-ranked), then other bullets; never remove a required section or take an entry below its minimum (Experience 2 bullets). Drop the lowest-ranked non-required entry only when an entry has fewer than 2 bullets left.
  - Under 95%: add the highest-ranked unused bullet from an included entry, then the highest-ranked unused entry.
  - Allowed minor adjustment: spacing between entries within a configured range (for example 2 to 6pt). Font size and margins never change.
- If the loop cannot land between 95% and 100%, return the best result below 100% and add a run-level warning.
- Output: HTML, PDF bytes, fill percentage, and the list of what was added or dropped.
- Debounce and serialize preview renders so they do not stack up.

## Run log
Every run saves to `output/runs/<timestamp>/`: `jd.txt`, `parsed_jd.json`, `ranking.json`, `rewrite.json`, `validation.json`, `coverage.json` (JD requirement to covering bullets, plus uncovered), `resume.html`, `resume.pdf`, and a `decisions.json` of the user's review actions.

## Errors
- Gemini timeouts or rate limits: retry with backoff (max 2), then show a clear error and keep the JD text.
- Invalid profile: refuse to start and print the schema path and the failing field.
- Never lose the pasted JD on error.

## G-series changes (2026-12-05)
- **Stage 1** also returns `role_type` and `requirements[]` (`text`, `kind`, `category`, `weight` 1 to 3, `related_concepts[]`). Related concepts are hints for matching only; they are never written into the resume.
- **Stage 2** judges facts against each requirement and its concepts by meaning: `evidence[]` per requirement (`fact_id`, `score` 0 to 3, `reason`) and an `impact` class per fact (`scale`, `outcome`, `reliability`, `other`). Score 2 or more covers. `coverage.json` keeps the evidence.
- **Selection** is relevance first; a real metric breaks ties only. An entry with no direct match uses its highest-impact facts (scale, then outcome, then reliability). `role_type` picks an emphasis text from config.
- **Ordering:** a language the JD names is first in the Languages line and each project's tech line.
- **Wording:** one sentence per bullet; run-ons and verbs unsupported by the cited facts are `BAD_FORMAT`.
- **Render:** bold is applied by the renderer; asterisks are never printed.
