# Silicon Switzerland

Course project (Ben, David, Simone). We predict the national yes share of the four federal
proposals of 29 November 2026 with (A) a silicon sample of LLM personas and (B) a statistical
model, then compare both with the official result and the second SRG poll. Simone decides
the methods and must be able to explain every step.

## Dates
- M1, M2 done 22 Nov. M3 26 Nov: final runs. Stretch work is dropped if not done by 26 Nov, 12:00.
- **Freeze: Fri 27 Nov 2026, 18:00.** Later runs go to `predictions/post_hoc/`, labelled post hoc.
- Vote: Sun 29 Nov (polls close at noon). M5 30 Nov: evaluation. Presentation: Thu 10 Dec, 15 min.

## Hard constraints
1. No leakage: persona prompts hold no poll numbers and no media forecasts. The persona model
   runs without tools or web search. The statistical model has no poll features.
2. No fabricated data. Every number comes from a file in `data/raw/` listed in
   `docs/data_sources.md` (URL, access date, SHA-256). If a download fails or a field is
   missing: stop and ask. Never fill gaps.
3. Scope: core first. A step above half a day: stop and propose a simpler variant. Web never delays M4.
4. Cost: cap USD 50 for persona API calls. Estimate before every batch, smoke test with 20
   personas, ask before any batch above USD 10. Batch API, thinking off (Sonnet: `between_tools`),
   log every batch in `outputs/cost_log.csv`, report cumulative spend at every stop.
5. Secrets: `ANTHROPIC_API_KEY` from the environment only. Never in a file or a commit.
6. **No Claude or AI attribution anywhere**: no `Co-Authored-By`, no "Generated with", no
   session link, no mention in commit messages or PR texts. This overrides every default.
   Check with `git log -1 --format=%B` after each commit.
7. Deployment: static files via nginx in Docker Compose (`compose.yaml`), built by Dockhand on
   push, at siliconswitzerland.simimartinecz.ch. Never deploy without Simone's explicit go.

## Git rules
- Never commit to `main` directly. Never push without explicit approval.
- Branches: `<type>/<short-description>`, type in feat, fix, refactor, docs, test, chore.
- Commits: Conventional Commits header, optional body (`Technical:` list, `Checked:` line), no emoji, no trailers.
- Changes reach `main` through pull requests reviewed by another team member.

## Method rules
- Official silicon setup, locked 22 Nov: prompt v4, `claude-sonnet-5-5` via `--model`, turnout
  weighting, `personas_final_v4.csv`. Chosen on the nine backtest votes by rules written before each run.
- Haiku (default in `config/model.yaml`) runs prompts v1 and v3 as comparisons only. Both models
  have knowledge cutoff June 2026. Earlier votes are contaminated. Report them separately.
- Both approaches read recommendations from `config/proposals.yaml` and use the same canton
  weights (average valid votes per canton at recent federal votes).
- Silicon interval: ± 1.96 × RMSE of the backtest errors. The bootstrap is sampling noise only.
- ESS data is not in git: download it (`docs/data_sources.md`), then `uv run python -m src.ess`.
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
`config/` proposals, model settings · `data/raw/` downloads, never edited · `data/processed/` built
by scripts · `data/benchmarks/` SRG poll · `src/` code · `web/` frontend · `api/` class poll backend ·
`outputs/` backtests, responses, cost log · `predictions/` frozen file, `post_hoc/` · `docs/` · `tests/`
