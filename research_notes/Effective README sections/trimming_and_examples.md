# Trimming an overlong README and exemplary READMEs (as of Dec 2026)

Note: line/word counts for example READMEs are WebFetch-model estimates of the raw README.md on the default branch (not exact `wc` output). Treat them as approximate (+/-20%).

## (a) Techniques for cutting an overlong README; when a TOC helps; when to split into docs/

### Takeaway
Treat the README as a landing page (what, why, quick start, links) and move reference, troubleshooting, architecture and alternate install paths to docs/ files, leaving a one-line summary plus link behind. A manual TOC is only worth it for long READMEs. GitHub already generates an Outline for any rendered Markdown file, so a short README does not need one. Set a line budget and enforce it.

### Cited Findings
- GitHub: a README should "only contain information necessary for developers to get started using and contributing to your project". Typical contents are what the project does, why it is useful, how to get started, where to get help, and who maintains it. "Longer documentation is best suited for wikis." — [GitHub Docs: About READMEs](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes)
- GitHub auto-generates a table of contents from headings (the "Outline" menu on rendered files). Content beyond 500 KiB is truncated on GitHub. — [GitHub Docs: About READMEs](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes)
- SurviveJS: open with a short overview of what the package is and why it exists, then examples. Put license, sponsors and contribution links at the end. A small package can hold its whole API docs in the README. A TOC is recommended for big READMEs. For bigger packages, split docs into several smaller documents. An oversized README can also signal that the package itself needs splitting. — [SurviveJS README guide](https://survivejs.com/maintenance/documentation/readme)
- "README as landing page" (a single-author blog, so opinion rather than a standard) gives concrete budgets:
  - Minimal landing page: 80-150 lines. Most projects after extraction: 200-400 lines.
  - Single-purpose library: 200-400 lines. Framework or tool: 400-600. Large platform: 800-1000 at most. Over about 600 lines for one library suggests sprawl.
  - Example section budget: hero ~10 lines, badges ~5, quick example ~15, features ~20, install ~10, links ~10.
  - Keep: one-sentence value proposition, one badge line, one 5-10 line copy-paste example, one-line feature bullets that link to docs, the primary install command only, links to deeper docs.
  - Move out: full API reference, complete error-code tables, multiple examples, architecture diagrams, alternative or platform-specific installs, troubleshooting, history, migration guides.
  - Method: measure with `wc -l`, find the longest section, move it to its own file without deleting content, leave a short summary and link, repeat until within budget.
  - Case study: error-envelope README cut from about 500 to 235 lines (53%). The API section went from 90 to 30 lines, the error table from 18 rows to 5, diagrams from 13 to 4, and the TOC from 11 sections to 6.
  - Governance: enforce a line budget. Each new section should be offset by trimming another. New features get a bullet plus link plus docs file rather than a new README section.
  — [Blackwell Systems blog](https://blog.blackwell-systems.com/posts/readme-as-landing-page)
- Progressive disclosure, as used by that source: most important information first (what, why, how to start). One example per concept in the README, with extra examples in `examples/`. Each doc type gets a designated home (API.md, ARCHITECTURE.md, MIGRATION.md). — [Blackwell Systems blog](https://blog.blackwell-systems.com/posts/readme-as-landing-page)
- Write the Docs principles:
  - Skimmable: lead with the key point, start headings and list items with the concept, and limit examples to common use cases because too many hurt skimmability.
  - DRY/ARID: link rather than copy ("just pointers to it"), and avoid parallel maintenance.
  - "Incorrect documentation [is] worse than missing documentation", so shorter and linked is safer than long and stale.
  — [Write the Docs: Docs principles](https://www.writethedocs.org/guide/writing/docs-principles/)
- Collapsed sections: wrap content in `<details>` with a `<summary>` label. Markdown inside is collapsed until clicked. Add the `open` attribute to start expanded. They can hold headers, text, images and code blocks. GitHub's own example use is hiding details many readers won't need. — [GitHub Docs: collapsed sections](https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/organizing-information-with-collapsed-sections)
- Diátaxis names four documentation types, each serving a distinct user need: tutorials, how-to guides, technical reference, explanation. It is a basis for deciding what goes in docs/ rather than the README. (The fetched homepage gave no per-type definitions.) — [Diátaxis](https://diataxis.fr/)
- Search summary: sources agree on a README as the entry point (orientation plus quick start) with a docs/ folder and a docs/README.md index as hub. One suggests the main README should link clearly to sub-READMEs. — [WebSearch results; see e.g. DEV Community "3 layers"](https://dev.to/codekingai/my-readme-kept-trying-to-be-the-whole-product-manual-so-i-split-it-into-3-layers-383h), [Erika Heidi, Documentation 101](https://dev.to/erikaheidi/documentation-101-creating-a-good-readme-for-your-software-project-cf8) (I only saw search snippets for these two, not full pages.)

### Inferences
- Rule of thumb for a TOC: skip it under roughly 150-250 lines or about 6-8 H2s, because GitHub's Outline covers it. Add a short TOC (about 5-8 links) once the README has many H2s or exceeds roughly 300 lines. None of the 5 well-regarded READMEs sampled below (all 130-400 lines) uses one, which supports this. The only TOC seen (simonw/llm) is really a docs index.
- Use `<details>` only for optional material: alternate install methods, long config tables, troubleshooting, sample output, star history. Never for prerequisites or the quick start. This follows from GitHub's "details many readers won't need" framing. No source gave an explicit rule.
- Split into docs/ when a section is reference-like (config keys, API, error tables, troubleshooting), is needed by only a subset of readers, or pushes the README past about 300-400 lines. Diátaxis gives a natural docs/ layout: tutorial/how-to/reference/explanation. For a small single-user app, 3-5 files is enough, for example `docs/configuration.md`, `docs/architecture.md`, `docs/troubleshooting.md`, `docs/development.md`.
- The line budgets above are one author's opinion and not a standard. The sampled READMEs are consistent with the 200-400 line band for tools.

### Gaps
- No authoritative (GitHub or Write the Docs) numeric line limit was found. Only the 500 KiB truncation limit is official.
- Full Diátaxis per-type definitions were not retrieved (the homepage only lists them).
- The two DEV Community articles were seen only as search snippets.

## (b) Concrete structure of well-regarded READMEs

### Takeaway
Strong READMEs for Python/AI tools run roughly 130-400 lines (about 650-3,500 words). They are a landing page: title plus one-line pitch, features, install/quick start, a pointer to the docs site, then community/license. The ones with more words (Resume Matcher, FastAPI) spend them on sponsors, testimonials or an example walk-through. The leanest (Open WebUI, Streamlit, Aider) lean heavily on external docs.

### Cited Findings
Counts are approximate (see note at top). None of these has a TOC, except llm, where the "Contents" is a link index to its docs.

1. **FastAPI** (~400 lines, ~2,000 words). No TOC. Two `<details>` blocks. — [raw README](https://raw.githubusercontent.com/fastapi/fastapi/master/README.md)
   - Sections: Sponsors (Keystone/Gold/Silver) > Opinions > FastAPI mini documentary > Typer (cross-promo) > Requirements > Installation > Example (Create / Run / Check / Interactive API docs / Alternative API docs) > Example upgrade (incl. Recap, Deploy optional) > Performance > Dependencies (standard / without / optional) > License.
   - `<details>` hold secondary explanations ("Or use `async def`...", "About the command `fastapi dev`..."). It links heavily to fastapi.tiangolo.com. This is the longest example and is dominated by a worked example and sponsor blocks.
2. **Resume Matcher** (srbhr; the closest analogue to Mr. Tailor: FastAPI backend, Next.js frontend, local SQLite, BYO LLM key) (~250 lines, ~3,000-3,500 words, long table rows). No TOC. One `<details>` (Star History). — [raw README](https://raw.githubusercontent.com/srbhr/Resume-Matcher/main/README.md)
   - Sections: Resume Matcher (H1) > Getting Started (How It Works, Built for Software Engineers, Stay Connected) > Sponsors > Creators' Note > Key Features (Core, Resume Builder, Cover Letter, Interview Prep, Tailoring Queue, ATS Score, PDF Export, Templates, i18n, Roadmap) > Resume Guides > How to Install (Prerequisites, Quick Start, Supported AI Providers, Docker Deployment, Tech Stack) > Join Us and Contribute > Contributors > Vercel Open Source Program.
   - Local-data and privacy notes: runs on the user's machine, no account, resumes stay in the user's own database, Docker binds to 127.0.0.1 only, Ollama option for fully local use, deterministic ATS scoring makes no LLM call. Bring-your-own-key support for OpenAI, Anthropic, Gemini, DeepSeek, OpenRouter and Groq.
   - Limitations stated openly: the Claude-subscription option may violate Anthropic terms and requires accepting risk. The ChatGPT-plan option is a preview and cannot complete sign-in in default Docker. The Claude CLI option is unavailable in Docker. Python 3.14+ and a pinned Node version are required. Roadmap items are listed as not delivered. Cover letters must rely on supplied information for names, metrics and motivations.
3. **Aider** (~175 lines, ~1,300 words; much of it testimonials). No TOC, no `<details>`. — [raw README](https://raw.githubusercontent.com/Aider-AI/aider/main/README.md)
   - Sections: H1 tagline > Features (Cloud and local LLMs, repo map, 100+ languages, Git, IDE, images/web pages, voice, lint/test, copy/paste to web chat) > Getting Started (3 steps) > More Information (Documentation, Community & Resources) > Kind Words From Users.
   - Each feature is a one-liner linking to a docs page. Setup is `pip install aider-install`, `aider-install`, then run with `--api-key provider=<key>` (shown for DeepSeek, Anthropic, OpenAI). It defers installation, config and troubleshooting to the docs site.
4. **LLM (Simon Willison)** (~360 lines, ~1,500 words, much of it URLs). Has a "Contents" section, but it is a nested link list into the docs site, placed last. — [raw README](https://raw.githubusercontent.com/simonw/llm/main/README.md)
   - Sections: H1 > Quick start (4 install options: pip, Homebrew, pipx, uv tool; `llm keys set openai`; plugins for Gemini/Anthropic/Ollama) > Project news > Contents.
   - API keys are handled through a CLI command (`llm keys set <provider>`) instead of README prose. Full setup and key management is deferred to setup.html on llm.datasette.io.
5. **Streamlit** (~130 lines, ~1,300 words). No TOC, no `<details>`. — [raw README](https://raw.githubusercontent.com/streamlit/streamlit/develop/README.md)
   - Sections: H1 > tagline > What teams build > Get started (Build with your coding agent / Or write it yourself) > Why Streamlit > Community Cloud > Resources > Contribute > License.
   - Short code block for quick start, everything else a link to docs.
6. **Open WebUI** (~135 lines, ~650 words; the shortest). No TOC, no `<details>`. — [raw README](https://raw.githubusercontent.com/open-webui/open-webui/main/README.md)
   - Sections: Open WebUI intro > Installation (Python / Docker / Desktop App) > Ecosystem > Troubleshooting and Updates > Documentation > Support > Security > Star History > License.
   - Privacy and local notes: describes itself as "built to run entirely offline", Ollama for local models, `HF_HUB_OFFLINE=1`, a caution that the `:slim` image relies on external services for embeddings, extraction and voice. API key setup is a single Docker flag (`-e OPENAI_API_KEY=...`). Troubleshooting, updating and configuration are all links. Security reports go through GitHub advisories.
7. **Ollama** (~350 lines, ~2,000 words; about half is a "Community Integrations" list of third-party projects). No TOC, no `<details>`. — [raw README](https://raw.githubusercontent.com/ollama/ollama/main/README.md)
   - Sections: Ollama > Download (macOS/Windows/Linux/Docker/Libraries/Community) > Get started > REST API (Python, JavaScript snippets) > Supported backends > Documentation (links only) > Community Integrations (many subsections).
   - The documentation section is links only. The long integration list is the main reason for the length.

#### What strong local AI/LLM tool READMEs include (pattern across the above)
- One-line pitch and a feature list where each item is one line with a link out (Aider, Streamlit).
- Short install and quick start: 3 steps (Aider), 4 install options (llm), or per-platform tabs (Open WebUI, Ollama). Alternate methods go elsewhere.
- API key handling is one command or flag (`--api-key provider=key`, `llm keys set openai`, `-e OPENAI_API_KEY=`), with details in docs. Resume Matcher has a "Supported AI Providers" subsection.
- A statement of what stays local and what leaves the machine (Open WebUI, Resume Matcher), plus a fully local option (Ollama).
- Honest limitations and risks (Resume Matcher: terms-of-service risk, preview features, Docker constraints, roadmap not delivered).
- A single "Documentation" or "More Information" pointer, then support, security reporting, contributing, license.

### Inferences
- Typical size for a top-performing tool README is about 130-400 lines and 650-2,000 words. Outliers run to about 3,000+ words because of sponsors, testimonials and long table rows (Resume Matcher, FastAPI). Median sampled is roughly 250 lines and 1,500 words. Small sample (7 repos, estimated counts), so use as a rough guide only.
- All of the sampled projects have a separate docs site, so they can stay short. A repo without a docs site (as with Mr. Tailor) would need a `docs/` folder to play that role.
- For a single-user local resume tool, a sound README skeleton is: title and one-line pitch; what it does (3-6 bullets); a short "Privacy: what stays local, what goes to Gemini" note (contact details never sent); requirements; quick start (install, set the Gemini key, run); basic usage; a "Limitations / known issues" list; a docs/ index (config, architecture, specs, troubleshooting, development/testing); license. A target of about 100-200 lines fits the budgets and samples above.
- Detail such as the pipeline stages, config keys, guardrail rules, the test workflow and the subagent process would sit in docs/ or specs/ with links. That is in line with the existing `specs/` folder as the source of truth, so duplicating it in the README would create "parallel maintenance" (Write the Docs).

### Gaps
- Line and word counts are estimates from a summarizing fetch tool and were not verified with `wc`. Exact numbers need `curl ... | wc` if needed.
- Star counts and "well-regarded" status were not checked this session. Selection is based on general prominence of the projects, not a ranked awesome-readme list.
- I did not fetch an awesome-readme list or a second FastAPI-app example (such as a small open-source FastAPI template).
- No source explicitly sets a numeric threshold for when a TOC is needed. The thresholds above are inferred.
