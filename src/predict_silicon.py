"""Silicon predictions for the four proposals of 29 November from a finished run.

Run (official configuration):
  uv run python -m src.predict_silicon --run final_v4_sonnet --personas data/processed/personas_final_v4.csv \
      --turnout-weights --errors outputs/silicon_backtest_v4_sonnet_turnout.csv

Writes outputs/silicon_final_<run>.csv (national yes share with interval, one row per proposal) and
outputs/silicon_final_<run>_cantons.csv (yes share per canton). Not a frozen prediction: the frozen
file is written separately before the freeze.

Interval (docs/decisions.md): prediction plus or minus 1.96 times the root mean square of the
national backtest errors of the same configuration, a 95 percent interval if the errors follow a
normal distribution. It rests on nine past votes. The bootstrap interval, which covers only the
random draw of personas, is reported next to it for comparison.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from src.aggregate import bootstrap_national, canton_weights, canton_yes_shares, silicon_national
from src.silicon import load_answers, load_votes

P = Path("data/processed")
OUT = Path("outputs")
PROPOSALS = ["690", "691", "692", "693"]
VOTE_DATE = "2026-11-29"


def error_half_width(errors: pd.Series, z: float = 1.96) -> float:
    """Half the width of the error-based interval.

    Args:
        errors: National backtest errors (prediction minus real result) in percentage points.
        z: Normal quantile; 1.96 gives a 95 percent interval.

    Returns:
        z times the root mean square error, in percentage points.

    Raises:
        ValueError: If there are no errors.
    """
    e = errors.dropna().astype(float)
    if e.empty:
        raise ValueError("no backtest errors to build the interval from")
    return float(z * np.sqrt((e ** 2).mean()))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--personas", required=True)
    ap.add_argument("--errors", required=True, help="backtest score file of the same configuration")
    ap.add_argument("--turnout-weights", action="store_true")
    a = ap.parse_args()

    personas = pd.read_csv(a.personas, keep_default_na=False)
    ans = load_answers(a.run, personas)
    ans = ans[ans["anr"].isin(PROPOSALS)]
    wcol = None
    if a.turnout_weights:
        from src.ess import load_turnout_propensity

        ans = ans.merge(load_turnout_propensity()[["age_band", "education", "propensity"]],
                        on=["age_band", "education"], how="left", validate="many_to_one")
        if ans["propensity"].isna().any():
            raise ValueError("some personas have no turnout propensity")
        wcol = "propensity"

    half = error_half_width(pd.read_csv(a.errors)["silicon_err"])
    votes = load_votes()
    w = canton_weights(pd.read_csv(P / "vote_canton.csv", dtype={"anr": str}), before=VOTE_DATE)
    rows, cantons = [], []
    for anr, g in ans.groupby("anr"):
        pred = silicon_national(g, w, weight_col=wcol)
        lo, hi = bootstrap_national(g, w, weight_col=wcol)
        rows.append({"anr": anr, "title": votes.at[anr, "title_en"], "run": a.run, "n_answers": len(g),
                     "silicon": pred, "interval_lo": max(0.0, pred - half), "interval_hi": min(100.0, pred + half),
                     "interval_half_width": half, "bootstrap_lo": lo, "bootstrap_hi": hi,
                     "turnout_weighted": bool(wcol)})
        cantons.append(canton_yes_shares(g, weight_col=wcol).rename("silicon").reset_index().assign(anr=anr))
    nat = pd.DataFrame(rows)
    if set(nat["anr"]) != set(PROPOSALS):
        raise ValueError(f"run {a.run} lacks proposals: {sorted(set(PROPOSALS) - set(nat['anr']))}")
    nat.to_csv(OUT / f"silicon_final_{a.run}.csv", index=False)
    pd.concat(cantons)[["anr", "canton", "silicon"]].to_csv(OUT / f"silicon_final_{a.run}_cantons.csv", index=False)
    print(nat[["anr", "title", "silicon", "interval_lo", "interval_hi", "bootstrap_lo", "bootstrap_hi"]]
          .round(1).to_string(index=False))
    print(f"interval: prediction +/- {half:.1f} points (1.96 x RMSE of {a.errors}). Not frozen.")


if __name__ == "__main__":
    main()
