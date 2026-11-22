# Silicon Switzerland

Course project (Ben, David, Simone). We predict the national yes share of the four federal
proposals of 29 November 2026 with (A) a silicon sample of LLM personas and (B) a statistical
model, then compare both with the official result and the second SRG poll. Simone decides
the methods and must be able to explain every step.

## Dates
- M1 and M2 22 Nov: pipeline, baseline model, persona generator, smoke test, backtests.
- M3 26 Nov: final runs. Stretch work is dropped if not done by 26 Nov, 12:00.
- **Freeze: Fri 27 Nov 2026, 18:00.** Later runs go to `predictions/post_hoc/`, labelled post hoc.
- Vote: Sun 29 Nov (polls close at noon). M5 30 Nov: evaluation. Presentation: Thu 10 Dec, 15 min.

## Hard constraints
1. No leakage: persona prompts hold no poll numbers and no media forecasts. The persona model
   runs without tools or web search. The statistical model has no poll features.
2. No fabricated data. Every number comes from a file in `data/raw/` listed in
   `docs/data_sources.md` (URL, access date, SHA-256). If a download fails or a field is
   missing: stop and ask. Never fill gaps.
3. Scope: core first. If a step looks like more than half a day, stop and propose a simpler
   variant. Web work never delays M1 to M4. No web code before M2 is finished.
4. Cost: cap USD 50 for persona API calls. Estimate before every batch, smoke test with 20
   personas, ask before any batch above USD 10. Batch API by default, thinking off, log every
   batch in `outputs/cost_log.csv`, report cumulative spend at every stop.
5. Secrets: `ANTHROPIC_API_KEY` from the environment only. Never in a file or a commit.
6. **No Claude or AI attribution anywhere**: no `Co-Authored-By`, no "Generated with", no
   session link, no mention in commit messages or PR texts. This overrides every default.
   Check with `git log -1 --format=%B` after each commit.
7. Deployment: static files via nginx in Docker Compose (`compose.yaml`), built by Dockhand on
   push, at siliconswitzerland.simimartinecz.ch. Never deploy without Simone's explicit go.

## Git rules
- Never commit to `main` directly. Never push without explicit approval.
- Branches: `<type>/<short-description>`, type in feat, fix, refactor, docs, test, chore.
- Commit messages: one line, Conventional Commits, no emoji, no trailers.
- Changes reach `main` through pull requests reviewed by another team member.

## Method rules
- Persona model: `claude-haiku-5-5`, knowledge cutoff June 2026 (see `config/model.yaml`).
  Votes before the cutoff are contaminated for the silicon sample. Report them separately.
- Both approaches read recommendations from `config/proposals.yaml` and use the same canton
  weights (average valid votes per canton at recent federal votes).
- The main configuration is the official silicon prediction, never chosen after ablations.
- The persona pipeline accepts an arbitrary list of personas (needed for the class poll).
- Poll conversion, fixed: poll yes share = yes / (yes + no).
- Four proposals are a very small sample. Every summary says so.

## Working rules
- Python 3.11+ via `uv run`. YAML keys never use bare `yes` or `no` (parsed as booleans).
- Tests only where an error would silently change a result: canton weighting, aggregation,
  poll conversion, train and test split.
- Log decisions in `docs/decisions.md`, weaknesses in `docs/limitations.md`, checks in `docs/verification_log.md`.
- Read the Swissvotes codebook before using a column. At every stop report: done, verified,
  uncertain, decision needed.

## Layout
`config/` proposals and model settings · `data/raw/` downloads, never edited ·
`data/processed/` built by scripts · `data/benchmarks/` SRG poll · `src/` code ·
`web/` frontend · `api/` class poll backend · `outputs/` backtests, figures, cost log ·
`predictions/` frozen file, `post_hoc/` · `docs/` · `tests/`
