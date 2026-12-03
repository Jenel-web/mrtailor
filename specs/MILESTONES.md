# MILESTONES

Two weeks. Build in this order. Do not start a step before the previous one works.

## Week 1: pipeline without AI

**Day 1: foundations**
- Repo layout, `config.yaml`, FastAPI skeleton.
- Load and validate `data/profile.json` against `profile.schema.json`. Write the sample profile and fixtures.

**Day 2 to 3: render**
- HTML/CSS Harvard template using the rules in `GUARDRAILS.md`.
- Playwright render to PDF.
- Test: a hard-coded resume renders as exactly one page with the correct fonts, rules, bold, italic and right-aligned dates.

**Day 4 to 5: fit loop and validator**
- Measure fill percentage. Implement the fit loop (add and remove bullets, spacing range).
- Implement the validator and all flags.
- Test with hard-coded content only. No AI yet.

## Week 2: AI and interface

**Day 6: parse and rank**
- Gemini calls for `parse_jd` and `rank`, with strict JSON output and retries.
- Code-based selection from scores. Section order and summary decision.

**Day 7 to 8: rewrite**
- `rewrite` stage with fact-ID citations, XYZ as a content guide (no fixed wording), no metric clause when the facts have no number (flagged `NO_METRIC`), and a suggestions list.
- Trimmed README input. Privacy check on prompts.
- Run the 5 fixture JDs end to end and tune prompts.

**Day 9 to 10: UI**
- Input screen with stepped progress and cancel.
- Review screen per `REVIEW_UI.md` and `DESIGN.md`: bullet list, inline flags, provenance, diff, accept/edit/swap/remove, undo, live preview, page-fit meter.
- Export with confirmation and `_DRAFT` handling. Run log.

**Day 11 to 12: hardening**
- Error states, retries, timeouts.
- Full automated test pass. Manual check on the 5 JDs.

**Day 13 to 14: buffer and polish**
- Fix what the manual check finds. Update `CLAUDE.md` if anything changed.

## After v0 (not now)
Repo reading to verify claims, a profile form editor, optional paid-tier Gemini key, local models, multiple resume templates, multi-user.
