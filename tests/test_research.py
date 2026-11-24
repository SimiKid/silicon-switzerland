"""Leak checks for the research features: a feature may only use data from before the vote."""
import numpy as np
import pandas as pd

from src import research


def test_economic_features_use_only_months_before_the_vote(monkeypatch):
    months = pd.period_range("2019-01", "2020-12", freq="M")
    smi = pd.Series(np.arange(100.0, 100.0 + len(months)), index=months)
    job = pd.Series(np.linspace(2.0, 4.3, len(months)), index=months)
    monkeypatch.setattr(research, "smi_month_end", lambda: smi)
    monkeypatch.setattr(research, "jobless_rate", lambda: job)
    f = research.date_features(pd.Series(pd.to_datetime(["2020-09-27"]))).iloc[0]
    # vote in September 2020: SMI of end of August against end of August 2019 and end of May 2020
    assert np.isclose(f["smi_r12"], 100 * (smi["2020-08"] / smi["2019-08"] - 1))
    assert np.isclose(f["smi_r3"], 100 * (smi["2020-08"] / smi["2020-05"] - 1))
    # jobless rate of July 2020 (two months back) and its change since July 2019
    assert np.isclose(f["jobless"], job["2020-07"])
    assert np.isclose(f["jobless_d12"], job["2020-07"] - job["2019-07"])
    # changing every later month must not change the features
    smi2, job2 = smi.copy(), job.copy()
    smi2["2020-09":] = 9999.0
    job2["2020-08":] = 99.0
    monkeypatch.setattr(research, "smi_month_end", lambda: smi2)
    monkeypatch.setattr(research, "jobless_rate", lambda: job2)
    g = research.date_features(pd.Series(pd.to_datetime(["2020-09-27"]))).iloc[0]
    assert np.allclose(f[["smi_r12", "smi_r3", "jobless", "jobless_d12"]].astype(float),
                       g[["smi_r12", "smi_r3", "jobless", "jobless_d12"]].astype(float))


def test_relative_media_coverage_uses_only_earlier_votes_of_the_same_period():
    v = pd.DataFrame({
        "date": pd.to_datetime(["2019-02-10", "2019-05-19", "2019-05-19", "2020-02-09", "2020-09-27", "2020-11-29",
                                "2017-09-24"]),
        "media_n": [100.0, 200.0, 300.0, 400.0, 250.0, 1000.0, 5000.0],
    }).sort_values("date").reset_index(drop=True)
    rel = research.media_relative(v)
    by_n = dict(zip(v["media_n"], rel))
    # fewer than four earlier votes in the period: missing
    assert all(np.isnan(by_n[n]) for n in (100.0, 200.0, 300.0, 400.0, 5000.0))
    # fifth vote of the period: median of the four earlier ones (100, 200, 300, 400) is 250
    assert np.isclose(by_n[250.0], 1.0)
    # sixth: median of 100, 200, 300, 400, 250 is 250; the 2017 vote of another period is ignored
    assert np.isclose(by_n[1000.0], 4.0)
