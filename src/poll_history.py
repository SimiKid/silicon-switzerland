"""How far was the second SRG poll from the result on the nine backtest votes?

Run: uv run python -m src.poll_history

The poll is a benchmark, never an input. Poll numbers: data/benchmarks/srg_wave2_history.yaml.
Results and the errors of both approaches: outputs/silicon_backtest_v4_sonnet_turnout.csv (the
official silicon configuration and the statistical model on the same nine votes).
Writes outputs/poll_backtest.csv.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import yaml

from src.aggregate import poll_yes_share

POLLS = Path("data/benchmarks/srg_wave2_history.yaml")
BACKTEST = Path("outputs/silicon_backtest_v4_sonnet_turnout.csv")
OUT = Path("outputs/poll_backtest.csv")


def table() -> pd.DataFrame:
    polls = yaml.safe_load(POLLS.read_text())["polls"]
    b = pd.read_csv(BACKTEST, dtype={"anr": str})
    missing = set(b["anr"]) - set(polls)
    if missing:
        raise ValueError(f"no poll for the backtest votes {sorted(missing)}")
    b["poll_yes_pct"] = [polls[a]["yes_pct"] for a in b["anr"]]
    b["poll_no_pct"] = [polls[a]["no_pct"] for a in b["anr"]]
    b["poll_stated"] = [polls[a]["how"] == "stated" for a in b["anr"]]
    b["poll"] = [poll_yes_share(y, n) for y, n in zip(b["poll_yes_pct"], b["poll_no_pct"])]
    b["poll_err"] = b["poll"] - b["actual"]              # our fixed rule: yes / (yes + no)
    b["poll_raw_err"] = b["poll_yes_pct"] - b["actual"]  # raw yes share, undecided left out of the yes
    return b[["anr", "date", "title", "group", "actual", "poll_yes_pct", "poll_no_pct", "poll_stated", "poll",
              "silicon", "statmodel", "poll_err", "poll_raw_err", "silicon_err", "statmodel_err"]]


def poll_as_predictor() -> pd.DataFrame:
    """Evaluation only: the statistical model with the SRG poll as an extra predictor.

    Only nine votes have a poll, so small linear models are fitted on them and scored by leaving
    out one vote date at a time (votes of the same day are never used to predict each other).
    The rule is in docs/decisions.md (24 November). Nothing here is used for a forecast.

    Returns:
        One row per variant: mean absolute error on all nine votes and on the two clean votes,
        mean error, and outcomes called right.
    """
    import numpy as np

    t = table()
    y, model, poll = t["actual"].to_numpy(), t["statmodel"].to_numpy(), t["poll"].to_numpy()
    dates = t["date"].to_numpy()

    def leave_date_out(features: list[np.ndarray], intercept: bool, base: np.ndarray | None = None) -> np.ndarray:
        """Least squares on the votes of the other dates, predicted for the left-out date.
        With `base`, the model explains result minus base and base is added back."""
        x = np.column_stack(features + ([np.ones(len(y))] if intercept else []))
        target = y - (base if base is not None else 0)
        pred = np.empty(len(y))
        for day in np.unique(dates):
            train, test = dates != day, dates == day
            coef, *_ = np.linalg.lstsq(x[train], target[train], rcond=None)
            pred[test] = x[test] @ coef + (base[test] if base is not None else 0)
        return pred

    variants = {
        "model alone (official, nothing fitted)": model,
        "poll alone (nothing fitted)": poll,
        "plain average of model and poll (nothing fitted)": (model + poll) / 2,
        "poll recalibrated": leave_date_out([poll], intercept=True),
        "model plus poll as predictors": leave_date_out([model, poll], intercept=True),
        "model corrected by the gap to the poll": leave_date_out([poll - model], intercept=False, base=model),
    }
    clean = (t["group"] == "clean").to_numpy()
    rows = []
    for name, pred in variants.items():
        err = pred - y
        rows.append({"variant": name, "mae_all_nine": float(np.abs(err).mean()), "mae_two_clean": float(np.abs(err[clean]).mean()),
                     "bias": float(err.mean()), "largest_miss": float(np.abs(err).max()),
                     "outcomes_right": int(((pred > 50) == (y > 50)).sum())})
    out = pd.DataFrame(rows)
    out.to_csv(Path("outputs/poll_as_predictor.csv"), index=False)
    # the slope the full sample gives for the gap correction, to read its direction
    gap = poll - model
    slope = float((gap @ (y - model)) / (gap @ gap))
    print(out.round(1).to_string(index=False))
    print(f"gap correction on all nine votes: move the model's forecast {slope:.2f} of the way towards the poll")
    return out


def main() -> None:
    t = table()
    t.to_csv(OUT, index=False)
    print(t.drop(columns=["date", "group", "poll_stated"]).round(1).to_string(index=False))
    for label, g in (("all nine votes", t), ("six initiatives", t[t["anr"].isin(["677", "680", "681", "686", "688", "689"])]),
                     ("two clean votes", t[t["group"] == "clean"])):
        if len(g):
            row = {c: g[c].abs().mean() for c in ("poll_err", "poll_raw_err", "silicon_err", "statmodel_err")}
            hits = {c: int(((g[c] > 50) == (g["actual"] > 50)).sum()) for c in ("poll", "silicon", "statmodel")}
            print(f"{label} ({len(g)}): mean absolute error poll {row['poll_err']:.1f} (raw yes share {row['poll_raw_err']:.1f}), "
                  f"silicon {row['silicon_err']:.1f}, statistical model {row['statmodel_err']:.1f}; "
                  f"outcomes right poll {hits['poll']}, silicon {hits['silicon']}, model {hits['statmodel']}")
    print(f"mean error (bias) of the poll: {t['poll_err'].mean():+.1f} points; largest miss {t['poll_err'].abs().max():.1f}")
    print()
    poll_as_predictor()


if __name__ == "__main__":
    main()
