"""Approach B: regularised linear model on past federal votes.

Run: uv run python -m src.statmodel            forward validation and backtest report inputs
     uv run python -m src.statmodel --predict  predictions for the four proposals

Unit: vote x canton. Target: logit of the canton yes share.
Validation: forward in time, grouped by vote date. A vote date is predicted by a model
trained only on vote dates before it.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

from src.aggregate import canton_weights, national_from_cantons

P = Path("data/processed")
OUT = Path("outputs")
LEGAL = ["mandatory_referendum", "optional_referendum", "popular_initiative", "counter_proposal"]
CANTON_FEATS = ["lang_french", "lang_italian", "urb_urban", "urb_rural", "age_65plus"]
# Legal-form dummies are multiplied by this after standardising. Ridge then penalises them
# LF_SCALE**2 = 100 times less, so the model can keep the large level differences between
# legal forms instead of pulling every vote toward the overall mean (route G, docs/decisions.md).
LF_SCALE = 10.0


def logit(p: np.ndarray | pd.Series) -> np.ndarray:
    p = np.clip(np.asarray(p, dtype=float) / 100.0, 0.005, 0.995)
    return np.log(p / (1 - p))


def inv_logit(x: np.ndarray) -> np.ndarray:
    return 100.0 / (1.0 + np.exp(-np.asarray(x, dtype=float)))


def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    votes = pd.read_csv(P / "votes.csv", dtype={"anr": str}, parse_dates=["date"])
    vc = pd.read_csv(P / "vote_canton.csv", dtype={"anr": str}, parse_dates=["date"])
    return votes, vc


def design(votes: pd.DataFrame, vc: pd.DataFrame) -> pd.DataFrame:
    """Feature table, one row per vote and canton. Tie-break questions are excluded."""
    feats = pd.read_csv(P / "canton_features.csv")
    v = votes[votes["legal_form"].isin(LEGAL) & votes["election_year"].notna()].copy()
    v["fc_yes"] = (v["fc_pos"] == "yes").astype(float)
    v["parl_yes"] = (v["parl_pos"] == "yes").astype(float)
    nr = v["nr_yes"] / (v["nr_yes"] + v["nr_no"])
    v["nr_missing"] = nr.isna().astype(float)
    v["nr_yes_share"] = nr.fillna(0.5)
    keep = ["anr", "legal_form", "policy_area", "fc_yes", "parl_yes", "nr_yes_share", "nr_missing",
            "yes_camp_national", "no_camp_national", "yes_national"]
    d = vc.merge(v[keep], on="anr").merge(feats, on="canton")
    for lf in LEGAL:
        d[f"lf_{lf}"] = (d["legal_form"] == lf).astype(float)
    for a in range(1, 13):
        d[f"pa_{a}"] = (d["policy_area"] == a).astype(float)
        d[f"pa_{a}_x_french"] = d[f"pa_{a}"] * d["lang_french"]
        d[f"pa_{a}_x_urban"] = d[f"pa_{a}"] * d["urb_urban"]
    d["camp_diff_canton"] = d["yes_camp_canton"] - d["no_camp_canton"]
    # Each legal form gets its own slope on the two main elite signals: voters follow the
    # National Council and the party camps very differently for initiatives and referendums.
    for lf in LEGAL:
        d[f"camp_diff_x_{lf}"] = d["camp_diff_canton"] * d[f"lf_{lf}"]
        d[f"nr_x_{lf}"] = d["nr_yes_share"] * d[f"lf_{lf}"]
    return d


def feature_columns(d: pd.DataFrame, feature_set: str = "full") -> list[str]:
    if feature_set == "camp_only":
        return ["yes_camp_canton"]
    cols = [c for c in d.columns if c.startswith(("lf_", "pa_"))]
    cols += ["fc_yes", "parl_yes", "nr_yes_share", "nr_missing", "yes_camp_canton", "no_camp_canton",
             "camp_diff_canton", "yes_camp_national"] + CANTON_FEATS
    cols += [f"camp_diff_x_{lf}" for lf in LEGAL] + [f"nr_x_{lf}" for lf in LEGAL]
    return cols


def penalty_weights(cols: list[str]) -> np.ndarray:
    """Column multipliers applied after standardising: LF_SCALE for legal-form dummies, else 1."""
    return np.array([LF_SCALE if c.startswith("lf_") else 1.0 for c in cols])


def fit(train: pd.DataFrame, cols: list[str], alpha: float):
    weights = penalty_weights(cols)
    model = make_pipeline(StandardScaler(), FunctionTransformer(lambda x: x * weights), Ridge(alpha=alpha))
    model.fit(train[cols].to_numpy(), logit(train["yes_share"]))
    return model


def actual_national(vc: pd.DataFrame) -> pd.Series:
    """National yes share per vote as the valid-vote weighted mean of canton yes shares."""
    g = vc.dropna(subset=["yes_share", "valid_votes"])
    return g.groupby("anr").apply(lambda x: (x.yes_share * x.valid_votes).sum() / x.valid_votes.sum(),
                                  include_groups=False)


def forward_validation(d: pd.DataFrame, vc: pd.DataFrame, start: int, alpha: float, first_test: str,
                       feature_set: str = "full") -> pd.DataFrame:
    """Predict every vote date from `first_test` on with a model trained on earlier dates only."""
    cols = feature_columns(d, feature_set)
    known = d.dropna(subset=["yes_share"] + cols)
    known = known[known["date"] >= f"{start}-01-01"]
    truth = actual_national(vc)
    rows = []
    for day in sorted(known.loc[known["date"] >= first_test, "date"].unique()):
        train = known[known["date"] < day]
        test = known[known["date"] == day]
        if train["anr"].nunique() < 30:
            continue
        model = fit(train, cols, alpha)
        w = canton_weights(vc, before=day)
        pred = pd.Series(inv_logit(model.predict(test[cols].to_numpy())), index=test.index)
        lf_mean = train.drop_duplicates("anr").groupby("legal_form")["yes_national"].mean()
        for anr, g in test.groupby("anr"):
            if g["canton"].nunique() != 26:
                continue
            rows.append({
                "anr": anr, "date": day, "legal_form": g["legal_form"].iloc[0],
                "actual": truth[anr],
                "pred": national_from_cantons(pred[g.index].set_axis(g["canton"]), w),
                "baseline_legal_form": lf_mean.get(g["legal_form"].iloc[0], np.nan),
                "canton_mae": float((pred[g.index] - g["yes_share"]).abs().mean()),
            })
    return pd.DataFrame(rows)


def summarise(res: pd.DataFrame, col: str = "pred") -> dict:
    err = res[col] - res["actual"]
    # slope of actual on predicted: 1 is ideal, above 1 means the predictions are too flat
    slope = float(np.polyfit(res[col], res["actual"], 1)[0]) if len(res) > 1 else float("nan")
    return {"n": int(len(res)), "mae": float(err.abs().mean()), "rmse": float(np.sqrt((err ** 2).mean())),
            "bias": float(err.mean()), "slope": slope,
            "outcome_hit": float(((res[col] > 50) == (res["actual"] > 50)).mean())}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--predict", action="store_true")
    a = ap.parse_args()
    votes, vc = load()
    d = design(votes, vc)
    cfg_path = OUT / "statmodel_selection.json"

    if not a.predict:
        # Selection period 2005-2017 chooses window and penalty. Test period 2018-2026 is
        # reported once with the chosen setting.
        grid = []
        for start in (1971, 1981, 1990, 2000):
            for alpha in (10.0, 100.0, 1000.0, 3000.0, 10000.0):
                r = forward_validation(d, vc, start, alpha, "2005-01-01")
                sel = r[r["date"] < "2018-01-01"]
                grid.append({"start": start, "alpha": alpha, **{f"sel_{k}": v for k, v in summarise(sel).items()}})
        g = pd.DataFrame(grid).sort_values("sel_mae")
        g.to_csv(OUT / "statmodel_grid.csv", index=False)
        best = g.iloc[0]
        start, alpha = int(best["start"]), float(best["alpha"])
        r = forward_validation(d, vc, start, alpha, "2005-01-01")
        camp = forward_validation(d, vc, start, 1.0, "2005-01-01", feature_set="camp_only")
        r = r.merge(camp[["anr", "pred"]].rename(columns={"pred": "baseline_camp"}), on="anr")
        r.to_csv(OUT / "statmodel_forward.csv", index=False)
        test = r[r["date"] >= "2018-01-01"]
        resid = (r["pred"] - r["actual"])
        out = {
            "window_start": start, "alpha": alpha,
            "selection_2005_2017": summarise(r[r["date"] < "2018-01-01"]),
            "test_2018_2026": {"model": summarise(test),
                               "baseline_legal_form": summarise(test, "baseline_legal_form"),
                               "baseline_camp": summarise(test, "baseline_camp"),
                               "canton_mae": float(test["canton_mae"].mean())},
            "residual_quantiles_pp_2005_2026": {"q025": float(resid.quantile(0.025)), "q975": float(resid.quantile(0.975)),
                                                "q10": float(resid.quantile(0.10)), "q90": float(resid.quantile(0.90))},
        }
        cfg_path.write_text(json.dumps(out, indent=2))
        print(json.dumps(out, indent=2))
        print(g.head(6).round(2).to_string(index=False))
        return

    sel = json.loads(cfg_path.read_text())
    cols = feature_columns(d)
    train = d.dropna(subset=["yes_share"] + cols)
    train = train[train["date"] >= f"{sel['window_start']}-01-01"]
    model = fit(train, cols, sel["alpha"])
    new = d[(d["date"] == "2026-11-29")]
    w = canton_weights(vc, before="2026-11-29")
    q = sel["residual_quantiles_pp_2005_2026"]
    rows = []
    for anr, g in new.groupby("anr"):
        pred = pd.Series(inv_logit(model.predict(g[cols].to_numpy())), index=g["canton"])
        nat = national_from_cantons(pred, w)
        rows.append({"anr": anr, "national": nat, "lo": nat - q["q975"], "hi": nat - q["q025"],
                     **{f"kt_{k}": v for k, v in pred.items()}})
    print(pd.DataFrame(rows)[["anr", "national", "lo", "hi"]].round(1).to_string(index=False))
    print("NOT a frozen prediction. Model trained on", train["anr"].nunique(), "votes.")


if __name__ == "__main__":
    main()
