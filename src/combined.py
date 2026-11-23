"""Combined forecast: the plain average of the silicon and the statistical forecast.

Run: uv run python -m src.combined

The weights are fixed in advance at 50/50 and are not estimated: nine backtest votes are far
too few to estimate weights, and simple averages beat estimated weights in small samples.
The interval follows the silicon rule: forecast plus or minus 1.96 times the RMSE of the
combined backtest errors.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from src.predict_silicon import error_half_width

OUT = Path("outputs")
W_SILICON = 0.5  # fixed before looking at any combined result; the statistical model gets 1 - W_SILICON


def combine(silicon: pd.Series | float, statmodel: pd.Series | float, w_silicon: float = W_SILICON):
    """Weighted average of the two forecasts, in percent.

    Args:
        silicon: Silicon forecast of the yes share.
        statmodel: Statistical forecast of the yes share.
        w_silicon: Weight of the silicon forecast, between 0 and 1.

    Returns:
        The combined forecast, same type as the inputs.

    Raises:
        ValueError: If the weight is outside 0 to 1.
    """
    if not 0.0 <= w_silicon <= 1.0:
        raise ValueError("w_silicon must be between 0 and 1")
    return w_silicon * silicon + (1.0 - w_silicon) * statmodel


def score(err: pd.Series) -> dict:
    return {"mae": float(err.abs().mean()), "rmse": float(np.sqrt((err ** 2).mean())), "bias": float(err.mean())}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--backtest", default=str(OUT / "silicon_backtest_v4_sonnet_turnout.csv"),
                    help="backtest score file of the official silicon configuration (has silicon, statmodel, actual)")
    ap.add_argument("--silicon", default=str(OUT / "silicon_final_v4_sonnet.csv"))
    ap.add_argument("--statmodel", default=str(OUT / "statmodel_final.csv"))
    ap.add_argument("--out", default=str(OUT / "combined_final.csv"))
    a = ap.parse_args()

    bt = pd.read_csv(a.backtest, dtype={"anr": str})
    bt["combined"] = combine(bt["silicon"], bt["statmodel"])
    rows = []
    for name in ("silicon", "statmodel", "combined"):
        err = bt[name] - bt["actual"]
        rows.append({"forecast": name, **score(err), "mae_clean": float(err[bt["group"] == "clean"].abs().mean())})
    print(f"Backtest, {len(bt)} votes ({(bt['group'] == 'clean').sum()} clean):")
    print(pd.DataFrame(rows).round(2).to_string(index=False))
    half = error_half_width(bt["combined"] - bt["actual"])

    sil = pd.read_csv(a.silicon, dtype={"anr": str})[["anr", "title", "silicon"]]
    stat = pd.read_csv(a.statmodel, dtype={"anr": str})[["anr", "national"]].rename(columns={"national": "statmodel"})
    final = sil.merge(stat, on="anr", validate="one_to_one")
    if len(final) != len(sil) or len(final) != len(stat):
        raise ValueError("silicon and statistical forecasts do not cover the same proposals")
    final["combined"] = combine(final["silicon"], final["statmodel"])
    # How far the two approaches are apart: a large gap means the combined forecast is less sure.
    # Reported only; it does not change the forecast or the interval.
    final["disagreement"] = (final["silicon"] - final["statmodel"]).abs()
    final["interval_lo"] = (final["combined"] - half).clip(0, 100)
    final["interval_hi"] = (final["combined"] + half).clip(0, 100)
    final["interval_half_width"] = half
    final["w_silicon"] = W_SILICON
    final.to_csv(a.out, index=False)
    print(final[["anr", "silicon", "statmodel", "combined", "interval_lo", "interval_hi", "disagreement"]].round(1).to_string(index=False))
    print(f"Interval: combined plus or minus {half:.1f} points (1.96 x RMSE on {len(bt)} backtest votes). Not frozen.")


if __name__ == "__main__":
    main()
