"""Research round of 24 November 2026: does more data improve the statistical model?

Run: uv run python -m src.research yes        candidates for the yes-share model (data back to 1990)
     uv run python -m src.research media      media coverage and tone as a correction (from 2013)
     uv run python -m src.research turnout    turnout model per vote date
     uv run python -m src.research all

Nothing here changes the official model (src/statmodel.py). The rules of every test were written
into docs/decisions.md before the first run. Results go to outputs/research/, the write-up to
docs/model_research.md.

Every feature is known before the vote it is used for, except the two marked "upper bound"
(real turnout of the vote date), which only show how much a perfect turnout forecast could help.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

from src.aggregate import canton_weights, national_from_cantons
from src.statmodel import actual_national, design, feature_columns, fit, inv_logit, load, logit, summarise

RAW = Path("data/raw")
OUT = Path("outputs/research")
WINDOW, ALPHA = 1990, 3000.0          # the official setting, not tuned again (docs/decisions.md)
SEL = ("2005-01-01", "2018-01-01")    # selection period
TEST = ("2018-01-01", "2027-01-01")   # test period
# Media sample periods of the fög series (Swissvotes codebook, mediares-tot): article counts are
# comparable only within a period.
MEDIA_ERAS = ["2014-09-01", "2018-01-01", "2018-09-01"]


# ---------------------------------------------------------------- data

def snb_series(cube: str, series: str) -> pd.Series:
    """One series of an SNB cube, indexed by its date string, missing values dropped."""
    d = pd.read_csv(RAW / "snb" / f"{cube}.csv", sep=";", skiprows=3, dtype=str)
    s = d.loc[d["D0"] == series].set_index("Date")["Value"]
    return pd.to_numeric(s, errors="coerce").dropna()


def smi_month_end() -> pd.Series:
    """SMI (without dividends) on the last trading day of each month, indexed by month period."""
    s = snb_series("capchstocki", "SMISMIDR")
    s.index = pd.to_datetime(s.index)
    return s.groupby(s.index.to_period("M")).last()


def jobless_rate() -> pd.Series:
    """Jobless rate in percent (not seasonally adjusted), indexed by month period."""
    s = snb_series("amarbma", "T1")
    s.index = pd.PeriodIndex(s.index, freq="M")
    return s


def consumer_sentiment() -> pd.Series:
    """SECO consumer sentiment index, quarterly, not seasonally adjusted (the adjusted series is
    revised with later data), indexed by the survey month (January, April, July, October)."""
    d = pd.read_csv(RAW / "seco" / "ks-seco.csv")
    q = d[(d["structure"] == "ks_i63_index_q") & (d["type"] == "index") & (d["seas_adj"] == "na")]
    return pd.Series(q["value"].to_numpy(), index=pd.PeriodIndex(q["date"], freq="M")).sort_index()


def date_features(dates: pd.Series) -> pd.DataFrame:
    """Economic features per vote date, from data published before the vote.

    SMI: level at the end of the last full month before the vote month; return over 12 and over 3
    months in percent. Jobless rate: value two months before the vote month (the rate of a month
    is published early in the next month, so two months back is always public), and its change
    over 12 months in percentage points.
    """
    smi, job, cs = smi_month_end(), jobless_rate(), consumer_sentiment()
    rows = []
    for day in sorted(pd.to_datetime(dates.unique())):
        m = pd.Period(day, freq="M")
        def ret(k: int) -> float:
            a, b = smi.get(m - 1), smi.get(m - 1 - k)
            return float(100.0 * (a / b - 1.0)) if a is not None and b is not None else np.nan
        j, j12 = job.get(m - 2), job.get(m - 14)
        # consumer sentiment: last survey month at least one month before the vote month (the
        # survey of a month is published early in the next month), and the survey a year earlier
        past = cs[cs.index <= m - 1]
        c0 = float(past.iloc[-1]) if len(past) else np.nan
        c4 = cs.get(past.index[-1] - 12) if len(past) else None
        rows.append({"date": day, "smi_r12": ret(12), "smi_r3": ret(3),
                     "sentiment": c0, "sentiment_d4": c0 - float(c4) if c4 is not None else np.nan,
                     "jobless": float(j) if j is not None else np.nan,
                     "jobless_d12": float(j - j12) if j is not None and j12 is not None else np.nan})
    return pd.DataFrame(rows)


def _num(s: pd.Series) -> pd.Series:
    """Swissvotes number as float: "." and empty are missing, the apostrophe is a thousands mark."""
    return pd.to_numeric(s.astype(str).str.replace("’", "").str.replace("'", ""), errors="coerce")


def vote_features() -> pd.DataFrame:
    """Extra columns per vote from the raw Swissvotes file (codebook read on 24 November 2026).

    anzahl: federal proposals on the same date. sammeltempo: valid signatures per collection day,
    0 for mandatory referendums. bet: national turnout in percent. mediares-tot: number of media
    items in the 12 weeks before the vote without the last week (fög). mediaton-tot: tone of the
    coverage from -100 (all against) to +100 (all in favour).
    """
    r = pd.read_csv(RAW / "swissvotes" / "swissvotes_dataset.csv", sep=";", encoding="utf-8-sig", dtype=str)
    out = pd.DataFrame({
        "anr": r["anr"],
        "date": pd.to_datetime(r["datum"], dayfirst=True),
        "n_proposals": _num(r["anzahl"]),
        "sig_speed": _num(r["sammeltempo"]),
        "turnout": _num(r["bet"]),
        "media_n": _num(r["mediares-tot"]),
        "media_tone": _num(r["mediaton-tot"]),
    })
    return out


def media_relative(v: pd.DataFrame) -> pd.Series:
    """Media items of a vote divided by the median of EARLIER votes in the same sample period.

    The fög media sample changed three times, so counts compare only within a period. Using only
    earlier votes keeps the feature free of later information. Fewer than four earlier votes in
    the period give a missing value.
    """
    era = np.searchsorted(pd.to_datetime(MEDIA_ERAS).values, v["date"].values, side="right")
    rel = pd.Series(np.nan, index=v.index)
    for i in v.index[v["media_n"].notna()]:
        earlier = v[(era == era[v.index.get_loc(i)]) & (v["date"] < v.at[i, "date"]) & v["media_n"].notna()]
        if len(earlier) >= 4:
            rel[i] = v.at[i, "media_n"] / earlier["media_n"].median()
    return rel


def extended_design() -> tuple[pd.DataFrame, pd.DataFrame]:
    """The official design (vote x canton) with the extra vote and date features joined."""
    votes, vc = load()
    d = design(votes, vc)
    vf = vote_features()
    vf["sig_missing"] = vf["sig_speed"].isna().astype(float)
    vf["sig_log"] = np.log1p(vf["sig_speed"])
    per_date = vf.groupby("date")["turnout"].mean().rename("turnout_date")
    vf = vf.merge(per_date, on="date")
    sr = votes.set_index("anr")
    sr_share = (sr["sr_yes"] / (sr["sr_yes"] + sr["sr_no"])).rename("sr_yes_share")
    d = d.merge(vf.drop(columns=["date", "turnout"]), on="anr", how="left")
    d = d.merge(sr_share, on="anr", how="left")
    d["sr_missing"] = d["sr_yes_share"].isna().astype(float)
    d = d.merge(date_features(d["date"]), on="date", how="left")
    d["year"] = d["date"].dt.year + d["date"].dt.day_of_year / 365.0
    ini = d["lf_popular_initiative"]
    d["nprop_x_nr"] = d["n_proposals"] * (d["nr_yes_share"] - 0.5)
    fc = d["fc_yes"]
    d["gov_camp_national"] = np.where(fc == 1, d["yes_camp_national"], d["no_camp_national"])
    d["gov_camp_canton"] = np.where(fc == 1, d["yes_camp_canton"], d["no_camp_canton"])
    d["gov_camp_signed"] = d["gov_camp_canton"] * (2 * fc - 1)      # pushes towards yes if the council says yes
    for c in ("smi_r12", "smi_r3", "jobless", "jobless_d12", "sentiment", "sentiment_d4", "turnout_date"):
        d[f"{c}_x_fc"] = d[c] * d["fc_yes"]
        d[f"{c}_x_ini"] = d[c] * ini
    return d, vc


# ---------------------------------------------------------------- forward validation

def forward(d: pd.DataFrame, vc: pd.DataFrame, cols: list[str], extra: list[str], first_test: str = SEL[0],
            make_model=None, half_life_years: float | None = None) -> pd.DataFrame:
    """Forward validation as in src.statmodel, for the official columns plus `extra`.

    A missing extra feature is replaced by its mean in the training votes of that step, so the
    row neither helps nor hurts through that feature.
    """
    known = d.dropna(subset=["yes_share"] + cols)
    known = known[known["date"] >= f"{WINDOW}-01-01"]
    truth = actual_national(vc)
    allc = cols + extra
    rows = []
    for day in sorted(known.loc[known["date"] >= first_test, "date"].unique()):
        train, test = known[known["date"] < day].copy(), known[known["date"] == day].copy()
        if extra:
            means = train[extra].mean()
            train[extra], test[extra] = train[extra].fillna(means), test[extra].fillna(means)
            if test[extra].isna().any().any():   # feature has no value at all before this date
                train[extra], test[extra] = train[extra].fillna(0.0), test[extra].fillna(0.0)
        if half_life_years is not None:   # earlier votes count less: weight halves every half_life_years
            from sklearn.pipeline import make_pipeline
            from sklearn.preprocessing import StandardScaler

            age = (pd.Timestamp(day) - train["date"]).dt.days / 365.25
            model = make_pipeline(StandardScaler(), Ridge(alpha=ALPHA)).fit(
                train[allc].to_numpy(), logit(train["yes_share"]), ridge__sample_weight=0.5 ** (age / half_life_years))
        elif make_model is None:
            model = fit(train, allc, ALPHA)
        else:
            model = make_model().fit(train[allc].to_numpy(), logit(train["yes_share"]))
        w = canton_weights(vc, before=day)
        pred = pd.Series(inv_logit(model.predict(test[allc].to_numpy())), index=test.index)
        for anr, g in test.groupby("anr"):
            if g["canton"].nunique() != 26:
                continue
            rows.append({"anr": anr, "date": day, "legal_form": g["legal_form"].iloc[0], "actual": truth[anr],
                         "pred": national_from_cantons(pred[g.index].set_axis(g["canton"]), w),
                         "canton_mae": float((pred[g.index] - g["yes_share"]).abs().mean())})
    return pd.DataFrame(rows)


def check_official(base: pd.DataFrame) -> None:
    """Stop unless `base` equals the official forward forecasts (outputs/statmodel_forward.csv)."""
    official = pd.read_csv("outputs/statmodel_forward.csv", dtype={"anr": str})
    check = base.merge(official[["anr", "pred"]].assign(anr=lambda x: x["anr"].str.replace(r"\.0$", "", regex=True)),
                       on="anr", suffixes=("", "_official"))
    worst = float((check["pred"] - check["pred_official"]).abs().max())
    print(f"check: research loop against the official forward file on {len(check)} votes, largest difference {worst:.6f}")
    if len(check) != len(base) or worst > 1e-6:
        raise SystemExit("the research loop does not reproduce the official model; stop")


def period(res: pd.DataFrame, span: tuple[str, str]) -> pd.DataFrame:
    return res[(res["date"] >= span[0]) & (res["date"] < span[1])]


def paired_gain(base: pd.DataFrame, cand: pd.DataFrame, n_boot: int = 4000, seed: int = 0) -> tuple[float, float, float]:
    """MAE of the base minus MAE of the candidate on the same votes (positive: candidate better),
    with a 90 percent interval from resampling whole vote dates."""
    m = base.merge(cand, on=["anr", "date"], suffixes=("_b", "_c"))
    m["gain"] = (m["pred_b"] - m["actual_b"]).abs() - (m["pred_c"] - m["actual_c"]).abs()
    by_date = [g["gain"].to_numpy() for _, g in m.groupby("date")]
    rng = np.random.default_rng(seed)
    draws = [np.concatenate([by_date[i] for i in rng.integers(0, len(by_date), len(by_date))]).mean()
             for _ in range(n_boot)]
    lo, hi = np.percentile(draws, [5, 95])
    return float(m["gain"].mean()), float(lo), float(hi)


def score(name: str, what: str, base: pd.DataFrame, cand: pd.DataFrame) -> dict:
    row = {"candidate": name, "what": what}
    for label, span in (("sel", SEL), ("test", TEST)):
        b, c = period(base, span), period(cand, span)
        s = summarise(c)
        gain, lo, hi = paired_gain(b, c)
        row |= {f"{label}_n": s["n"], f"{label}_mae": s["mae"], f"{label}_bias": s["bias"],
                f"{label}_hit": s["outcome_hit"], f"{label}_canton_mae": float(c["canton_mae"].mean()),
                f"{label}_gain": gain, f"{label}_gain_lo": lo, f"{label}_gain_hi": hi}
    row["verdict"] = ("recommended" if row["sel_gain"] >= 0.5 and row["test_gain"] >= 0 else "no gain")
    return row


YES_CANDIDATES = {
    "smi_r12": ("SMI return over 12 months, alone, x Federal Council yes, x initiative",
                ["smi_r12", "smi_r12_x_fc", "smi_r12_x_ini"]),
    "smi_r3": ("SMI return over 3 months, alone, x Federal Council yes, x initiative",
               ["smi_r3", "smi_r3_x_fc", "smi_r3_x_ini"]),
    "smi_all": ("both SMI returns with their interactions",
                ["smi_r12", "smi_r12_x_fc", "smi_r12_x_ini", "smi_r3", "smi_r3_x_fc", "smi_r3_x_ini"]),
    "jobless": ("jobless rate and its 12-month change, alone, x Federal Council yes, x initiative",
                ["jobless", "jobless_x_fc", "jobless_x_ini", "jobless_d12", "jobless_d12_x_fc", "jobless_d12_x_ini"]),
    "consumer_sentiment": ("SECO consumer sentiment and its change over a year, alone, x Federal Council yes, x initiative",
                           ["sentiment", "sentiment_x_fc", "sentiment_x_ini", "sentiment_d4", "sentiment_d4_x_fc", "sentiment_d4_x_ini"]),
    "proposals_x_parliament": ("number of proposals on the date, alone and x National Council yes share",
                               ["n_proposals", "nprop_x_nr"]),
    "government_camp": ("voter share of the parties on the Federal Council's side, national and canton, signed by its position",
                        ["gov_camp_national", "gov_camp_canton", "gov_camp_signed"]),
    "council_of_states": ("yes share in the final vote of the Council of States", ["sr_yes_share", "sr_missing"]),
    "signature_speed": ("log of valid signatures per collection day", ["sig_log", "sig_missing"]),
    "n_proposals": ("number of federal proposals on the same date", ["n_proposals"]),
    "time_trend": ("calendar year as a linear trend", ["year"]),
    "turnout_upper_bound": ("REAL turnout of the date (upper bound, not usable), alone, x Federal Council yes, x initiative",
                            ["turnout_date", "turnout_date_x_fc", "turnout_date_x_ini"]),
}


def run_yes() -> pd.DataFrame:
    d, vc = extended_design()
    cols = feature_columns(d, "full")
    base = forward(d, vc, cols, [])
    check_official(base)
    rows = [score("official", "the official model", base, base)]
    preds = base[["anr", "date", "legal_form", "actual", "pred"]].rename(columns={"pred": "official"})
    extras_all: list[str] = []
    for name, (what, extra) in YES_CANDIDATES.items():
        cand = forward(d, vc, cols, extra)
        rows.append(score(name, what, base, cand))
        preds = preds.merge(cand[["anr", "pred"]].rename(columns={"pred": name}), on="anr")
        if "upper_bound" not in name and name not in ("smi_all", "proposals_x_parliament"):
            extras_all += extra
    cand = forward(d, vc, cols, extras_all)
    rows.append(score("all_together", "all candidates above at once (without the upper bound)", base, cand))
    preds = preds.merge(cand[["anr", "pred"]].rename(columns={"pred": "all_together"}), on="anr")
    table = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUT / "yes_candidates.csv", index=False)
    preds.to_csv(OUT / "yes_candidates_forward.csv", index=False)
    show = ["candidate", "sel_mae", "sel_gain", "sel_gain_lo", "sel_gain_hi", "test_mae", "test_gain", "test_hit", "verdict"]
    print(table[show].round(2).to_string(index=False))
    return table


# ---------------------------------------------------------------- media coverage and tone (from 2013)

def media_frame() -> pd.DataFrame:
    """Votes with an official forward forecast and fög media data: forecast error on the logit
    scale and the media features."""
    f = pd.read_csv("outputs/statmodel_forward.csv", dtype={"anr": str}, parse_dates=["date"])
    f["anr"] = f["anr"].str.replace(r"\.0$", "", regex=True)
    v = vote_features().sort_values("date").reset_index(drop=True)
    v["media_rel"] = media_relative(v)
    m = f.merge(v[["anr", "media_n", "media_tone", "media_rel"]], on="anr", how="left")
    m["resid"] = logit(m["actual"]) - logit(m["pred"])
    m["tone"] = m["media_tone"] / 100.0
    m["tone_x_ini"] = m["tone"] * (m["legal_form"] == "popular_initiative")
    m["log_rel"] = np.log(m["media_rel"])
    return m


MEDIA_CANDIDATES = {
    "shift_only": ("mean past error only, no media (to separate the media effect from a plain shift)", []),
    "tone": ("tone of the coverage", ["tone"]),
    "tone_by_type": ("tone, with its own slope for initiatives", ["tone", "tone_x_ini"]),
    "coverage": ("amount of coverage relative to earlier votes of the same media sample", ["log_rel"]),
    "tone_and_coverage": ("tone and amount", ["tone", "log_rel"]),
}


def run_media(min_train: int = 25, penalty: float = 1.0) -> pd.DataFrame:
    """Correct the official forward forecast with media features, forward in time, 2018 to 2026.

    For every vote date from 2018 on, a small linear model of the logit error is fitted on the
    earlier votes that have media data (first one in 2013) and applied to the votes of that date.
    """
    m = media_frame()
    have = m[m["media_tone"].notna()]
    print(f"{len(have)} votes with a forward forecast and media data, {have['date'].min():%Y-%m} to {have['date'].max():%Y-%m}")
    rows, preds = [], None
    for name, (what, feats) in MEDIA_CANDIDATES.items():
        out = []
        for day in sorted(have.loc[have["date"] >= TEST[0], "date"].unique()):
            train = have[have["date"] < day].dropna(subset=feats)
            test = have[have["date"] == day]
            if len(train) < min_train:
                continue
            if feats:
                ok = test.dropna(subset=feats)
                model = Ridge(alpha=penalty).fit(train[feats].to_numpy(), train["resid"])
                corr = pd.Series(train["resid"].mean(), index=test.index)   # votes without the feature: shift only
                if len(ok):
                    corr[ok.index] = model.predict(ok[feats].to_numpy())
            else:
                corr = pd.Series(train["resid"].mean(), index=test.index)
            out.append(test.assign(pred_c=inv_logit(logit(test["pred"]) + corr)))
        o = pd.concat(out)
        base = o[["anr", "date", "actual", "pred"]]
        cand = o[["anr", "date", "actual"]].assign(pred=o["pred_c"])
        gain, lo, hi = paired_gain(base, cand)
        sb, sc = summarise(base), summarise(cand)
        rows.append({"candidate": name, "what": what, "n": sc["n"], "official_mae": sb["mae"], "mae": sc["mae"],
                     "gain": gain, "gain_lo": lo, "gain_hi": hi, "bias": sc["bias"],
                     "official_hit": sb["outcome_hit"], "hit": sc["outcome_hit"]})
        col = o[["anr", "pred_c"]].rename(columns={"pred_c": name})
        preds = o[["anr", "date", "legal_form", "actual", "pred", "media_n", "media_tone"]].merge(col, on="anr") \
            if preds is None else preds.merge(col, on="anr")
    table = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    tag = "" if penalty == 1.0 else "_no_penalty"
    table.to_csv(OUT / f"media_correction{tag}.csv", index=False)
    preds.to_csv(OUT / f"media_correction{tag}_forward.csv", index=False)
    print(table.drop(columns="what").round(2).to_string(index=False))
    print(f"correlation of tone with the official model's logit error, all {len(have)} votes: "
          f"{have['tone'].corr(have['resid']):.2f}; with the real yes share: {have['tone'].corr(have['actual']):.2f}")
    return table


# ---------------------------------------------------------------- turnout per vote date

def turnout_frame() -> pd.DataFrame:
    """One row per vote date: national turnout and features known before the vote."""
    votes, _ = load()
    v = vote_features().sort_values("date").reset_index(drop=True)
    v["media_rel"] = media_relative(v)
    v = v.merge(votes[["anr", "legal_form", "nr_yes", "nr_no", "yes_camp_national", "no_camp_national"]], on="anr", how="left")
    nr = v["nr_yes"] / (v["nr_yes"] + v["nr_no"])
    v["nr_split"] = 0.5 - (nr - 0.5).abs()                      # 0 = unanimous, 0.5 = evenly split
    v["camp_split"] = v[["yes_camp_national", "no_camp_national"]].min(axis=1)   # voter share of the smaller camp
    v["is_ini"] = (v["legal_form"] == "popular_initiative").astype(float)
    v["is_opt"] = (v["legal_form"] == "optional_referendum").astype(float)
    v["sig_known"] = v["sig_speed"].notna() | (v["legal_form"] == "mandatory_referendum")
    g = v.groupby("date")
    t = pd.DataFrame({
        "turnout": g["turnout"].mean(), "n_proposals": g["n_proposals"].max(),
        "n_ini": g["is_ini"].sum(), "n_opt": g["is_opt"].sum(),
        # missing if any proposal with a signature collection has no speed yet (as for 29 November 2026)
        "max_sig_log": np.log1p(g["sig_speed"].max().where(g["sig_known"].all())), "max_nr_split": g["nr_split"].max(),
        "max_camp_split": g["camp_split"].max(),
        "media_max": np.log(g["media_rel"].max()), "media_sum": np.log(g["media_rel"].sum(min_count=1)),
        "media_all": g["media_rel"].apply(lambda s: s.notna().all()),
    }).reset_index()
    t["lag8"] = t["turnout"].shift(1).rolling(8).mean()
    t["lag1"] = t["turnout"].shift(1)
    return t


TURNOUT_BASE = ["lag8", "n_proposals", "n_ini", "n_opt", "max_sig_log", "max_nr_split", "max_camp_split"]
TURNOUT_MODELS = {
    "structure": ("past turnout, number and type of proposals, signature speed, split in Parliament and among parties",
                  TURNOUT_BASE),
    "structure_media_max": ("structure plus the coverage of the most covered proposal", TURNOUT_BASE + ["media_max"]),
    "structure_media_sum": ("structure plus the summed coverage of all proposals", TURNOUT_BASE + ["media_sum"]),
    "media_max_only": ("past turnout plus the coverage of the most covered proposal", ["lag8", "media_max"]),
}


def turnout_forward(t: pd.DataFrame, feats: list[str], first: str, start: str, min_train: int = 12) -> pd.DataFrame:
    """Forecast the turnout of every date from `first` on with a linear model fitted on earlier
    dates from `start` on. Missing features take the training mean."""
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    known = t[(t["date"] >= start) & t["turnout"].notna() & t["lag8"].notna()]
    rows = []
    for day in known.loc[known["date"] >= first, "date"]:
        train, test = known[known["date"] < day], known[known["date"] == day]
        if len(train) < min_train:
            continue
        means = train[feats].mean()
        model = make_pipeline(StandardScaler(), Ridge(alpha=1.0)).fit(train[feats].fillna(means).to_numpy(), train["turnout"])
        rows.append({"date": day, "actual": float(test["turnout"].iloc[0]), "baseline": float(test["lag8"].iloc[0]),
                     "pred": float(model.predict(test[feats].fillna(means).to_numpy())[0])})
    return pd.DataFrame(rows)


def run_turnout() -> pd.DataFrame:
    t = turnout_frame()
    OUT.mkdir(parents=True, exist_ok=True)
    t.to_csv(OUT / "turnout_dates.csv", index=False)
    rows = []
    # (a) all dates 2005 to 2026, model without media, trained from 1990
    r = turnout_forward(t, TURNOUT_BASE, SEL[0], "1990-01-01")
    for label, span in (("2005-2017", SEL), ("2018-2026", TEST)):
        p = period(r, span)
        rows.append({"model": "structure", "period": label, "n_dates": len(p),
                     "baseline_mae": float((p["baseline"] - p["actual"]).abs().mean()),
                     "mae": float((p["pred"] - p["actual"]).abs().mean()),
                     "corr": float(p["pred"].corr(p["actual"]))})
    r.to_csv(OUT / "turnout_forward_structure.csv", index=False)
    # (b) dates with media data for every proposal, 2018 to 2026, trained from 2013
    med = t[t["media_all"] & t["media_max"].notna()]
    print(f"{len(med)} vote dates with relative media coverage for every proposal, "
          f"{med['date'].min():%Y-%m} to {med['date'].max():%Y-%m}")
    keep = None
    for name, (what, feats) in TURNOUT_MODELS.items():
        r = turnout_forward(med, feats, TEST[0], "2013-01-01", min_train=10)
        keep = r[["date", "actual", "baseline"]] if keep is None else keep
        keep = keep.merge(r[["date", "pred"]].rename(columns={"pred": name}), on="date")
        rows.append({"model": name + " (trained from 2013)", "period": "2018-2026, dates with media data", "n_dates": len(r),
                     "baseline_mae": float((r["baseline"] - r["actual"]).abs().mean()),
                     "mae": float((r["pred"] - r["actual"]).abs().mean()), "corr": float(r["pred"].corr(r["actual"]))})
    keep.to_csv(OUT / "turnout_forward_media.csv", index=False)
    table = pd.DataFrame(rows)
    table.to_csv(OUT / "turnout_models.csv", index=False)
    print(table.round(2).to_string(index=False))
    # forecast for 29 November 2026 from the structure model (all dates from 1990). The media
    # models need the fög coverage of the four proposals, which Swissvotes does not hold yet.
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    hist = t[(t["date"] >= "1990-01-01") & t["turnout"].notna() & t["lag8"].notna()]
    nxt = t[t["date"] == "2026-11-29"]
    means = hist[TURNOUT_BASE].mean()
    m = make_pipeline(StandardScaler(), Ridge(alpha=1.0)).fit(hist[TURNOUT_BASE].fillna(means).to_numpy(), hist["turnout"])
    err = pd.read_csv(OUT / "turnout_forward_structure.csv")
    half = float(np.percentile((err["pred"] - err["actual"]).abs(), 80))
    fc = float(m.predict(nxt[TURNOUT_BASE].fillna(means).to_numpy())[0])
    pd.DataFrame([{"date": "2026-11-29", "model": "structure", "turnout_forecast": fc, "lo80": fc - half, "hi80": fc + half,
                   "baseline_last8": float(nxt["lag8"].iloc[0]),
                   "missing_inputs": ",".join(c for c in TURNOUT_BASE if nxt[c].isna().iloc[0])}]
                 ).to_csv(OUT / "turnout_forecast_2026-11-29.csv", index=False)
    print(f"29 November 2026, structure model: turnout {fc:.1f} percent (80 percent of past errors within {half:.1f} points); "
          f"mean of the last eight dates {float(nxt['lag8'].iloc[0]):.1f}; inputs missing: "
          f"{[c for c in TURNOUT_BASE if nxt[c].isna().iloc[0]]}")
    # the same with media coverage. Swissvotes has no media numbers for 29 November yet; the fög
    # interim report of 18 November 2026 lists all 74 proposals since September 2018 on one basis
    # (nine weeks of the campaign). Relative coverage = items of a proposal divided by the median
    # of the 70 earlier proposals in that list, which matches media_relative() if coverage after
    # nine weeks relates to the median as it does after the full window.
    fo = pd.read_csv("data/manual/foeg_interim_2026-11_resonance.csv")
    now, before = fo[fo["vote_of_2026_11_29"] == 1], fo[fo["vote_of_2026_11_29"] == 0]
    rel = now["media_items_9_weeks"] / before["media_items_9_weeks"].median()
    x_now = nxt.assign(media_max=np.log(rel.max()), media_sum=np.log(rel.sum()))
    out = []
    for name in ("media_max_only", "structure_media_max", "structure_media_sum"):
        feats = TURNOUT_MODELS[name][1]
        mm = med[med["turnout"].notna() & med["lag8"].notna()]
        means = mm[feats].mean()
        mod = make_pipeline(StandardScaler(), Ridge(alpha=1.0)).fit(mm[feats].fillna(means).to_numpy(), mm["turnout"])
        val = float(mod.predict(x_now[feats].fillna(means).to_numpy())[0])
        e80 = float(np.percentile((keep[name] - keep["actual"]).abs(), 80))
        out.append({"date": "2026-11-29", "model": name, "turnout_forecast": val, "lo80": val - e80, "hi80": val + e80,
                    "n_training_dates": len(mm), "relative_coverage_top_proposal": float(rel.max()),
                    "relative_coverage_sum": float(rel.sum())})
        print(f"29 November 2026, {name}: turnout {val:.1f} percent (80 percent of past errors within {e80:.1f} points)")
    pd.DataFrame(out).to_csv(OUT / "turnout_forecast_media_2026-11-29.csv", index=False)
    print(f"relative coverage of the most covered proposal on 29 November: {rel.max():.2f} (1 = median proposal since 2018)")
    print(f"plain correlation, dates with media data: turnout with log coverage of the most covered proposal "
          f"{med['turnout'].corr(med['media_max']):.2f}, with the summed coverage {med['turnout'].corr(med['media_sum']):.2f}, "
          f"with the number of proposals {med['turnout'].corr(med['n_proposals']):.2f}")
    return table


def run_turnout_effect() -> pd.DataFrame:
    """Descriptive: how does the real turnout of a date relate to the yes share and to the
    official model's error, by type of vote? 2005 to 2026."""
    f = pd.read_csv("outputs/statmodel_forward.csv", dtype={"anr": str}, parse_dates=["date"])
    t = turnout_frame()[["date", "turnout"]]
    m = f.merge(t, on="date")
    m["error"] = m["actual"] - m["pred"]
    rows = []
    for lf, g in [("all", m)] + list(m.groupby("legal_form")):
        if len(g) < 8:
            continue
        slope = np.polyfit(g["turnout"], g["actual"], 1)[0]
        rows.append({"type": lf, "n": len(g), "corr_turnout_yes": g["turnout"].corr(g["actual"]),
                     "yes_points_per_turnout_point": slope,
                     "corr_turnout_model_error": g["turnout"].corr(g["error"]),
                     "mean_abs_error_low_turnout": g.loc[g["turnout"] < g["turnout"].median(), "error"].abs().mean(),
                     "mean_abs_error_high_turnout": g.loc[g["turnout"] >= g["turnout"].median(), "error"].abs().mean()})
    table = pd.DataFrame(rows)
    table.to_csv(OUT / "turnout_effect.csv", index=False)
    print(table.round(2).to_string(index=False))
    return table


# ---------------------------------------------------------------- model class and penalty

def run_model_class() -> pd.DataFrame:
    """Gradient boosting on the official features, and the official ridge at a weaker and a
    stronger penalty for every data candidate (robustness of the verdicts)."""
    from sklearn.ensemble import HistGradientBoostingRegressor

    global ALPHA
    d, vc = extended_design()
    cols = feature_columns(d, "full")
    base = forward(d, vc, cols, [])
    rows = [score("official", "ridge, penalty 3000", base, base)]
    gb = forward(d, vc, cols, [], make_model=lambda: HistGradientBoostingRegressor(max_depth=3, random_state=0))
    rows.append(score("gradient_boosting", "HistGradientBoostingRegressor, depth 3, defaults", base, gb))
    gb.to_csv(OUT / "gradient_boosting_forward.csv", index=False)
    official_alpha = ALPHA
    for alpha in (300.0, 30000.0):
        ALPHA = alpha
        b = forward(d, vc, cols, [])
        rows.append(score(f"ridge_{alpha:g}", f"official features, penalty {alpha:g}", base, b))
        for name, (what, extra) in YES_CANDIDATES.items():
            c = forward(d, vc, cols, extra)
            r = score(f"{name}@{alpha:g}", f"{what}; against the ridge with penalty {alpha:g}", b, c)
            r["verdict"] = "robustness only"
            rows.append(r)
    ALPHA = official_alpha
    table = pd.DataFrame(rows)
    table.to_csv(OUT / "model_class.csv", index=False)
    show = ["candidate", "sel_mae", "sel_gain", "sel_gain_lo", "sel_gain_hi", "test_mae", "test_gain", "test_hit", "verdict"]
    print(table[show].round(2).to_string(index=False))
    return table


# ---------------------------------------------------------------- descriptive tables for the write-up

def run_describe() -> None:
    """What the official model leans on, where it misses, and how the economy relates to votes."""
    d, vc = extended_design()
    cols = feature_columns(d, "full")
    train = d.dropna(subset=["yes_share"] + cols)
    train = train[train["date"] >= f"{WINDOW}-01-01"]
    model = fit(train, cols, ALPHA)
    coef = pd.DataFrame({"feature": cols, "coefficient_per_sd_logit": model[-1].coef_})
    coef = coef.reindex(coef["coefficient_per_sd_logit"].abs().sort_values(ascending=False).index)
    coef.to_csv(OUT / "official_coefficients.csv", index=False)
    print(coef.head(12).round(3).to_string(index=False))

    f = pd.read_csv("outputs/statmodel_forward.csv", dtype={"anr": str}, parse_dates=["date"])
    f["anr"] = f["anr"].str.replace(r"\.0$", "", regex=True)
    votes, _ = load()
    f = f.merge(votes[["anr", "title_en", "fc_pos"]], on="anr")
    f["error"] = f["pred"] - f["actual"]
    miss = f.reindex(f["error"].abs().sort_values(ascending=False).index).head(15)
    miss[["anr", "date", "title_en", "legal_form", "actual", "pred", "error"]].to_csv(OUT / "largest_misses.csv", index=False)
    print(miss[["anr", "date", "title_en", "actual", "pred", "error"]].round(1).to_string(index=False))

    e = f.merge(date_features(f["date"]), on="date")
    e["with_government"] = np.where(e["fc_pos"] == "yes", e["actual"], 100 - e["actual"])
    rows = []
    for c in ("smi_r12", "smi_r3", "jobless", "jobless_d12"):
        ini = e[e["legal_form"] == "popular_initiative"]
        rows.append({"series": c, "n_votes": len(e), "n_dates": e["date"].nunique(),
                     "corr_with_share_voting_with_federal_council": e[c].corr(e["with_government"]),
                     "corr_with_yes_share_of_initiatives": ini[c].corr(ini["actual"]),
                     "corr_with_official_model_error": e[c].corr(e["error"])})
    econ = pd.DataFrame(rows)
    econ.to_csv(OUT / "economy_correlations.csv", index=False)
    print(econ.round(2).to_string(index=False))


# ---------------------------------------------------------------- shift by policy field

def run_field_shift() -> pd.DataFrame:
    """Correct each forecast by the mean past error of votes in the same policy field."""
    d, vc = extended_design()
    cols = feature_columns(d, "full")
    r = forward(d, vc, cols, [], first_test="1995-01-01")
    votes, _ = load()
    r = r.merge(votes[["anr", "policy_area"]], on="anr").sort_values("date").reset_index(drop=True)
    r["resid"] = logit(r["actual"]) - logit(r["pred"])

    def shifted(by_form: bool) -> pd.Series:
        out = []
        for i, row in r.iterrows():
            past = r[r["date"] < row["date"]]
            field = past[past["policy_area"] == row["policy_area"]]
            both = field[field["legal_form"] == row["legal_form"]]
            if by_form and len(both) >= 5:
                corr = both["resid"].mean()
            elif len(field) >= 8:
                corr = field["resid"].mean()
            else:
                corr = 0.0
            out.append(float(inv_logit(logit(row["pred"]) + corr)))
        return pd.Series(out, index=r.index)

    base = r[["anr", "date", "legal_form", "actual", "pred", "canton_mae"]]
    rows = [score("official", "the official model", base, base)]
    keep = base.rename(columns={"pred": "official"})
    for name, what, by_form in (("field_shift", "mean past error of the same policy field", False),
                                ("field_and_form_shift", "mean past error of the same policy field and legal form", True)):
        cand = base.assign(pred=shifted(by_form))
        rows.append(score(name, what, base, cand))
        keep = keep.merge(cand[["anr", "pred"]].rename(columns={"pred": name}), on="anr")
    table = pd.DataFrame(rows)
    table.to_csv(OUT / "field_shift.csv", index=False)
    keep[keep["date"] >= SEL[0]].drop(columns="canton_mae").to_csv(OUT / "field_shift_forward.csv", index=False)
    show = ["candidate", "sel_mae", "sel_gain", "sel_gain_lo", "sel_gain_hi", "test_mae", "test_gain", "test_hit", "verdict"]
    print(table[show].round(2).to_string(index=False))
    return table


# ---------------------------------------------------------------- categories of proposals

def run_categories() -> pd.DataFrame:
    """Do finer or more categories of proposals improve the model? The official model has the 12
    first-level policy fields of Swissvotes (columns pa_*), alone and x French-speaking and x urban."""
    d, vc = extended_design()
    cols = feature_columns(d, "full")   # fixed here: feature_columns takes every column that starts with pa_
    r = pd.read_csv(RAW / "swissvotes" / "swissvotes_dataset.csv", sep=";", encoding="utf-8-sig", dtype=str)
    r = r.set_index("anr")
    known = lambda c: r[c].where(r[c].notna() & ~r[c].isin([".", ""]))
    extra: dict[str, pd.Series] = {}
    second = known("d1e2")
    for code in sorted(second.dropna().unique()):
        extra[f"second_{code}"] = (second == code).astype(float)
    touches = pd.concat([known(c) for c in ("d1e1", "d2e1", "d3e1")], axis=1)
    for k in range(1, 13):
        extra[f"touch_{k}"] = (touches == str(k)).any(axis=1).astype(float)
    d = d.merge(pd.DataFrame(extra).reset_index(), on="anr", how="left")
    for k in range(1, 13):
        d[f"field_{k}_x_ini"] = d[f"pa_{k}"] * d["lf_popular_initiative"]
        d[f"field_{k}_x_fc"] = d[f"pa_{k}"] * d["fc_yes"]
    d = d.copy()
    base = forward(d, vc, cols, [])
    check_official(base)
    no_fields = forward(d, vc, [c for c in cols if not c.startswith("pa_")], [])
    rows = [score("official", "12 policy fields, alone and x French-speaking and x urban", base, base),
            score("no_policy_fields", "the official model without any policy field", base, no_fields)]
    keep = base[["anr", "date", "legal_form", "actual", "pred"]].rename(columns={"pred": "official"})
    keep = keep.merge(no_fields[["anr", "pred"]].rename(columns={"pred": "no_policy_fields"}), on="anr")
    sets = {
        "second_level": ("plus the 45 second-level fields", [c for c in d.columns if c.startswith("second_")]),
        "all_assigned_fields": ("plus: touches field k, over all up to three assigned fields",
                                [f"touch_{k}" for k in range(1, 13)]),
        "field_x_initiative": ("plus each field x popular initiative", [f"field_{k}_x_ini" for k in range(1, 13)]),
        "field_x_federal_council": ("plus each field x Federal Council yes", [f"field_{k}_x_fc" for k in range(1, 13)]),
    }
    for name, (what, cols_extra) in sets.items():
        cand = forward(d, vc, cols, cols_extra)
        rows.append(score(name, what, base, cand))
        keep = keep.merge(cand[["anr", "pred"]].rename(columns={"pred": name}), on="anr")
    table = pd.DataFrame(rows)
    table.to_csv(OUT / "categories.csv", index=False)
    keep.to_csv(OUT / "categories_forward.csv", index=False)
    show = ["candidate", "sel_mae", "sel_gain", "sel_gain_lo", "sel_gain_hi", "test_mae", "test_gain", "test_hit", "verdict"]
    print(table[show].round(2).to_string(index=False))
    # what the second-level variant would forecast for 29 November 2026 (information only, not official)
    second_cols = sets["second_level"][1]
    train = d.dropna(subset=["yes_share"] + cols)
    train = train[train["date"] >= f"{WINDOW}-01-01"]
    m_off, m_sec = fit(train, cols, ALPHA), fit(train, cols + second_cols, ALPHA)
    w = canton_weights(vc, before="2026-11-29")
    earlier = train.drop_duplicates("anr")["anr"].map(second)
    out = []
    for anr, g in d[d["date"] == "2026-11-29"].groupby("anr"):
        nat = lambda m, c: national_from_cantons(pd.Series(inv_logit(m.predict(g[c].to_numpy())), index=g["canton"]), w)
        out.append({"anr": anr, "second_level_field": second[anr], "earlier_votes_in_field": int((earlier == second[anr]).sum()),
                    "official": nat(m_off, cols), "with_second_level": nat(m_sec, cols + second_cols)})
    variant = pd.DataFrame(out)
    variant.to_csv(OUT / "categories_second_level_2026-11-29.csv", index=False)
    print(variant.round(1).to_string(index=False))
    # error of the official model by first-level field, 2005 to 2026
    votes, _ = load()
    f = base.merge(votes[["anr", "policy_area"]], on="anr")
    f["error"] = f["pred"] - f["actual"]
    by = f.groupby("policy_area")["error"].agg(n="size", mean_error="mean", mean_abs_error=lambda e: e.abs().mean())
    by.to_csv(OUT / "error_by_policy_field.csv")
    print(by.round(1).to_string())
    return table


# ---------------------------------------------------------------- sponsor camp and complexity

# Who launched an initiative or a referendum, sorted by keywords in the Swissvotes column
# `urheber` (German). Written on 24 November 2026 from the sponsor texts alone, without looking at
# results. A text can match several camps; a text that matches none is "other" (citizens'
# committees, single-issue groups, companies, professional bodies).
SPONSOR_KEYWORDS = {
    "left_green": r"\bSP\b|\bSPS\b|Sozialdemokrat|JUSO|Juso|Jungsozialist|Grüne(?!\w*liberal)|Grünen\b|\bGPS\b|Junge Grüne"
                  r"|[Gg]ewerkschaft|\bSGB\b|VPOD|\bUnia\b|Travail[. ]?Suisse|\bPdA\b|Partei der Arbeit|POCH|GSoA|Schweiz ohne Armee"
                  r"|Mieter|\bVCS\b|Verkehrs-Club|Greenpeace|WWF|Pro Natura|Umwelt|Atom|Solar|Tierschutz|Tier im Recht"
                  r"|Franz Weber|Helvetia Nostra|Vier Pfoten|Alpen-?[Ii]nitiative|[Ll]inks|[Ll]inke|grünen? Parlament|Flüchtlingshilf|Hilfswerk|Drittwelt|Solidarit",
    "right": r"\bSVP\b|\bJSVP\b|Schweizerische Volkspartei|AUNS|[Uu]nabhängige und [Nn]eutrale Schweiz|Pro Schweiz|\bEDU\b"
             r"|Eidgenöss?isch-[Dd]emokratische|Schweizer Demokraten|\bSD\b|Nationale Aktion|\bLega\b|Auto-?[Pp]artei"
             r"|Freiheits-Partei|Egerkinger|\bMCG\b|[Rr]echts-|Rechten Lager|Freiheitliche Bewegung",
    "centre_business": r"\bFDP\b|\bJFDP\b|\bJGLP\b|[Ff]reisinn|\bCVP\b|Christlichdemokrat|\bMitte\b|\bGLP\b|Grünliberal|\bEVP\b|Evangelische Volkspartei"
                       r"|\bBDP\b|\bLPS\b|Liberale Partei|\bLdU\b|Landesring|[Bb]ürgerlich|Gewerbeverband|\bSGV\b|economiesuisse"
                       r"|Hauseigentümer|\bHEV\b|\bTCS\b|Touring Club|\bACS\b|Arbeitgeber|Centre Patronal|Automobil|Strassenverkehr"
                       r"|Nutzfahrzeugverband|Transportgewerbe|Bauernverband|Denner"
                       r"|Wirtschaftsverb|Detaillist|Gastro|Hotelier",
}
SPONSOR_CAMPS = [*SPONSOR_KEYWORDS, "other"]


def sponsor_camps(text: object) -> dict[str, float]:
    """Camp indicators for one sponsor text. No text (mandatory referendums, unknown): all zero."""
    import re

    if not isinstance(text, str) or text.strip() in ("", "."):
        return {c: 0.0 for c in SPONSOR_CAMPS}
    hit = {c: float(bool(re.search(pattern, text))) for c, pattern in SPONSOR_KEYWORDS.items()}
    hit["other"] = float(not any(hit.values()))
    return hit


def run_sponsor_complexity() -> pd.DataFrame:
    d, vc = extended_design()
    cols = feature_columns(d, "full")
    r = pd.read_csv(RAW / "swissvotes" / "swissvotes_dataset.csv", sep=";", encoding="utf-8-sig", dtype=str).set_index("anr")
    camps = pd.DataFrame([sponsor_camps(t) for t in r["urheber"]], index=r.index).add_prefix("sponsor_")
    coding = camps.assign(urheber=r["urheber"], rechtsform=r["rechtsform"], datum=r["datum"])
    coding = coding[pd.to_datetime(coding["datum"], dayfirst=True) >= f"{WINDOW}-01-01"]
    OUT.mkdir(parents=True, exist_ok=True)
    coding.to_csv(OUT / "sponsor_coding.csv")
    has = coding[[f"sponsor_{c}" for c in SPONSOR_CAMPS]].sum(axis=1) > 0
    print(f"sponsor text for {int(has.sum())} of {len(coding)} votes since {WINDOW}: "
          + ", ".join(f"{c} {int(coding[f'sponsor_{c}'].sum())}" for c in SPONSOR_CAMPS)
          + f", in more than one camp {int((coding[[f'sponsor_{c}' for c in SPONSOR_KEYWORDS]].sum(axis=1) > 1).sum())}")
    known = lambda c: r[c].where(r[c].notna() & ~r[c].isin([".", ""]))
    n_fields = pd.concat([known(c) for c in ("d1e2", "d2e2", "d3e2")], axis=1).nunique(axis=1)
    words = r["titel_off_d"].str.split().str.len().astype(float)
    extra = camps.assign(fields_2=(n_fields == 2).astype(float), fields_3=(n_fields >= 3).astype(float),
                         title_words=np.log(words), title_words_sq=np.log(words) ** 2).reset_index()
    d = d.merge(extra, on="anr", how="left")
    for c in SPONSOR_CAMPS:
        d[f"sponsor_{c}_x_ini"] = d[f"sponsor_{c}"] * d["lf_popular_initiative"]
        d[f"sponsor_{c}_x_opt"] = d[f"sponsor_{c}"] * d["lf_optional_referendum"]
    d = d.copy()
    base = forward(d, vc, cols, [])
    check_official(base)
    sets = {
        "sponsor_camp": ("camp of the sponsors x initiative and x optional referendum",
                         [f"sponsor_{c}_x_{k}" for c in SPONSOR_CAMPS for k in ("ini", "opt")]),
        "sponsor_camp_initiatives": ("camp of the sponsors, initiatives only",
                                     [f"sponsor_{c}_x_ini" for c in SPONSOR_CAMPS]),
        "complexity_fields": ("number of policy fields assigned to the proposal (2, 3)", ["fields_2", "fields_3"]),
        "complexity_title": ("length of the official title in words, with its square", ["title_words", "title_words_sq"]),
        "complexity_both": ("both complexity proxies", ["fields_2", "fields_3", "title_words", "title_words_sq"]),
    }
    rows = [score("official", "the official model", base, base)]
    keep = base[["anr", "date", "legal_form", "actual", "pred"]].rename(columns={"pred": "official"})
    for name, (what, cols_extra) in sets.items():
        cand = forward(d, vc, cols, cols_extra)
        rows.append(score(name, what, base, cand))
        keep = keep.merge(cand[["anr", "pred"]].rename(columns={"pred": name}), on="anr")
    table = pd.DataFrame(rows)
    table.to_csv(OUT / "sponsor_complexity.csv", index=False)
    keep.to_csv(OUT / "sponsor_complexity_forward.csv", index=False)
    show = ["candidate", "sel_mae", "sel_gain", "sel_gain_lo", "sel_gain_hi", "test_mae", "test_gain", "test_hit", "verdict"]
    print(table[show].round(2).to_string(index=False))
    # descriptive: result and official error by sponsor camp, 2005 to 2026
    f = base.merge(camps.reset_index(), on="anr")
    f["error"] = f["pred"] - f["actual"]
    out = []
    for lf in ("popular_initiative", "optional_referendum"):
        for c in SPONSOR_CAMPS:
            g = f[(f["legal_form"] == lf) & (f[f"sponsor_{c}"] == 1)]
            if len(g):
                out.append({"type": lf, "sponsor": c, "n": len(g), "mean_yes": g["actual"].mean(),
                            "accepted_share": (g["actual"] > 50).mean(), "official_mean_error": g["error"].mean(),
                            "official_mean_abs_error": g["error"].abs().mean()})
    by = pd.DataFrame(out)
    by.to_csv(OUT / "result_by_sponsor.csv", index=False)
    print(by.round(2).to_string(index=False))
    return table


# ---------------------------------------------------------------- everything that helped a little, combined

def combined_design() -> tuple[pd.DataFrame, pd.DataFrame, list[str], dict[str, list[str]]]:
    """The design with every candidate column, the official columns, and the columns per candidate."""
    d, vc = extended_design()
    cols = feature_columns(d, "full")
    r = pd.read_csv(RAW / "swissvotes" / "swissvotes_dataset.csv", sep=";", encoding="utf-8-sig", dtype=str).set_index("anr")
    known = lambda c: r[c].where(r[c].notna() & ~r[c].isin([".", ""]))
    extra: dict[str, pd.Series] = {}
    second = known("d1e2")
    for code in sorted(second.dropna().unique()):
        extra[f"second_{code}"] = (second == code).astype(float)
    touches = pd.concat([known(c) for c in ("d1e1", "d2e1", "d3e1")], axis=1)
    for k in range(1, 13):
        extra[f"touch_{k}"] = (touches == str(k)).any(axis=1).astype(float)
    camps = pd.DataFrame([sponsor_camps(t) for t in r["urheber"]], index=r.index).add_prefix("sponsor_")
    d = d.merge(pd.DataFrame(extra).join(camps).reset_index(), on="anr", how="left")
    for k in range(1, 13):
        d[f"field_{k}_x_fc"] = d[f"pa_{k}"] * d["fc_yes"]
    for c in SPONSOR_CAMPS:
        d[f"sponsor_{c}_x_ini"] = d[f"sponsor_{c}"] * d["lf_popular_initiative"]
    groups = {name: extra_cols for name, (_, extra_cols) in YES_CANDIDATES.items()}
    groups |= {
        "second_level": [c for c in d.columns if c.startswith("second_")],
        "all_assigned_fields": [f"touch_{k}" for k in range(1, 13)],
        "field_x_federal_council": [f"field_{k}_x_fc" for k in range(1, 13)],
        "sponsor_camp_initiatives": [f"sponsor_{c}_x_ini" for c in SPONSOR_CAMPS],
        "coalition_flags": ["gov_united", "svp_against", "sps_against", "fdp_svp_against"],
    }
    return d.copy(), vc, cols, groups


# chosen from the single results (docs/decisions.md, 24 November), before any combination was run
PICKED_ON_SELECTION = ["council_of_states", "signature_speed", "smi_r3", "second_level", "field_x_federal_council"]
PICKED_ON_TEST = ["smi_r12", "smi_r3", "jobless", "council_of_states", "time_trend", "second_level", "all_assigned_fields",
                  "sponsor_camp_initiatives"]


def tone_corrected(res: pd.DataFrame, min_train: int = 25) -> pd.DataFrame:
    """Forecasts from 2018 on corrected by the tone of the media coverage, as in run_media: the
    correction is learned only from earlier votes with fög data (from 2013)."""
    v = vote_features()
    m = res.merge(v[["anr", "media_tone"]], on="anr", how="left")
    m["resid"] = logit(m["actual"]) - logit(m["pred"])
    m["tone"] = m["media_tone"] / 100.0
    have = m[m["tone"].notna()]
    out = []
    for day in sorted(m.loc[m["date"] >= TEST[0], "date"].unique()):
        train, test = have[have["date"] < day], m[m["date"] == day].copy()
        if len(train) < min_train:
            out.append(test)
            continue
        model = Ridge(alpha=1.0).fit(train[["tone"]].to_numpy(), train["resid"])
        corr = pd.Series(train["resid"].mean(), index=test.index)
        ok = test.dropna(subset=["tone"])
        if len(ok):
            corr[ok.index] = model.predict(ok[["tone"]].to_numpy())
        out.append(test.assign(pred=inv_logit(logit(test["pred"]) + corr)))
    return pd.concat(out)[["anr", "date", "legal_form", "actual", "pred", "canton_mae"]]


def run_combined() -> pd.DataFrame:
    """How much better is the model with everything that helped a little, all at once?"""
    from src.statmodel import past_bias_shift

    d, vc, cols, groups = combined_design()
    flat = lambda names: list(dict.fromkeys(c for n in names for c in groups[n]))
    start = "1995-01-01"   # forecasts from 1995, so the past-error shift has earlier errors to learn from
    base_all = forward(d, vc, cols, [], first_test=start)
    base = base_all[base_all["date"] >= SEL[0]].reset_index(drop=True)
    check_official(base)

    def from_2005(r: pd.DataFrame) -> pd.DataFrame:
        return r[r["date"] >= SEL[0]].reset_index(drop=True)

    fair = forward(d, vc, cols, flat(PICKED_ON_SELECTION), first_test=start)
    best = forward(d, vc, cols, flat(PICKED_ON_TEST), first_test=start)
    best_flags = forward(d, vc, cols, flat(PICKED_ON_TEST + ["coalition_flags"]), first_test=start)
    shifted = best_flags.copy()
    shifted["pred"] = (shifted["pred"] - past_bias_shift(shifted)).clip(0, 100)
    stages = [
        ("A_picked_on_2005_2017", "fair: all candidates that helped on 2005 to 2017, at once", from_2005(fair)),
        ("B1_picked_on_2018_2026", "best case: all candidates that helped on 2018 to 2026, at once", from_2005(best)),
        ("B2_plus_coalition_flags", "B1 plus Ben's coalition flags", from_2005(best_flags)),
        ("B3_plus_past_error_shift", "B2 plus Ben's past-error shift", from_2005(shifted)),
    ]
    rows = [score("official", "the official model", base, base)]
    keep = base[["anr", "date", "legal_form", "actual", "pred"]].rename(columns={"pred": "official"})
    for name, what, res in stages:
        rows.append(score(name, what, base, res))
        keep = keep.merge(res[["anr", "pred"]].rename(columns={"pred": name}), on="anr")
    # media tone exists from 2013, so its stage can only be scored on 2018 to 2026
    for name, what, res in (("A_plus_media_tone", "A plus the media tone correction", from_2005(fair)),
                            ("B4_plus_media_tone", "B3 plus the media tone correction", from_2005(shifted))):
        toned = tone_corrected(res)
        b = period(base, TEST)
        gain, lo, hi = paired_gain(b, toned)
        sc = summarise(toned)
        rows.append({"candidate": name, "what": what, "test_n": sc["n"], "test_mae": sc["mae"], "test_bias": sc["bias"],
                     "test_hit": sc["outcome_hit"], "test_gain": gain, "test_gain_lo": lo, "test_gain_hi": hi,
                     "verdict": "2018 to 2026 only"})
        keep = keep.merge(toned[["anr", "pred"]].rename(columns={"pred": name}), on="anr", how="left")
    table = pd.DataFrame(rows)
    table.loc[table["verdict"].isin(["recommended", "no gain"]), "verdict"] = "not official, the freeze stands"
    table.to_csv(OUT / "combined.csv", index=False)
    keep.to_csv(OUT / "combined_forward.csv", index=False)
    show = ["candidate", "sel_mae", "sel_gain", "sel_gain_lo", "sel_gain_hi", "test_mae", "test_gain", "test_gain_lo", "test_gain_hi", "test_hit"]
    print(table[show].round(2).to_string(index=False))

    # what the combinations would say for 29 November 2026 (information only)
    w = canton_weights(vc, before="2026-11-29")
    new = d[d["date"] == "2026-11-29"]
    train = d.dropna(subset=["yes_share"] + cols)
    train = train[train["date"] >= f"{WINDOW}-01-01"]
    def forecast(extra_cols: list[str]) -> dict[str, float]:
        tr, te = train.copy(), new.copy()
        means = tr[extra_cols].mean()
        tr[extra_cols], te[extra_cols] = tr[extra_cols].fillna(means), te[extra_cols].fillna(means)
        model = fit(tr, cols + extra_cols, ALPHA)
        return {anr: national_from_cantons(pd.Series(inv_logit(model.predict(g[cols + extra_cols].to_numpy())), index=g["canton"]), w)
                for anr, g in te.groupby("anr")}
    official, a, b2 = forecast([]), forecast(flat(PICKED_ON_SELECTION)), forecast(flat(PICKED_ON_TEST + ["coalition_flags"]))
    shift_now = float((best_flags["pred"] - best_flags["actual"]).mean())
    nov = pd.DataFrame([{"anr": k, "official": official[k], "A_picked_on_2005_2017": a[k], "B2_plus_coalition_flags": b2[k],
                         "B3_plus_past_error_shift": b2[k] - shift_now} for k in sorted(official)])
    nov.to_csv(OUT / "combined_2026-11-29.csv", index=False)
    print(nov.round(1).to_string(index=False))
    return table


# ---------------------------------------------------------------- splits inside the parties

SPLIT_PARTIES = {"svp": "svp", "sps": "sps", "fdp": "fdp", "cvp": "centre", "mitte": "centre", "gps": "gps", "glp": "glp"}
GOVERNING = ["svp", "sps", "fdp", "centre"]


def party_splits() -> pd.DataFrame:
    """Per vote: how many cantonal sections of the six large parties deviate from their national
    party (Swissvotes pdev-<party>_<canton>: 1 deviating yes, 2 deviating no, 3 none, 4 blank,
    5 free vote). National youth parties and associations are not counted."""
    import re

    r = pd.read_csv(RAW / "swissvotes" / "swissvotes_dataset.csv", sep=";", encoding="utf-8-sig", dtype=str)
    out = pd.DataFrame({"anr": r["anr"], "split_yes_n": 0.0, "split_no_n": 0.0, "split_free_n": 0.0,
                        **{f"split_{g}": 0.0 for g in GOVERNING}})
    for c in r.columns:
        m = re.fullmatch(r"pdev-([a-z]+)_([A-Z]{2})", c)
        if not m or m[1] not in SPLIT_PARTIES or m[2] == "CH":
            continue
        party = SPLIT_PARTIES[m[1]]
        yes, no = (r[c] == "1").astype(float), (r[c] == "2").astype(float)
        out["split_yes_n"] += yes
        out["split_no_n"] += no
        out["split_free_n"] += r[c].isin(["3", "4", "5"]).astype(float)
        if party in GOVERNING:
            out[f"split_{party}"] += yes - no
    return out


def run_party_splits() -> pd.DataFrame:
    d, vc = extended_design()
    cols = feature_columns(d, "full")
    sp = party_splits()
    d = d.merge(sp, on="anr", how="left").copy()
    base = forward(d, vc, cols, [])
    check_official(base)
    sets = {
        "split_counts": ("sections deviating to yes, to no, to a free vote", ["split_yes_n", "split_no_n", "split_free_n"]),
        "split_governing": ("per governing party: sections to yes minus sections to no", [f"split_{g}" for g in GOVERNING]),
        "split_all": ("both", ["split_yes_n", "split_no_n", "split_free_n", *[f"split_{g}" for g in GOVERNING]]),
    }
    rows = [score("official", "the official model", base, base)]
    keep = base[["anr", "date", "legal_form", "actual", "pred"]].rename(columns={"pred": "official"})
    for name, (what, extra) in sets.items():
        cand = forward(d, vc, cols, extra)
        rows.append(score(name, what, base, cand))
        keep = keep.merge(cand[["anr", "pred"]].rename(columns={"pred": name}), on="anr")
    table = pd.DataFrame(rows)
    table.to_csv(OUT / "party_splits.csv", index=False)
    keep.to_csv(OUT / "party_splits_forward.csv", index=False)
    show = ["candidate", "sel_mae", "sel_gain", "sel_gain_lo", "sel_gain_hi", "test_mae", "test_gain", "test_gain_lo", "test_gain_hi", "test_hit"]
    print(table[show].round(2).to_string(index=False))
    # descriptive: do deviating sections go with the model's error?
    f = base.merge(sp, on="anr")
    f["error"] = f["actual"] - f["pred"]
    f["net"] = f["split_yes_n"] - f["split_no_n"]
    print(f"correlation of (sections to yes minus sections to no) with the result minus the forecast: {f['net'].corr(f['error']):.2f}; "
          f"with the result itself: {f['net'].corr(f['actual']):.2f} ({len(f)} votes)")
    now = sp[sp["anr"].isin(["690", "691", "692", "693"])]
    print(now.to_string(index=False))
    return table


# ---------------------------------------------------------------- what a yes would do (coded by a language model)

def run_proposal_properties() -> pd.DataFrame:
    """Properties of each proposal coded by a language model from the title (src/proposal_coding.py).
    Suspect by construction: the model knows the results of the votes before June 2026."""
    from src.proposal_coding import PROPERTIES, load as load_coding

    d, vc = extended_design()
    cols = feature_columns(d, "full")
    coding = load_coding().rename(columns={k: f"coded_{k}" for k in PROPERTIES})
    d = d.merge(coding, on="anr", how="left").copy()
    base = forward(d, vc, cols, [])
    check_official(base)
    money = ["coded_gives_money", "coded_costs_money", "coded_cuts_benefit"]
    sets = {
        "coded_money": ("gives money, costs money, cuts a benefit", money),
        "coded_all": ("all eight coded properties", [f"coded_{k}" for k in PROPERTIES]),
    }
    rows = [score("official", "the official model", base, base)]
    keep = base[["anr", "date", "legal_form", "actual", "pred"]].rename(columns={"pred": "official"})
    for name, (what, extra) in sets.items():
        cand = forward(d, vc, cols, extra)
        rows.append(score(name, what, base, cand))
        keep = keep.merge(cand[["anr", "pred"]].rename(columns={"pred": name}), on="anr")
    table = pd.DataFrame(rows)
    table.to_csv(OUT / "proposal_properties.csv", index=False)
    keep.to_csv(OUT / "proposal_properties_forward.csv", index=False)
    show = ["candidate", "sel_mae", "sel_gain", "sel_gain_lo", "sel_gain_hi", "test_mae", "test_gain", "test_gain_lo", "test_gain_hi", "test_hit"]
    print(table[show].round(2).to_string(index=False))
    # the two votes after the language model's knowledge cutoff, where the coding cannot carry hindsight
    clean = keep[keep["anr"].isin(["688", "689"])]
    print("votes after the cutoff:", {c: round(float((clean[c] - clean["actual"]).abs().mean()), 1) for c in ["official", *sets]})
    # descriptive: how does the official model miss, by coded property? (2005 to 2026)
    f = base.merge(coding, on="anr")
    f["error"] = f["actual"] - f["pred"]
    by = pd.DataFrame([{"property": k, "votes_with_it": int((f[f"coded_{k}"] != 0).sum()),
                        "mean_yes_with": f.loc[f[f"coded_{k}"] != 0, "actual"].mean(),
                        "result_minus_forecast_with": f.loc[f[f"coded_{k}"] != 0, "error"].mean(),
                        "result_minus_forecast_without": f.loc[f[f"coded_{k}"] == 0, "error"].mean()} for k in PROPERTIES])
    by.to_csv(OUT / "proposal_properties_errors.csv", index=False)
    print(by.round(1).to_string(index=False))
    now = coding[coding["anr"].isin(["690", "691", "692", "693"])]
    print(now.to_string(index=False))
    return table


# ---------------------------------------------------------------- structure: who is in the camp

BIG_PARTIES = {"svp": ["svp"], "sps": ["sps"], "fdp": ["fdp"], "centre": ["mitte", "cvp"], "gps": ["gps"], "glp": ["glp"]}
PATTERN_PARTIES = ["svp", "sps", "fdp", "centre"]
PULL = 5   # a coalition pattern with n earlier votes gets weight n / (n + PULL), the type of vote the rest


def structure_design() -> tuple[pd.DataFrame, pd.DataFrame, list[str], dict[str, list[str]]]:
    """The official design plus party-specific features and the coalition pattern prior."""
    votes, vc = load()
    d = design(votes, vc)
    cols = feature_columns(d, "full")
    v = votes.set_index("anr")
    sign = pd.DataFrame(index=v.index)
    for party, names in BIG_PARTIES.items():
        rec = v[f"rec_{names[0]}"]
        for other in names[1:]:
            rec = rec.fillna(v[f"rec_{other}"])
        sign[f"sign_{party}"] = rec.map({"yes": 1.0, "no": -1.0}).fillna(0.0)

    # coalition pattern prior, from earlier votes only
    info = v.loc[v["legal_form"].isin(["mandatory_referendum", "optional_referendum", "popular_initiative", "counter_proposal"])
                 & v["yes_national"].notna() | v.index.isin(["690", "691", "692", "693"]), ["date", "legal_form", "yes_national"]].copy()
    info = info.join(sign[[f"sign_{p}" for p in PATTERN_PARTIES]])
    info["pattern"] = info["legal_form"] + "|" + info[[f"sign_{p}" for p in PATTERN_PARTIES]].astype(int).astype(str).agg(",".join, axis=1)
    info["target"] = logit(info["yes_national"])
    info = info.sort_values("date")
    prior, seen = [], []
    for anr, row in info.iterrows():
        past = info[(info["date"] < row["date"]) & info["target"].notna()]
        same_type = past[past["legal_form"] == row["legal_form"]]
        same = same_type[same_type["pattern"] == row["pattern"]]
        base = same_type["target"].mean() if len(same_type) else past["target"].mean() if len(past) else 0.0
        n = len(same)
        prior.append((n * same["target"].mean() + PULL * base) / (n + PULL) if n else base)
        seen.append(n)
    info["pattern_prior"], info["pattern_n"] = prior, seen

    ps = pd.read_csv("data/processed/party_strength.csv")
    strength = {(int(r.year), r.canton, r.party): r.strength for r in ps.itertuples()}
    d = d.merge(sign.reset_index(), on="anr", how="left").merge(info[["pattern_prior", "pattern_n", "pattern"]].reset_index(), on="anr", how="left")
    ey = d["anr"].map(v["election_year"])
    for party, names in BIG_PARTIES.items():
        st = [sum(strength.get((int(y), kt, n), 0.0) for n in names) if pd.notna(y) else np.nan for y, kt in zip(ey, d["canton"])]
        d[f"pull_{party}"] = d[f"sign_{party}"] * np.array(st)
    groups = {"S1": [f"pull_{p}" for p in BIG_PARTIES] + [f"sign_{p}" for p in BIG_PARTIES], "S2": ["pattern_prior"]}
    return d.copy(), vc, cols, groups


def national_forward(d: pd.DataFrame, vc: pd.DataFrame, extra: list[str], alpha: float = 100.0) -> pd.DataFrame:
    """S4: one row per vote, the national yes share forecast directly."""
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    feats = [c for c in d.columns if c.startswith(("lf_", "pa_")) and "_x_" not in c] + [
        "fc_yes", "parl_yes", "nr_yes_share", "nr_missing", "yes_camp_national", "no_camp_national"] + extra
    truth = actual_national(vc)
    one = d.drop_duplicates("anr").copy()
    one["actual"] = one["anr"].map(truth)
    known = one[(one["date"] >= f"{WINDOW}-01-01") & one["actual"].notna()].dropna(subset=feats)
    rows = []
    for day in sorted(known.loc[known["date"] >= SEL[0], "date"].unique()):
        train, test = known[known["date"] < day], known[known["date"] == day]
        model = make_pipeline(StandardScaler(), Ridge(alpha=alpha)).fit(train[feats].to_numpy(), logit(train["actual"]))
        pred = inv_logit(model.predict(test[feats].to_numpy()))
        rows += [{"anr": a, "date": day, "legal_form": lf, "actual": y, "pred": float(p), "canton_mae": np.nan}
                 for a, lf, y, p in zip(test["anr"], test["legal_form"], test["actual"], pred)]
    return pd.DataFrame(rows)


def run_structure() -> pd.DataFrame:
    d, vc, cols, groups = structure_design()
    base = forward(d, vc, cols, [])
    check_official(base)
    s1, s2 = groups["S1"], groups["S2"]
    runs = {
        "S1_party_specific": ("each large party with its own weight", lambda: forward(d, vc, cols, s1)),
        "S2_coalition_pattern": ("mean result of earlier votes with the same coalition pattern", lambda: forward(d, vc, cols, s2)),
        "S3_recency": ("earlier votes count less, half-life 10 years", lambda: forward(d, vc, cols, [], half_life_years=10.0)),
        "S4_national_model": ("one row per vote, national share directly", lambda: national_forward(d, vc, [])),
        "S1_S2": ("party-specific weights and coalition pattern", lambda: forward(d, vc, cols, s1 + s2)),
        "S1_S2_S3": ("party-specific weights, coalition pattern and recency", lambda: forward(d, vc, cols, s1 + s2, half_life_years=10.0)),
    }
    rows = [score("official", "the official model", base, base)]
    keep = base[["anr", "date", "legal_form", "actual", "pred"]].rename(columns={"pred": "official"})
    for name, (what, run) in runs.items():
        cand = run()
        cand = cand[cand["anr"].isin(base["anr"])]
        b = base[base["anr"].isin(cand["anr"])]
        rows.append(score(name, what, b, cand))
        keep = keep.merge(cand[["anr", "pred"]].rename(columns={"pred": name}), on="anr", how="left")
    table = pd.DataFrame(rows)
    table.to_csv(OUT / "structure.csv", index=False)
    keep.to_csv(OUT / "structure_forward.csv", index=False)
    show = ["candidate", "sel_mae", "sel_gain", "sel_gain_lo", "sel_gain_hi", "test_mae", "test_gain", "test_gain_lo", "test_gain_hi", "test_hit", "verdict"]
    print(table[show].round(2).to_string(index=False))
    # where is the floor? how far do results spread among votes with the same party line-up
    one = d.drop_duplicates("anr").set_index("anr")
    v = one[one["date"] >= f"{WINDOW}-01-01"].join(actual_national(vc).rename("actual")).dropna(subset=["actual"])
    grp = v.groupby("pattern")["actual"]
    spread = grp.agg(votes="size", mean_yes="mean", sd="std", lowest="min", highest="max").sort_values("votes", ascending=False)
    spread.to_csv(OUT / "coalition_patterns.csv")
    floor = float((v["actual"] - grp.transform("mean")).abs().mean())
    b = base.set_index("anr").join(one[["pattern_prior"]])
    alone = {label: float((inv_logit(g["pattern_prior"]) - g["actual"]).abs().mean())
             for label, g in (("2005-2017", period(b, SEL)), ("2018-2026", period(b, TEST)))}
    pd.DataFrame([{"votes": len(v), "mean_distance_from_own_pattern_mean_with_hindsight": floor,
                   "pattern_mean_alone_forward_2005_2017": alone["2005-2017"], "pattern_mean_alone_forward_2018_2026": alone["2018-2026"],
                   "correlation_official_with_pattern_mean": float(b["pred"].corr(pd.Series(inv_logit(b["pattern_prior"]), index=b.index)))}]
                 ).to_csv(OUT / "coalition_floor.csv", index=False)
    print(spread[spread["votes"] >= 10].round(1).to_string())
    print(f"mean distance of a result from the mean of its own coalition pattern, with hindsight: {floor:.2f} points over {len(v)} votes; "
          f"pattern mean alone, forward: {alone['2005-2017']:.2f} and {alone['2018-2026']:.2f}")
    pat = d.drop_duplicates("anr").set_index("anr").loc[["690", "691", "692", "693"], ["pattern", "pattern_n", "pattern_prior"]]
    pat["pattern_prior_percent"] = inv_logit(pat["pattern_prior"])
    print(pat.round(2).to_string())
    return table


# ---------------------------------------------------------------- a neural network as the model

def run_neural_network() -> pd.DataFrame:
    """The official features with a small neural network in place of the ridge regression."""
    from sklearn.neural_network import MLPRegressor
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    d, vc = extended_design()
    cols = feature_columns(d, "full")
    base = forward(d, vc, cols, [])
    check_official(base)
    nets = {
        "network_small": ("one hidden layer of 8 units, weight penalty 10",
                          lambda: make_pipeline(StandardScaler(), MLPRegressor(hidden_layer_sizes=(8,), alpha=10.0, max_iter=400,
                                                                               early_stopping=True, random_state=0))),
        "network_medium": ("two hidden layers of 32 and 16 units, weight penalty 1",
                           lambda: make_pipeline(StandardScaler(), MLPRegressor(hidden_layer_sizes=(32, 16), alpha=1.0, max_iter=400,
                                                                                early_stopping=True, random_state=0))),
    }
    rows = [score("official", "ridge regression", base, base)]
    keep = base[["anr", "date", "legal_form", "actual", "pred"]].rename(columns={"pred": "official"})
    for name, (what, make) in nets.items():
        cand = forward(d, vc, cols, [], make_model=make)
        rows.append(score(name, what, base, cand))
        keep = keep.merge(cand[["anr", "pred"]].rename(columns={"pred": name}), on="anr")
    table = pd.DataFrame(rows)
    table.to_csv(OUT / "neural_network.csv", index=False)
    keep.to_csv(OUT / "neural_network_forward.csv", index=False)
    show = ["candidate", "sel_mae", "sel_gain", "sel_gain_lo", "sel_gain_hi", "test_mae", "test_gain", "test_gain_lo", "test_gain_hi", "test_hit"]
    print(table[show].round(2).to_string(index=False))
    return table


# ---------------------------------------------------------------- turnout forecast for the site

OFFICIAL_TURNOUT_MODEL = "structure_media_max"   # lowest forward error of the turnout models (docs/decisions.md)


def official_turnout() -> dict:
    """The turnout forecast for 29 November 2026 as the block "turnout" of the frozen file
    (format in docs/frontend.md). Reads the file written by `src.research turnout`."""
    f = pd.read_csv(OUT / "turnout_forecast_media_2026-11-29.csv").set_index("model").loc[OFFICIAL_TURNOUT_MODEL]
    return {"forecast": round(float(f["turnout_forecast"]), 2), "lo": round(float(f["lo80"]), 2),
            "hi": round(float(f["hi80"]), 2), "interval": 80, "model": OFFICIAL_TURNOUT_MODEL,
            "source": str(OUT / "turnout_forecast_media_2026-11-29.csv")}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("part", choices=["yes", "media", "turnout", "model", "field", "categories", "sponsor", "combined", "splits", "properties", "structure", "network", "describe", "all"])
    a = ap.parse_args()
    if a.part in ("yes", "all"):
        run_yes()
    if a.part in ("media", "all"):
        run_media()
        run_media(penalty=1e-9)
    if a.part in ("model", "all"):
        run_model_class()
    if a.part in ("field", "all"):
        run_field_shift()
    if a.part in ("categories", "all"):
        run_categories()
    if a.part in ("sponsor", "all"):
        run_sponsor_complexity()
    if a.part in ("combined", "all"):
        run_combined()
    if a.part in ("splits", "all"):
        run_party_splits()
    if a.part in ("properties", "all"):
        run_proposal_properties()
    if a.part in ("structure", "all"):
        run_structure()
    if a.part in ("network", "all"):
        run_neural_network()
    if a.part in ("describe", "all"):
        run_describe()
    if a.part in ("turnout", "all"):
        run_turnout()
        run_turnout_effect()


if __name__ == "__main__":
    main()
