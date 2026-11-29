"""A learned combination of the statistical model and the simulated voters (labelled extra).

Run: uv run python -m src.combined_learned

Needs the silicon backtest of the official configuration on the nine original votes
(outputs/silicon_backtest_v4_sonnet_turnout.csv) and on the 18 extra votes of 25 November
(outputs/silicon_backtest_v4_sonnet_extra_turnout.csv). The rule is in docs/decisions.md:
result = a + b x model + c x simulated voters on the logit scale, fitted forward in time; it
replaces the 50/50 average only if its forward error is at least 0.5 points lower.

All extra votes lie before the language model's knowledge cutoff, so the simulated voters may
look better on them than they are. The two votes after the cutoff are reported separately.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from src.statmodel import inv_logit, logit

OUT = Path("outputs")
FILES = [OUT / "silicon_backtest_v4_sonnet_turnout.csv", OUT / "silicon_backtest_v4_sonnet_extra_turnout.csv"]
MIN_EARLIER = 12
PASS_MARK = 0.5


def frame() -> pd.DataFrame:
    """Every backtest vote with result, statistical forecast and silicon forecast."""
    parts = [pd.read_csv(f, dtype={"anr": str}, parse_dates=["date"]) for f in FILES if f.exists()]
    d = pd.concat(parts).drop_duplicates("anr").sort_values("date").reset_index(drop=True)
    return d[["anr", "date", "title", "group", "actual", "silicon", "statmodel"]]


def fit(train: pd.DataFrame) -> np.ndarray:
    x = np.column_stack([logit(train["statmodel"]), logit(train["silicon"]), np.ones(len(train))])
    coef, *_ = np.linalg.lstsq(x, logit(train["actual"]), rcond=None)
    return coef


def apply(coef: np.ndarray, model: pd.Series, silicon: pd.Series) -> np.ndarray:
    return inv_logit(np.column_stack([logit(model), logit(silicon), np.ones(len(model))]) @ coef)


def forward(d: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for day in sorted(d["date"].unique()):
        train, test = d[d["date"] < day], d[d["date"] == day]
        if len(train) < MIN_EARLIER:
            continue
        rows.append(test.assign(learned=apply(fit(train), test["statmodel"], test["silicon"]),
                                average=(test["statmodel"] + test["silicon"]) / 2))
    return pd.concat(rows).reset_index(drop=True) if rows else pd.DataFrame()


def main() -> None:
    d = frame()
    print(f"{len(d)} backtest votes with both forecasts, {d['date'].min():%Y-%m} to {d['date'].max():%Y-%m}")
    res = forward(d)
    if res.empty:
        raise SystemExit(f"fewer than {MIN_EARLIER} earlier votes at every date: run the extra backtest first")
    res.to_csv(OUT / "combined_learned_forward.csv", index=False)
    mae = lambda col, g=res: float((g[col] - g["actual"]).abs().mean())
    names = {"statmodel": "model alone", "silicon": "simulated voters alone", "average": "50/50 average", "learned": "learned combination"}
    clean = res[res["group"] == "clean"]
    table = pd.DataFrame([{"forecast": label, "n": len(res), "mae": mae(col), "bias": float((res[col] - res["actual"]).mean()),
                           "mae_after_cutoff": mae(col, clean) if len(clean) else np.nan, "n_after_cutoff": len(clean),
                           "outcomes_right": int(((res[col] > 50) == (res["actual"] > 50)).sum())} for col, label in names.items()])
    table.to_csv(OUT / "combined_learned_summary.csv", index=False)
    print(table.round(2).to_string(index=False))
    gain = mae("average") - mae("learned")
    coef = fit(d)
    print(f"weights fitted on all {len(d)} votes: model {coef[0]:.2f}, simulated voters {coef[1]:.2f}, level {coef[2]:.2f}")
    print(f"learned combination against the 50/50 average: {gain:+.2f} points; "
          f"{'passes' if gain >= PASS_MARK else 'does not pass'} the mark of {PASS_MARK}")
    # what it would say for 29 November
    sil = pd.read_csv(OUT / "silicon_final_v4_sonnet.csv", dtype={"anr": str}).set_index("anr")["silicon"]
    mod = pd.read_csv(OUT / "statmodel_final.csv", dtype={"anr": str}).set_index("anr")["national"]
    now = pd.DataFrame({"statmodel": mod, "silicon": sil.reindex(mod.index)})
    now["average"] = (now["statmodel"] + now["silicon"]) / 2
    now["learned"] = apply(coef, now["statmodel"], now["silicon"])
    now.to_csv(OUT / "combined_learned_2026-11-29.csv")
    print(now.round(1).to_string())


if __name__ == "__main__":
    main()
