# Silicon Switzerland

Do simulated voters get as close to a Swiss vote result as a statistical model, and does either
beat the poll? We predict the national yes share of the four federal proposals of 29 November
2026 with two approaches and compare them with the official result and the second SRG poll.

- Approach A, silicon sample: a language model answers as simulated Swiss voters.
- Approach B, statistical model: trained on past federal votes and canton data.

The predictions were frozen on Friday 27 November 2026, 18:00. The comparison with the result is in
`docs/evaluation.md`, the checks after the vote are in `docs/posthoc_analysis.md`.

## Setup

```bash
uv sync
```

The silicon sample needs an API key in the environment. It is never stored in the repository.

```bash
export ANTHROPIC_API_KEY=...
```

## Commands

```bash
uv run python -m src.download      # BFS tables into data/raw/bfs/ (skips existing files)
uv run python -m src.data          # build data/processed/
uv run python -m src.personas --n 3000 --out data/processed/personas_final_v2.csv    # with party tie (prompt v2)
uv run python -m src.personas --n 3000 --no-attachment --out data/processed/personas_final.csv   # prompt v1
uv run python -m src.personas --base data/processed/personas_backtest.csv --out data/processed/personas_backtest_v2.csv
uv run python -m src.ess          # Swiss ESS respondents, needs the ESS download (docs/data_sources.md)
uv run python -m src.personas --base data/processed/personas_backtest_v2.csv --add-attitudes --out data/processed/personas_backtest_v4.csv
uv run python -m src.statmodel     # forward validation of the statistical model
uv run python -m src.statmodel --predict   # unfrozen predictions for the four proposals
uv run python -m src.research all        # research round of 24 November, see docs/model_research.md
uv run python -m src.polls                # SRG poll history from gfs.bern (benchmark data)
uv run python -m src.poll_model           # labelled extra: the model with poll, see docs/model_research.md section 11
uv run python -m src.freeze --check       # compare predictions/frozen_2026-11-27.json with the current outputs
uv run python -m src.evaluate             # frozen predictions against the official result, see docs/evaluation.md
uv run python -m src.posthoc_groups       # after the vote: groups, reasons and age mix, see docs/posthoc_analysis.md
uv run python -m src.export_web           # copy the frozen file and the persona explorer data to web/data/
uv run python -m src.silicon show --anr 690 --row 3   # print one full persona prompt (v2), no API call
uv run pytest
```

Paid runs (need the API key, cost is logged in `outputs/cost_log.csv`):

```bash
# official configuration: prompt v4, Sonnet 5.5, turnout weighting (needs src.ess first)
uv run python -m src.silicon run --run final_v4_sonnet --prompt v4 --model claude-sonnet-5-5 --anr 690 691 692 693 --personas data/processed/personas_final_v4.csv --mode batch
uv run python -m src.backtest_silicon --run backtest_v4_sonnet --personas data/processed/personas_backtest_v4.csv --turnout-weights --out outputs/silicon_backtest_v4_sonnet_turnout.csv
# comparisons on the four proposals: --run final_v1_haiku --prompt v1 (personas_final.csv), --run final_v3_haiku --prompt v3 (personas_final_v2.csv)
uv run python -m src.predict_silicon --run final_v4_sonnet --personas data/processed/personas_final_v4.csv --turnout-weights --errors outputs/silicon_backtest_v4_sonnet_turnout.csv   # free, prediction + 95% interval
uv run python -m src.silicon run --run smoke_v2 --anr 689 --personas data/processed/personas_backtest_v2.csv --limit 20 --mode sync
uv run python -m src.silicon probe --anr 677 678 679 680 681 686 687 688 689
uv run python -m src.silicon run --run backtest_v2 --anr 677 678 679 680 681 686 687 688 689 --personas data/processed/personas_backtest_v2.csv --mode batch
uv run python -m src.backtest_silicon --run backtest_v2 --personas data/processed/personas_backtest_v2.csv --out outputs/silicon_backtest_v2.csv   # free, scores the cached answers
# prompt v1 (approved prompt of 22 November): add --prompt v1 and use the persona files without _v2
uv run python -m src.backtest_silicon --run backtest --personas data/processed/personas_backtest.csv
```

## Status

All milestones are done. Both approaches were backtested (`outputs/backtest_report.md`), frozen before
the vote and compared with the official result (`docs/evaluation.md`). Runs after the freeze are in
`predictions/post_hoc/` and are labelled post hoc. Four proposals are a very small sample.

## Where things are

| Path | Content |
|---|---|
| `config/proposals.yaml` | The four proposals with recommendations and sources |
| `config/model.yaml` | Persona model settings and prices |
| `config/proposal_texts.yaml` | English proposal texts for the persona prompts |
| `data/raw/` | Downloads, never edited. Listed in `docs/data_sources.md` with hashes |
| `data/benchmarks/srg_wave2.yaml` | SRG poll values. Benchmark only, never a model input |
| `docs/design_proposal.md` | Design, cost estimate, open decisions |
| `docs/model_handover.md` | Backtest findings, explanations and open decisions for the modelling work |
| `docs/frontend.md` | Frontend guide: how it works, design rules, poll privacy rules |
| `docs/decisions.md`, `docs/limitations.md`, `docs/verification_log.md` | Project logs |
| `docs/evaluation.md`, `docs/posthoc_analysis.md` | Result against the predictions, and the checks after the vote |
| `predictions/` | Frozen predictions. Later runs go to `predictions/post_hoc/` |

## Team rules

Work on a branch named `<type>/<short-description>`. Conventional Commit messages, with an optional body.
Changes reach `main` through a pull request reviewed by another team member.
