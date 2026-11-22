"""Score a silicon run on past votes and compare it with the statistical model.

Run: uv run python -m src.backtest_silicon --run backtest --personas data/processed/personas_backtest.csv

Writes outputs/silicon_backtest.csv. Votes are labelled by their relation to the persona
model's knowledge cutoff (June 2026): contaminated, possibly contaminated, clean.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from src.aggregate import bootstrap_national, canton_weights, canton_yes_shares, silicon_national
from src.silicon import load_answers, load_votes
from src.statmodel import actual_national

P = Path("data/processed")


def group(date: pd.Timestamp) -> str:
    if date < pd.Timestamp("2026-06-01"):
        return "contaminated"
    if date < pd.Timestamp("2026-07-01"):
        return "possibly contaminated"
    return "clean"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--personas", required=True)
    ap.add_argument("--out", default="outputs/silicon_backtest.csv")
    a = ap.parse_args()

    personas = pd.read_csv(a.personas)
    ans = load_answers(a.run, personas)
    votes = load_votes()
    vc = pd.read_csv(P / "vote_canton.csv", dtype={"anr": str}, parse_dates=["date"])
    truth = actual_national(vc)
    stat = pd.read_csv("outputs/statmodel_forward.csv", dtype={"anr": str}).set_index("anr")

    rows = []
    for anr, g in ans.groupby("anr"):
        v = votes.loc[anr]
        w = canton_weights(vc, before=v["date"])
        lo, hi = bootstrap_national(g, w)
        kt_pred = canton_yes_shares(g)
        kt_true = vc[vc["anr"] == anr].set_index("canton")["yes_share"]
        rows.append({
            "anr": anr, "date": v["date"].date(), "title": v["title_en"], "group": group(v["date"]),
            "n_answers": len(g), "share_voting": g["votes"].mean(),
            "actual": truth[anr],
            "silicon": silicon_national(g, w), "silicon_lo": lo, "silicon_hi": hi,
            "silicon_everyone_votes": silicon_national(g, w, everyone_votes=True),
            "statmodel": stat["pred"].get(anr), "baseline_legal_form": stat["baseline_legal_form"].get(anr),
            "silicon_canton_mae": float((kt_pred - kt_true).abs().mean()),
            "statmodel_canton_mae": stat["canton_mae"].get(anr),
        })
    r = pd.DataFrame(rows).sort_values("date")
    r["silicon_err"] = r["silicon"] - r["actual"]
    r["statmodel_err"] = r["statmodel"] - r["actual"]
    r.to_csv(a.out, index=False)

    pd.set_option("display.width", 220)
    print(r[["anr", "date", "group", "actual", "silicon", "silicon_lo", "silicon_hi", "silicon_everyone_votes",
             "statmodel", "share_voting", "silicon_canton_mae", "statmodel_canton_mae"]].round(1).to_string(index=False))
    summary = r.groupby("group").agg(
        n=("anr", "size"),
        silicon_mae=("silicon_err", lambda e: e.abs().mean()),
        statmodel_mae=("statmodel_err", lambda e: e.abs().mean()),
        silicon_bias=("silicon_err", "mean"),
        silicon_outcome_hit=("silicon", lambda s: ((s > 50) == (r.loc[s.index, "actual"] > 50)).mean()),
        statmodel_outcome_hit=("statmodel", lambda s: ((s > 50) == (r.loc[s.index, "actual"] > 50)).mean()),
    )
    print(summary.round(2).to_string())
    print("Small samples. Contaminated votes are not evidence of predictive skill.")


if __name__ == "__main__":
    main()
