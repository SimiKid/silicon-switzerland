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
from sklearn.preprocessing import StandardScaler

from src.aggregate import canton_weights, national_from_cantons

P = Path("data/processed")
OUT = Path("outputs")
LEGAL = ["mandatory_referendum", "optional_referendum", "popular_initiative", "counter_proposal"]
CANTON_FEATS = ["lang_french", "lang_italian", "urb_urban", "urb_rural", "age_65plus"]
COALITION_FLAGS = ["gov_united", "svp_against", "sps_against", "fdp_svp_against"]


def logit(p: np.ndarray | pd.Series) -> np.ndarray:
    p = np.clip(np.asarray(p, dtype=float) / 100.0, 0.005, 0.995)
    return np.log(p / (1 - p))


def inv_logit(x: np.ndarray) -> np.ndarray:
    return 100.0 / (1.0 + np.exp(-np.asarray(x, dtype=float)))


def logit_interval(pred: float, q_lo: float, q_hi: float) -> tuple[float, float]:
    """Interval around a forecast in percent from error quantiles on the logit scale (route E).

    Errors are logit(actual) - logit(forecast). Adding their quantiles on the logit scale and
    transforming back keeps the interval inside 0 to 100 and makes it narrower near the edges.

    Args:
        pred: Forecast yes share in percent.
        q_lo: Lower quantile of past logit errors (for example the 2.5 percent quantile).
        q_hi: Upper quantile of past logit errors.

    Returns:
        Lower and upper bound in percent.
    """
    centre = logit(pred)
    return float(inv_logit(centre + q_lo)), float(inv_logit(centre + q_hi))


def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    votes = pd.read_csv(P / "votes.csv", dtype={"anr": str}, parse_dates=["date"])
    vc = pd.read_csv(P / "vote_canton.csv", dtype={"anr": str}, parse_dates=["date"])
    return votes, vc


def coalition_flags(v: pd.DataFrame) -> pd.DataFrame:
    """Which governing parties break with the Federal Council (route H).

    A party is "against" when it recommends yes or no and that differs from the Federal
    Council's position; a free vote or no recommendation is not "against". The centre party
    is the CVP until 2021 and Die Mitte after (never both in one vote).

    Args:
        v: One row per vote with fc_pos and rec_svp, rec_sps, rec_fdp, rec_mitte, rec_cvp.

    Returns:
        The columns of COALITION_FLAGS as 0/1 floats, aligned with `v.index`.
    """
    def against(rec: pd.Series) -> pd.Series:
        return (rec.isin(["yes", "no"]) & v["fc_pos"].isin(["yes", "no"]) & (rec != v["fc_pos"])).astype(float)
    svp, sps, fdp = against(v["rec_svp"]), against(v["rec_sps"]), against(v["rec_fdp"])
    centre = against(v["rec_mitte"].fillna(v["rec_cvp"]))
    return pd.DataFrame({
        "gov_united": ((svp + sps + fdp + centre) == 0).astype(float),
        "svp_against": svp,
        "sps_against": sps,
        "fdp_svp_against": fdp * svp,
    }, index=v.index)


def design(votes: pd.DataFrame, vc: pd.DataFrame) -> pd.DataFrame:
    """Feature table, one row per vote and canton. Tie-break questions are excluded."""
    feats = pd.read_csv(P / "canton_features.csv")
    v = votes[votes["legal_form"].isin(LEGAL) & votes["election_year"].notna()].copy()
    v["fc_yes"] = (v["fc_pos"] == "yes").astype(float)
    v["parl_yes"] = (v["parl_pos"] == "yes").astype(float)
    nr = v["nr_yes"] / (v["nr_yes"] + v["nr_no"])
    v["nr_missing"] = nr.isna().astype(float)
    v["nr_yes_share"] = nr.fillna(0.5)
    v = v.join(coalition_flags(v))
    keep = ["anr", "legal_form", "policy_area", "fc_yes", "parl_yes", "nr_yes_share", "nr_missing",
            "yes_camp_national", "no_camp_national", "yes_national",
            "gov_united", "svp_against", "sps_against", "fdp_svp_against"]
    d = vc.merge(v[keep], on="anr").merge(feats, on="canton")
    for lf in LEGAL:
        d[f"lf_{lf}"] = (d["legal_form"] == lf).astype(float)
    for a in range(1, 13):
        d[f"pa_{a}"] = (d["policy_area"] == a).astype(float)
        d[f"pa_{a}_x_french"] = d[f"pa_{a}"] * d["lang_french"]
        d[f"pa_{a}_x_urban"] = d[f"pa_{a}"] * d["urb_urban"]
    d["camp_diff_canton"] = d["yes_camp_canton"] - d["no_camp_canton"]
    d["camp_diff_x_initiative"] = d["camp_diff_canton"] * d["lf_popular_initiative"]
    return d


def feature_columns(d: pd.DataFrame, feature_set: str = "full") -> list[str]:
    if feature_set == "camp_only":
        return ["yes_camp_canton"]
    cols = [c for c in d.columns if c.startswith(("lf_", "pa_"))]
    cols += ["fc_yes", "parl_yes", "nr_yes_share", "nr_missing", "yes_camp_canton", "no_camp_canton",
             "camp_diff_canton", "camp_diff_x_initiative", "yes_camp_national"] + CANTON_FEATS
    if feature_set == "full_flags":
        cols += COALITION_FLAGS
    return cols


def fit(train: pd.DataFrame, cols: list[str], alpha: float):
    model = make_pipeline(StandardScaler(), Ridge(alpha=alpha))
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


def past_bias_shift(res: pd.DataFrame, min_past: int = 20) -> pd.Series:
    """Mean forward error of all votes before each vote's date (route B).

    Only votes on earlier dates count, so the shift for a vote never uses its own result
    or a later one. The shifted prediction is `pred - shift`.

    Args:
        res: Forward-validation results with columns date, pred and actual.
        min_past: Fewer earlier votes than this give no shift (0), because the mean is too noisy.

    Returns:
        Shift in percentage points, aligned with `res.index`.
    """
    err = (res["pred"] - res["actual"]).to_numpy()
    dates = res["date"].to_numpy()
    shift = np.zeros(len(res))
    for i, day in enumerate(dates):
        past = dates < day
        if past.sum() >= min_past:
            shift[i] = err[past].mean()
    return pd.Series(shift, index=res.index)


# official: the simple model. flags_shift: sensitivity variant with the coalition flags (route H)
# and the past-error shift (route B); both were tried on 23 November 2026 and gave no
# measurable gain (docs/decisions.md, docs/model_handover.md).
VARIANTS = {
    "official": {"feature_set": "full", "shift": False, "prefix": "statmodel"},
    "flags_shift": {"feature_set": "full_flags", "shift": True, "prefix": "statmodel_variant_flags_shift"},
}


def variant_forward(d: pd.DataFrame, vc: pd.DataFrame, start: int, alpha: float, variant: str) -> pd.DataFrame:
    """Forward forecasts from 1995 for one variant, with columns pred_raw, shift and pred.

    Forecasts start in 1995 so that the shift has earlier errors to learn from. For the
    official variant the shift is 0 and pred equals pred_raw.
    """
    cfg = VARIANTS[variant]
    r = forward_validation(d, vc, start, alpha, "1995-01-01", feature_set=cfg["feature_set"])
    r["pred_raw"] = r["pred"]
    r["shift"] = past_bias_shift(r) if cfg["shift"] else 0.0
    r["pred"] = (r["pred_raw"] - r["shift"]).clip(0, 100)
    return r


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--predict", action="store_true")
    ap.add_argument("--variant", choices=list(VARIANTS), default="official")
    a = ap.parse_args()
    cfg = VARIANTS[a.variant]
    votes, vc = load()
    d = design(votes, vc)
    cfg_path = OUT / f"{cfg['prefix']}_selection.json"

    if not a.predict:
        # Selection period 2005-2017 chooses window and penalty. Test period 2018-2026 is
        # reported once with the chosen setting.
        # The grid judges the forecast we report (for flags_shift: after the shift).
        grid = []
        for start in (1971, 1981, 1990, 2000):
            for alpha in (10.0, 100.0, 1000.0, 2000.0, 3000.0, 5000.0, 10000.0, 20000.0):
                r = variant_forward(d, vc, start, alpha, a.variant)
                sel = r[(r["date"] >= "2005-01-01") & (r["date"] < "2018-01-01")]
                grid.append({"start": start, "alpha": alpha, **{f"sel_{k}": v for k, v in summarise(sel).items()}})
        g = pd.DataFrame(grid).sort_values("sel_mae")
        g.to_csv(OUT / f"{cfg['prefix']}_grid.csv", index=False)
        best = g.iloc[0]
        start, alpha = int(best["start"]), float(best["alpha"])
        # Every reported number below covers 2005 to 2026 only.
        r = variant_forward(d, vc, start, alpha, a.variant)
        # shift for the next vote date: mean error of all earlier forward forecasts (0 if unused)
        bias_shift_now = float((r["pred_raw"] - r["actual"]).mean()) if cfg["shift"] else 0.0
        r = r[r["date"] >= "2005-01-01"]
        camp = forward_validation(d, vc, start, 1.0, "2005-01-01", feature_set="camp_only")
        r = r.merge(camp[["anr", "pred"]].rename(columns={"pred": "baseline_camp"}), on="anr")
        r.to_csv(OUT / f"{cfg['prefix']}_forward.csv", index=False)
        test = r[r["date"] >= "2018-01-01"]
        resid = (r["pred"] - r["actual"])
        resid_logit = pd.Series(logit(r["actual"]) - logit(r["pred"]))  # actual minus forecast
        out = {
            "variant": a.variant, "window_start": start, "alpha": alpha,
            "bias_shift_pp": bias_shift_now,
            "selection_2005_2017_without_shift": summarise(r[r["date"] < "2018-01-01"], "pred_raw"),
            "selection_2005_2017": summarise(r[r["date"] < "2018-01-01"]),
            "test_2018_2026": {"model": summarise(test),
                               "model_without_shift": summarise(test, "pred_raw"),
                               "baseline_legal_form": summarise(test, "baseline_legal_form"),
                               "baseline_camp": summarise(test, "baseline_camp"),
                               "canton_mae": float(test["canton_mae"].mean())},
            "residual_quantiles_pp_2005_2026": {"q025": float(resid.quantile(0.025)), "q975": float(resid.quantile(0.975)),
                                                "q10": float(resid.quantile(0.10)), "q90": float(resid.quantile(0.90))},
            # route E: the interval used by --predict, actual minus forecast on the logit scale
            "logit_error_quantiles_2005_2026": {f"q{k}": float(resid_logit.quantile(v)) for k, v in
                                                (("025", 0.025), ("10", 0.10), ("90", 0.90), ("975", 0.975))},
        }
        cfg_path.write_text(json.dumps(out, indent=2))
        print(json.dumps(out, indent=2))
        print(g.head(6).round(2).to_string(index=False))
        return

    sel = json.loads(cfg_path.read_text())
    cols = feature_columns(d, cfg["feature_set"])
    train = d.dropna(subset=["yes_share"] + cols)
    train = train[train["date"] >= f"{sel['window_start']}-01-01"]
    model = fit(train, cols, sel["alpha"])
    new = d[(d["date"] == "2026-11-29")]
    w = canton_weights(vc, before="2026-11-29")
    q = sel["logit_error_quantiles_2005_2026"]
    rows = []
    for anr, g in new.groupby("anr"):
        # route B: subtract the mean error of all earlier forward forecasts, in every canton
        pred = pd.Series(inv_logit(model.predict(g[cols].to_numpy())) - sel["bias_shift_pp"], index=g["canton"]).clip(0, 100)
        nat = national_from_cantons(pred, w)
        lo80, hi80 = logit_interval(nat, q["q10"], q["q90"])
        lo95, hi95 = logit_interval(nat, q["q025"], q["q975"])
        rows.append({"anr": anr, "national": nat, "lo80": lo80, "hi80": hi80, "lo95": lo95, "hi95": hi95,
                     **{f"kt_{k}": v for k, v in pred.items()}})
    final = pd.DataFrame(rows)
    final.to_csv(OUT / f"{cfg['prefix']}_final.csv", index=False)  # read by src.combined
    print(final[["anr", "national", "lo80", "hi80", "lo95", "hi95"]].round(1).to_string(index=False))
    print(f"Variant {a.variant}. NOT a frozen prediction. Model trained on", train["anr"].nunique(), "votes.")


if __name__ == "__main__":
    main()
