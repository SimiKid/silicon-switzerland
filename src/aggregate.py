"""Canton weights, aggregation of persona answers, bootstrap, poll conversion.

These functions decide the reported numbers, so they are covered by tests.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def canton_weights(vote_canton: pd.DataFrame, before: str | pd.Timestamp, n_votes: int = 12) -> pd.Series:
    """Weight of each canton = its share of valid votes, averaged over the last `n_votes`
    federal proposals with results strictly before `before`. Sums to 1."""
    vc = vote_canton.copy()
    vc["date"] = pd.to_datetime(vc["date"])
    vc = vc[(vc["date"] < pd.Timestamp(before)) & vc["valid_votes"].notna()]
    last = vc.drop_duplicates("anr").sort_values(["date", "anr"]).tail(n_votes)["anr"]
    if len(last) < n_votes:
        raise ValueError(f"only {len(last)} votes with valid-vote counts before {before}")
    mean_valid = vc[vc["anr"].isin(last)].groupby("canton")["valid_votes"].mean()
    if len(mean_valid) != 26:
        raise ValueError(f"expected 26 cantons, got {len(mean_valid)}")
    return mean_valid / mean_valid.sum()


def national_from_cantons(canton_yes: pd.Series, weights: pd.Series) -> float:
    """Weighted sum of canton yes shares. Both series are indexed by canton code."""
    missing = set(weights.index) - set(canton_yes.dropna().index)
    if missing:
        raise ValueError(f"no yes share for cantons: {sorted(missing)}")
    w = weights / weights.sum()
    return float((canton_yes.reindex(w.index) * w).sum())


def _yes_value(a: pd.DataFrame) -> pd.Series:
    """Each persona's contribution to the yes share, from 0 to 1. Prompt v3 gives a probability
    (column p_yes); earlier prompts give a yes or no choice, which counts as 1 or 0."""
    if "p_yes" in a.columns:
        return a["p_yes"].astype(float)
    return (a["choice"] == "yes").astype(float)


def canton_yes_shares(answers: pd.DataFrame, everyone_votes: bool = False,
                      weight_col: str | None = None) -> pd.Series:
    """Yes share in percent per canton.

    answers: one row per persona with columns canton, votes (bool), choice ("yes"/"no"/None),
    and optionally p_yes (0 to 1, prompt v3). Default: mean yes value among personas who vote,
    which for yes or no answers is the share of yes. With everyone_votes=True, personas who
    abstain but still state a choice are included (sensitivity check). With weight_col, each
    persona counts in proportion to that column (turnout weighting); without it, equally.
    """
    a = answers[answers["choice"].isin(["yes", "no"])]
    if not everyone_votes:
        a = a[a["votes"].astype(bool)]
    if not weight_col:
        return (100.0 * _yes_value(a).groupby(a["canton"]).mean()).rename("yes_share")
    w = a[weight_col].astype(float)
    weighted = (_yes_value(a) * w).groupby(a["canton"]).sum() / w.groupby(a["canton"]).sum()
    return (100.0 * weighted).rename("yes_share")


def silicon_national(answers: pd.DataFrame, weights: pd.Series, everyone_votes: bool = False,
                     weight_col: str | None = None) -> float:
    return national_from_cantons(canton_yes_shares(answers, everyone_votes, weight_col), weights)


def bootstrap_national(answers: pd.DataFrame, weights: pd.Series, n_boot: int = 2000, seed: int = 0,
                       everyone_votes: bool = False, weight_col: str | None = None) -> tuple[float, float]:
    """95 percent percentile interval. Personas are resampled with replacement within each
    canton (the sampling was stratified by canton). Covers sampling noise only."""
    rng = np.random.default_rng(seed)
    a = answers[answers["choice"].isin(["yes", "no"])]
    if not everyone_votes:
        a = a[a["votes"].astype(bool)]
    by_canton = {kt: (_yes_value(g).to_numpy(dtype=float),
                      g[weight_col].to_numpy(dtype=float) if weight_col else np.ones(len(g)))
                 for kt, g in a.groupby("canton")}
    missing = set(weights.index) - set(by_canton)
    if missing:
        raise ValueError(f"no voting personas in cantons: {sorted(missing)}")
    w = weights / weights.sum()
    draws = np.zeros(n_boot)
    for kt, (y, pw) in by_canton.items():
        idx = rng.integers(0, len(y), size=(n_boot, len(y)))
        if weight_col:
            draws += w[kt] * 100.0 * (y[idx] * pw[idx]).sum(axis=1) / pw[idx].sum(axis=1)
        else:
            draws += w[kt] * 100.0 * y[idx].mean(axis=1)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return float(lo), float(hi)


def poll_yes_share(yes_pct: float, no_pct: float) -> float:
    """Fixed conversion rule: yes / (yes + no), in percent."""
    if yes_pct + no_pct <= 0:
        raise ValueError("yes_pct + no_pct must be positive")
    return 100.0 * yes_pct / (yes_pct + no_pct)
