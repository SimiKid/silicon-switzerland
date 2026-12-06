"""Post hoc check (6 December 2026): the official silicon setup without any recommendation.

Run: uv run python -m src.posthoc_norecs

Compares two runs on the same 1001 personas (data/processed/personas_posthoc_norecs.csv, one
third of each canton of the official 3000):
  final_v4_sonnet            the official run of 22 November (with recommendations)
  posthoc_norecs_v4_sonnet   the same prompt v4 on Sonnet with --no-recs (no Federal Council and
                             Parliament block, no own party line), run on 6 December
Both use the official weights (canton weights and turnout weighting). Writes

  predictions/post_hoc/silicon_norecs_v4_sonnet.csv   national yes share per proposal, both runs
  outputs/posthoc_norecs_parties.csv                  mean yes per party, both runs (unweighted)

Post hoc: run after the vote, never part of the frozen predictions. Four proposals are a very
small sample.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import yaml

from src.aggregate import canton_weights, silicon_national
from src.ess import load_turnout_propensity
from src.evaluate import latest_result_file, official
from src.silicon import load_answers, load_votes

P = Path("data/processed")
PERSONAS = P / "personas_posthoc_norecs.csv"
RUNS = {"with_recs": "final_v4_sonnet", "no_recs": "posthoc_norecs_v4_sonnet"}
OUT_NATIONAL = Path("predictions/post_hoc/silicon_norecs_v4_sonnet.csv")
OUT_PARTIES = Path("outputs/posthoc_norecs_parties.csv")
VOTE_DATE = "2026-11-29"


def voting_answers(run: str, personas: pd.DataFrame) -> pd.DataFrame:
    """Answers of one run for the given personas, with the turnout propensity as weight."""
    ans = load_answers(run, personas)
    ans = ans.merge(load_turnout_propensity()[["age_band", "education", "propensity"]],
                    on=["age_band", "education"], how="left", validate="many_to_one")
    if ans["propensity"].isna().any():
        raise ValueError("some personas have no turnout propensity")
    return ans[ans["choice"].isin(["yes", "no"]) & ans["votes"].astype(bool)]


def main() -> None:
    cfg = yaml.safe_load(Path("config/proposals.yaml").read_text())
    result = official(latest_result_file(), cfg)["proposals"]
    real = {p["swissvotes_anr"]: result[p["id"]]["yes"] for p in cfg["proposals"]}
    personas = pd.read_csv(PERSONAS, keep_default_na=False)
    w = canton_weights(pd.read_csv(P / "vote_canton.csv", dtype={"anr": str}), before=VOTE_DATE)
    votes = load_votes()
    answers = {name: voting_answers(run, personas) for name, run in RUNS.items()}

    rows = []
    for anr in sorted(real):
        row = {"anr": anr, "title": votes.at[anr, "title_en"], "federal_council": votes.at[anr, "fc_pos"],
               "result": real[anr]}
        for name, a in answers.items():
            g = a[a["anr"] == anr]
            if len(g) != len(personas):
                raise ValueError(f"run {RUNS[name]}, vote {anr}: {len(g)} answers for {len(personas)} personas")
            row[name] = silicon_national(g, w, weight_col="propensity")
            row[f"error_{name}"] = row[name] - real[anr]
        row["shift"] = row["no_recs"] - row["with_recs"]
        rows.append(row)
    nat = pd.DataFrame(rows).assign(label="post hoc, not frozen")
    OUT_NATIONAL.parent.mkdir(parents=True, exist_ok=True)
    nat.to_csv(OUT_NATIONAL, index=False)

    with_recs, no_recs = answers["with_recs"], answers["no_recs"]
    pair = with_recs[["anr", "persona_id", "party", "p_yes"]].merge(
        no_recs[["anr", "persona_id", "p_yes"]], on=["anr", "persona_id"], suffixes=("_with_recs", "_no_recs"))
    parties = (pair.groupby(["anr", "party"])[["p_yes_with_recs", "p_yes_no_recs"]].mean().mul(100)
               .rename(columns=lambda c: c.replace("p_yes_", "yes_")).reset_index())
    parties["n"] = pair.groupby(["anr", "party"]).size().to_numpy()
    parties.to_csv(OUT_PARTIES, index=False)

    print(nat.drop(columns=["title", "label"]).round(1).to_string(index=False))
    print(f"mean absolute error: with recommendations {nat['error_with_recs'].abs().mean():.1f}, "
          f"without {nat['error_no_recs'].abs().mean():.1f} (four proposals, a very small sample)")


if __name__ == "__main__":
    main()
