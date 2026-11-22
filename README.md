# Silicon Switzerland

Do simulated voters get as close to a Swiss vote result as a statistical model, and does either
beat the poll? We predict the national yes share of the four federal proposals of 29 November
2026 with two approaches and compare them with the official result and the second SRG poll.

- Approach A, silicon sample: a language model answers as simulated Swiss voters.
- Approach B, statistical model: trained on past federal votes and canton data.

Predictions are frozen on Friday 27 November 2026, 18:00.

## Setup

```bash
uv sync
```

The silicon sample needs an API key in the environment. It is never stored in the repository.

```bash
export ANTHROPIC_API_KEY=...
```

## Status

M0 (setup and data reconnaissance) is done. No pipeline code exists yet. One-command runs are
added here with M1.

## Where things are

| Path | Content |
|---|---|
| `config/proposals.yaml` | The four proposals with recommendations and sources |
| `config/model.yaml` | Persona model settings and prices |
| `data/raw/` | Downloads, never edited. Listed in `docs/data_sources.md` with hashes |
| `data/benchmarks/srg_wave2.yaml` | SRG poll values. Benchmark only, never a model input |
| `docs/design_proposal.md` | Design, cost estimate, open decisions |
| `docs/decisions.md`, `docs/limitations.md`, `docs/verification_log.md` | Project logs |
| `predictions/` | Frozen predictions. Later runs go to `predictions/post_hoc/` |

## Team rules

Work on a branch named `<type>/<short-description>`. One-line Conventional Commit messages.
Changes reach `main` through a pull request reviewed by another team member.
