"""A model that sees the campaign: the official forecast plus the SRG polls (labelled extra, not official).

Run: uv run python -m src.poll_model

Reads data/benchmarks/srg_polls_history.csv (both SRG polls per vote, from gfs.bern, built by
src/polls.py) and outputs/statmodel_forward.csv (the official model's forward forecasts). Every
variant is scored forward in time: a vote date is forecast from earlier vote dates only. The rule
and the variants were fixed in docs/decisions.md before the first run.

The official statistical model has no poll feature and is not changed here. Persona prompts
never see a poll.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from src.statmodel import inv_logit, logit

POLLS = Path("data/benchmarks/srg_polls_history.csv")
FORWARD = Path("outputs/statmodel_forward.csv")
FINAL = Path("outputs/statmodel_final.csv")
OUT = Path("outputs/poll_model")
MIN_EARLIER = 20   # proposals needed before the first forecast


def frame() -> pd.DataFrame:
    """One row per polled vote: polls, official forward forecast, result (missing for 29 November)."""
    h = pd.read_csv(POLLS, dtype={"anr": str}, parse_dates=["vote_date"])
    f = pd.read_csv(FORWARD, dtype={"anr": str})
    f["anr"] = f["anr"].str.replace(r"\.0$", "", regex=True)
    v = pd.read_csv("data/processed/votes.csv", dtype={"anr": str})[["anr", "legal_form", "title_en"]]
    d = h.merge(f[["anr", "actual", "pred"]].rename(columns={"pred": "model"}), on="anr", how="left").merge(v, on="anr")
    final = pd.read_csv(FINAL, dtype={"anr": str}).set_index("anr")["national"]
    d["model"] = d["model"].fillna(d["anr"].map(final))      # the four proposals of 29 November
    d["ini"] = (d["legal_form"] == "popular_initiative").astype(float)
    d["l_w2"] = logit(d["w2_yes_share"])
    d["trend"] = d["l_w2"] - logit(d["w1_yes_share"])         # movement from the first to the second poll
    d["trend_x_ini"] = d["trend"] * d["ini"]
    d["l_model"] = logit(d["model"])
    return d.sort_values("vote_date").reset_index(drop=True)


VARIANTS = {
    "P2 poll recalibrated": ["l_w2", "ini"],
    "P3 poll and trend": ["l_w2", "ini", "trend", "trend_x_ini"],
    "P4 model with poll and trend": ["l_model", "l_w2", "ini", "trend", "trend_x_ini"],
}


def fit_predict(train: pd.DataFrame, test: pd.DataFrame, cols: list[str]) -> np.ndarray:
    x = np.column_stack([train[cols].to_numpy(), np.ones(len(train))])
    coef, *_ = np.linalg.lstsq(x, logit(train["actual"]), rcond=None)
    return inv_logit(np.column_stack([test[cols].to_numpy(), np.ones(len(test))]) @ coef)


def forward() -> pd.DataFrame:
    """Forward forecasts of every variant for each vote date that has enough earlier proposals."""
    d = frame()
    past = d[d["actual"].notna()]
    rows = []
    for day in sorted(past["vote_date"].unique()):
        train, test = past[past["vote_date"] < day], past[past["vote_date"] == day]
        if len(train) < MIN_EARLIER:
            continue
        out = test[["anr", "vote_date", "title_en", "legal_form", "actual"]].copy()
        out["official model"] = test["model"].to_numpy()
        out["P1 second poll"] = test["w2_yes_share"].to_numpy()
        out["P5 average of model and poll"] = (test["model"].to_numpy() + test["w2_yes_share"].to_numpy()) / 2
        for name, cols in VARIANTS.items():
            out[name] = fit_predict(train, test, cols)
        rows.append(out)
    return pd.concat(rows).reset_index(drop=True)


def gain_range(res: pd.DataFrame, name: str, n_boot: int = 4000, seed: int = 0) -> tuple[float, float, float]:
    """Error of the official model minus error of the variant (positive: variant better), with a
    90 percent range from resampling whole vote dates."""
    g = (res["official model"] - res["actual"]).abs() - (res[name] - res["actual"]).abs()
    by_date = [x.to_numpy() for _, x in g.groupby(res["vote_date"])]
    rng = np.random.default_rng(seed)
    draws = [np.concatenate([by_date[i] for i in rng.integers(0, len(by_date), len(by_date))]).mean() for _ in range(n_boot)]
    lo, hi = np.percentile(draws, [5, 95])
    return float(g.mean()), float(lo), float(hi)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    res = forward()
    res.to_csv(OUT / "forward.csv", index=False)
    names = ["official model", "P1 second poll", "P5 average of model and poll", *VARIANTS]
    rows = []
    for name in names:
        err = res[name] - res["actual"]
        gain, lo, hi = gain_range(res, name) if name != "official model" else (0.0, 0.0, 0.0)
        ini = res["legal_form"] == "popular_initiative"
        rows.append({"variant": name, "n": len(res), "mae": err.abs().mean(), "bias": err.mean(),
                     "mae_initiatives": err[ini].abs().mean(), "mae_other": err[~ini].abs().mean(),
                     "largest_miss": err.abs().max(), "outcomes_right": int(((res[name] > 50) == (res["actual"] > 50)).sum()),
                     "gain": gain, "gain_lo": lo, "gain_hi": hi})
    table = pd.DataFrame(rows)
    table.to_csv(OUT / "summary.csv", index=False)
    print(f"{len(res)} proposals on {res['vote_date'].nunique()} vote dates, {res['vote_date'].min():%Y-%m} to {res['vote_date'].max():%Y-%m}")
    print(table.round(2).to_string(index=False))

    # the main candidate fitted on every past vote: what it has learned, and what it says for 29 November
    d = frame()
    past, new = d[d["actual"].notna()], d[d["actual"].isna()]
    cols = VARIANTS["P4 model with poll and trend"]
    x = np.column_stack([past[cols].to_numpy(), np.ones(len(past))])
    coef, *_ = np.linalg.lstsq(x, logit(past["actual"]), rcond=None)
    weights = pd.Series(coef, index=[*cols, "level"])
    weights.round(3).to_csv(OUT / "p4_weights.csv", header=["weight"])
    print("P4 fitted on all", len(past), "past votes:", weights.round(2).to_dict())
    err = res["P4 model with poll and trend"] - res["actual"]
    half = float(np.percentile(err.abs(), 80))
    out = new[["anr", "title_en", "model", "w1_yes_share", "w2_yes_share"]].copy()
    for name, c in VARIANTS.items():
        out[name] = fit_predict(past, new, c)
    out["P4_lo80"], out["P4_hi80"] = out["P4 model with poll and trend"] - half, out["P4 model with poll and trend"] + half
    out.to_csv(OUT / "forecast_2026-11-29.csv", index=False)
    print(out.round(1).to_string(index=False))
    print(f"80 percent of P4's past forward errors are within {half:.1f} points. Not frozen, not official.")


if __name__ == "__main__":
    main()
