# README persuasion and credibility for personal/portfolio projects

Source quality warning: almost everything below is practitioner opinion (DEV Community posts, career blogs, vendor content). I found no controlled study or primary hiring-manager survey on README evaluation. Where stats appear, their provenance is noted. GitHub's own docs are the only primary/official source.

## What do recruiters/engineers say they look for in a project README, and what do they look at in the first 30 seconds?

### Takeaway
Reviewers skim; the README must answer "what is this, who is it for, does it work, can I run it" quickly, and prove it with visuals or a demo rather than assertion. Claimed scan times range from ~7 to ~90 seconds and none is traceable to a primary study.

### Cited Findings
- GitHub's official guidance: a README should say what the project does, why it is useful, how to get started, where to get help, and who maintains it. — [GitHub Docs: About READMEs](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes)
- GitHub's resume guidance: README should include key features, setup/run instructions, an example or demo, and test instructions. Pin 3-5 projects. Reviewers "may spend only a couple of minutes on each project," so keep README and repo details scannable. Also fill the repo "About" box with a description, a website where it can be seen running, and topic tags. — [GitHub Docs: Using your GitHub profile to enhance your resume](https://docs.github.com/en/account-and-profile/tutorials/using-your-github-profile-to-enhance-your-resume)
- Underdog.io (recruiting platform blog) lists README essentials: the problem (what and who for), the motivation (shows product judgment), local setup path, a brief architecture overview, and proof of working software (screenshots, GIF, live demo). Calls a live demo "one of the highest-value additions." Quotes: "A weak README forces the reviewer to do detective work"; "If your best project needs five minutes of explanation before it makes sense, it isn't ready to be pinned yet"; effort is "invisible if the project is hard to understand." Gives no measured README reading time; says profiles are scanned for "only seconds" and a visitor should understand what you build "within half a minute." — [Underdog.io](https://underdog.io/blog/what-hiring-managers-look-for-on-github)
- A self-described reviewer of 50 junior portfolios (unverified credentials; says he rejected 45 in under a minute) checks in ~10 seconds: is the project original (not a tutorial clone), does the README explain purpose, solution and the hardest problem solved, does the live demo load without sign-up, and are design decisions written up. A README containing only "npm install && npm start" tells the reviewer "nothing." Broken or slow demos (e.g. sleeping free-tier server) end the review. — [Frank Oge, DEV](https://dev.to/frankdotdev/why-i-close-your-portfolio-after-10-seconds-and-how-to-keep-me-reading-3me2)
- A second audit-style post (50 portfolios, no method given) says shallow write-ups that list only a stack ("Built with React, Node, Postgres") say nothing about hard parts, tradeoffs or lessons; recommends 2-3 sentences on the problem per project and a live demo. — [robobobboy, DEV](https://dev.to/robobobboy/i-audited-50-developer-portfolios-heres-what-they-all-get-wrong-j84)
- A Senior SDET author argues credibility comes from decisions and trade-offs, not tool lists ("What did this person decide, and why?"), and that showing only passing tests hides how you handle failure; claims of impact (e.g. time saved) are "meaningless unless a real feature shipped because of it" - tie a test to a real mitigated risk (linked issue/bug). — [Anand Pawar, DEV](https://dev.to/qawalah/3-portfolio-mistakes-hiring-managers-spot-instantly-32ma)
- Scan-time figures vary: "about 7 seconds" attributed to eye-tracking research with no study named/linked ([kazkozdev, DEV](https://dev.to/kazkozdev/i-studied-how-github-readmes-are-actually-evaluated-here-are-the-5-things-that-matter-2epd)); ~11 seconds and ~90 seconds appear in other career blogs (surfaced via search; not individually verified).
- Same kazkozdev post (methodology: reading hiring threads/guides, no sample size) frames README as a "screening surface" whose job is to earn further attention, not document everything; says tests/CI are signals only when attached to substantial work (CI on a trivial app is weak evidence); clones are judged by purpose (replication as a starting point for original work vs. tutorial-following). Author anecdote: adding a deployment link and 10-second GIF changed questions from "what does it do?" to implementation questions (n=1). — [kazkozdev, DEV](https://dev.to/kazkozdev/i-studied-how-github-readmes-are-actually-evaluated-here-are-the-5-things-that-matter-2epd)
- Red flags in a profile-optimization post: unchanged forks, unclear repo names ("final-v2-fixed"), default commit messages, broken links, missing docs, test failures, no license, offensive jokes, long commit gaps; build/test status badge listed as a plus. That post does not cite recruiter-time statistics. — [hexshift, DEV](https://dev.to/hexshift/what-recruiters-look-for-in-a-github-profile-and-how-to-optimize-yours-j0e)

### Inferences
- Consistent pattern across sources: first screen = one-sentence what/who/why + visual proof + a run path. Then depth for the minority who keep reading.
- For a portfolio project, the "hardest problem solved / design decision / trade-off" content is the differentiator against tutorial clones, and is echoed by 3 independent authors.
- The "30 seconds" framing is folklore; treat "seconds to a couple of minutes" as the safe range (GitHub's own docs say "a couple of minutes" per project).

### Gaps
- No primary study or named recruiter/hiring-manager survey on README reading time or content. No Hacker News or Reddit threads were retrieved in this pass (search surfaced none specific to portfolio READMEs), so community-forum sentiment is represented only by DEV Community posts.

## How long should a README be, and what makes one skimmable?

### Takeaway
Treat the README as a landing page: short top-level, with depth moved to `docs/` or collapsed `<details>` sections. No authoritative line count exists; guidance is qualitative.

### Cited Findings
- GitHub says keep the README to what developers need to get started/contribute, with longer documentation in a wiki; content beyond 500 KiB is truncated; GitHub auto-generates a table of contents (Outline menu) from headings; prefer relative links. — [GitHub Docs: About READMEs](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes)
- Skimmability tips from one maintainer post (experience-based, no metrics): paragraphs under 3 sentences, bold key terms in each section's first sentence, tables for options, path from landing to running code in under 30 seconds (one install command, one usage snippet), keep main README lean and move detail to `/docs` and `<details>` blocks; keep examples current and ideally tied to tests ("The 500-line README" is a headline, not a measured threshold). — [ofershap, DEV](https://dev.to/ofershap/8-readme-mistakes-killing-your-github-stars-and-how-to-fix-them-ong)
- A popular-repo analysis claims top repos front-load a four-part structure in the first ~50 lines: one-sentence description, screenshot/GIF, installation, short quick start; architecture, API docs and contributing come after. — [0012303, DEV](https://dev.to/0012303/i-analyzed-10000-github-readmes-the-top-repos-all-do-this-596n) (see caveats under visuals)
- GitHub supports collapsed sections via `<details>`/`<summary>`; a blank line is needed before Markdown inside them to render properly. — [GitHub Docs: collapsed sections](https://docs.github.com/en/enterprise-server@3.18/get-started/writing-on-github/working-with-advanced-formatting/organizing-information-with-collapsed-sections) (as summarized by search)
- A 5+ section README benefits from a table of contents (template advice) — surfaced via search summary, not independently fetched.

### Inferences
- A reasonable target for a portfolio README: roughly one to two screens before the first "reference" material; everything else collapsed or linked. (My synthesis, not a sourced number.)
- Because GitHub auto-generates an outline, a manual TOC is optional for short READMEs.

### Gaps
- No credible data on ideal README word/line count. The only numbers (500-line, 50-line) are rhetorical or from an unreliable analysis.

## Which visual elements help most and where to place them?

### Takeaway
A screenshot or short GIF/demo directly under the one-line pitch is the most repeated recommendation; live demo link next; architecture diagrams are useful but belong lower or collapsed.

### Cited Findings
- Place a demo GIF/screenshot right after the opening hook, before the feature list. — [ofershap, DEV](https://dev.to/ofershap/8-readme-mistakes-killing-your-github-stars-and-how-to-fix-them-ong)
- Star-bucket analysis: screenshot/GIF present in 89% of 10K+ star repos, 45% of 100-1K, 12% of under-10 star repos; one-line install 94%/67%/34%; badges 78%/41%/15%. Caveats: correlation only, selection method and sample sizes per bucket not given, author promotes own paid services. — [0012303, DEV](https://dev.to/0012303/i-analyzed-10000-github-readmes-the-top-repos-all-do-this-596n)
- "Proof beats description": demos, screenshots, GIFs and deployment links let readers see it works. — [kazkozdev, DEV](https://dev.to/kazkozdev/i-studied-how-github-readmes-are-actually-evaluated-here-are-the-5-things-that-matter-2epd)
- GIF guidance seen in search summaries: roughly 15-30 seconds and under ~5 MB; PNG for static screenshots; store media in a repo folder like `demo/`; outdated screenshots are worse than none. (Aggregated from several DEV posts; not individually verified.)
- GitHub renders Mermaid in fenced code blocks; advice: keep labels short, verify rendering on GitHub because other renderers (VS Code, npm, PDF) differ; example of Mermaid inside a collapsed "Development details" section. — surfaced via search summary ([JuliaAstro PR](https://github.com/JuliaAstro/JuliaAstro.github.io/pull/179/files), [marcelo_earth, DEV](https://dev.to/marcelo_earth/enhance-your-readmes-with-native-mermaid-diagrams-3g7l)); not fetched in full.
- Underdog lists a "brief architecture overview" (main components, services, design choices) as a README element. — [Underdog.io](https://underdog.io/blog/what-hiring-managers-look-for-on-github)

### Inferences
- For a local-only tool (no live demo possible), a short screen-recording GIF of the core flow plus one result artifact (e.g. a sample output) substitutes for a live demo.
- A simple Mermaid/text architecture diagram is best placed below the quick start or in a collapsed section, since it serves the engineer who keeps reading, not the 10-second skimmer.

### Gaps
- No evidence comparing GIF vs static screenshot vs video for recruiter impressions. No source quantifying the effect of architecture diagrams on perceived credibility.

## How should problem/solution be framed, and how should proof (badges, tests/CI) be shown?

### Takeaway
Lead with a concrete one-line value statement (what, for whom, what problem), include motivation and the hardest decision, and show proof via working demo, passing CI/tests that cover real behavior, and a few meaningful badges only.

### Cited Findings
- Open with a concrete value statement rather than a generic description (example: name the benefit and a measurable property). — [ofershap, DEV](https://dev.to/ofershap/8-readme-mistakes-killing-your-github-stars-and-how-to-fix-them-ong)
- Include the problem, the motivation (shows product judgment) and an architecture/design-choices note. — [Underdog.io](https://underdog.io/blog/what-hiring-managers-look-for-on-github)
- Write about design decisions and the hardest problem solved. — [Frank Oge, DEV](https://dev.to/frankdotdev/why-i-close-your-portfolio-after-10-seconds-and-how-to-keep-me-reading-3me2)
- Impact claims need grounding in a real risk or shipped result. — [Anand Pawar, DEV](https://dev.to/qawalah/3-portfolio-mistakes-hiring-managers-spot-instantly-32ma)
- Tests/CI are persuasive only on substantial work; trivial-app CI is weak evidence. — [kazkozdev, DEV](https://dev.to/kazkozdev/i-studied-how-github-readmes-are-actually-evaluated-here-are-the-5-things-that-matter-2epd)
- Badge guidance: use ~3-5 (e.g. CI status, version, license) — [ofershap, DEV](https://dev.to/ofershap/8-readme-mistakes-killing-your-github-stars-and-how-to-fix-them-ong). Opposing views exist: curl maintainers questioned README clutter from badges ([curl mailing list 2022](https://curl.se/mail/lib-2022-10/0051.html)); a Checkstyle issue found many badges at the top confusing for newcomers and suggested moving them to the end ([Checkstyle issue](https://github-redirect.dependabot.com/checkstyle/checkstyle/issues/14837)); defenders call well-chosen dynamic badges a TL;DR that stays current ([daily.dev](https://daily.dev/blog/readme-badges-github-best-practices)). (Opinions from search summaries; not fetched in full.)
- Include a build/test status badge as a profile plus. — [hexshift, DEV](https://dev.to/hexshift/what-recruiters-look-for-in-a-github-profile-and-how-to-optimize-yours-j0e)

### Inferences
- For this repo's own context: a README that states the guardrails (never invents facts/numbers, one page, contact details kept out of prompts) as verifiable properties, each pointing to a test, would convert claims into proof. This is my synthesis, not a cited recommendation.
- A short "Design decisions / trade-offs" section matches the single most repeated hiring-reviewer ask.

### Gaps
- No source measured whether badges raise or lower recruiter trust. No source specific to AI/LLM projects about how to present truthfulness guarantees or evals.

## What common mistakes hurt credibility?

### Takeaway
The recurring killers: no explanation of purpose, no proof it runs, stack-list-only write-ups, generic/tutorial projects, broken/stale content, badge clutter, and walls of text. Evidence for "internal process notes" and "unfinished checklists" specifically is thin.

### Cited Findings
- No/weak README, no run instructions, no screenshot or demo, unclear scope; pinning ambitious unfinished work instead of a smaller complete project. — [Underdog.io](https://underdog.io/blog/what-hiring-managers-look-for-on-github)
- Generic tutorial-style projects (weather app, to-do list, Netflix clone), no live demo, stack-only write-ups, generic "passionate developer" lines. — [robobobboy](https://dev.to/robobobboy/i-audited-50-developer-portfolios-heres-what-they-all-get-wrong-j84), [Frank Oge](https://dev.to/frankdotdev/why-i-close-your-portfolio-after-10-seconds-and-how-to-keep-me-reading-3me2)
- Badge spam (example "12 badges"), slow install path, writing for readers not scanners, a 500-line README, outdated examples. — [ofershap](https://dev.to/ofershap/8-readme-mistakes-killing-your-github-stars-and-how-to-fix-them-ong)
- Stale "currently building" notes read poorly; keep the README current; committed secrets/.env files look careless; unchanged forks are a red flag (search-result summary of several career blogs, e.g. [jsgurujobs, DEV](https://dev.to/jsgurujobs/portfolio-code-that-gets-you-hired-what-recruiters-actually-see-in-your-github-h9n); not fetched in full).
- Broken links, missing documentation, no license, default commit messages, unclear repo names. — [hexshift, DEV](https://dev.to/hexshift/what-recruiters-look-for-in-a-github-profile-and-how-to-optimize-yours-j0e)
- Leading with tech stack instead of outcome; missing license as professional signal (search summary of DEV posts; not fetched).

### Inferences
- "Internal process notes" (ticket ledgers, agent/subagent workflow, milestone checklists) and unchecked `- [ ]` task lists are not named in any source I fetched, but follow from the stated principles: they force "detective work," signal unfinished work (Underdog), and push reader-relevant content down. Recommend moving them to `docs/` or CONTRIBUTING and keeping the README reader-facing. This is my inference.
- A visible roadmap is fine if short and framed as "Known limitations / Next"; long unchecked lists read as abandoned.

### Gaps
- No source directly addressing internal process notes, TODO checklists in READMEs, or AI-agent workflow docs in portfolio READMEs.
- Reddit/HN first-hand threads not retrieved; "over-badging" evidence comes from mailing lists/issues and blog posts rather than recruiter statements.
