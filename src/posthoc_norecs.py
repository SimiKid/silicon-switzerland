"""Post hoc check (6 December 2026): the official silicon setup without any recommendation.

Run: uv run python -m src.posthoc_norecs

Compares two runs on the same 1001 personas (data/processed/personas_posthoc_norecs.csv, one
third of each canton of the official 3000):
  final_v4_sonnet            the official run of 22 November (with recommendations)
  posthoc_norecs_v4_sonnet   the same prompt v4 on Sonnet with --no-recs (no Federal Council and
                             Parliament block, no own party line), run on 6 December
  posthoc_norecs_neutral_v4_sonnet   as above, plus --neutral-texts: argument lines say
                             "Supporters" or "Opponents" instead of who holds the position
                             (scored only if its answers exist)
Both use the official weights (canton weights and turnout weighting). Writes

  predictions/post_hoc/silicon_norecs_v4_sonnet.csv   national yes share per proposal, both runs
  outputs/posthoc_norecs_parties.csv                  mean yes per party, both runs (unweighted)
  outputs/posthoc_baseline_sonnet.csv                 Sonnet without a persona, yes share of 30
                                                      answers per proposal, three versions (if run)

Post hoc: run after the vote, never part of the frozen predictions. Four proposals are a very
small sample.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import yaml

from src.aggregate import canton_weights, silicon_national
from src.ess import load_turnout_propensity
from src.evaluate import latest_result_file, official
from src.silicon import load_answers, load_votes

P = Path("data/processed")
PERSONAS = P / "personas_posthoc_norecs.csv"
RUNS = {"with_recs": "final_v4_sonnet", "no_recs": "posthoc_norecs_v4_sonnet",
        "no_recs_neutral": "posthoc_norecs_neutral_v4_sonnet"}
RESPONSES = Path("outputs/responses")
OUT_NATIONAL = Path("predictions/post_hoc/silicon_norecs_v4_sonnet.csv")
OUT_PARTIES = Path("outputs/posthoc_norecs_parties.csv")
OUT_BASELINE = Path("outputs/posthoc_baseline_sonnet.csv")
BASELINES = {"with_recs": "baseline_nopersona_sonnet", "no_recs": "baseline_nopersona_sonnet_norecs",
             "no_recs_neutral": "baseline_nopersona_sonnet_norecs_neutral"}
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
    answers = {name: voting_answers(run, personas) for name, run in RUNS.items()
               if (RESPONSES / f"{run}.jsonl").exists()}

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
        rows.append(row)
    nat = pd.DataFrame(rows).assign(label="post hoc, not frozen")
    OUT_NATIONAL.parent.mkdir(parents=True, exist_ok=True)
    nat.to_csv(OUT_NATIONAL, index=False)

    pair = answers["with_recs"][["anr", "persona_id", "party"]]
    for name, a in answers.items():
        pair = pair.merge(a[["anr", "persona_id", "p_yes"]].rename(columns={"p_yes": f"yes_{name}"}),
                          on=["anr", "persona_id"], validate="one_to_one")
    yes_cols = [f"yes_{name}" for name in answers]
    parties = pair.groupby(["anr", "party"])[yes_cols].mean().mul(100).reset_index()
    parties["n"] = pair.groupby(["anr", "party"]).size().to_numpy()
    parties.to_csv(OUT_PARTIES, index=False)

    baseline_rows = []
    for name, run in BASELINES.items():
        path = RESPONSES / f"{run}.jsonl"
        if not path.exists():
            continue
        for line in path.open():
            r = json.loads(line)
            if r["anr"] in real:
                baseline_rows.append({"version": name, "anr": r["anr"], "yes": json.loads(r["raw"])["choice"] == "yes"})
    if baseline_rows:
        b = pd.DataFrame(baseline_rows)
        base = (b.groupby(["anr", "version"])["yes"].agg(n="size", yes_share=lambda y: 100.0 * y.mean())
                .reset_index().assign(result=lambda t: t["anr"].map(real)))
        base.to_csv(OUT_BASELINE, index=False)
        print(base.pivot(index="anr", columns="version", values="yes_share").round(1).assign(result=real).to_string())

    print(nat.drop(columns=["title", "label"]).round(1).to_string(index=False))
    print("mean absolute error: " + ", ".join(f"{name} {nat[f'error_{name}'].abs().mean():.1f}" for name in answers)
          + " (four proposals, a very small sample)")


if __name__ == "__main__":
    main()
