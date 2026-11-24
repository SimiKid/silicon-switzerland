"""The model with poll must forecast a vote date from earlier vote dates only."""
import numpy as np
import pandas as pd

from src import poll_model


def test_poll_history_is_complete_and_adds_up():
    h = pd.read_csv(poll_model.POLLS, dtype={"anr": str})
    assert h["anr"].is_unique and len(h) == 57
    for w in ("w1", "w2"):
        total = h[f"{w}_yes_pct"] + h[f"{w}_no_pct"] + h[f"{w}_undecided_pct"]
        assert ((total - 100).abs() <= 1.5).all()
        assert np.allclose(h[f"{w}_yes_share"], 100 * h[f"{w}_yes_pct"] / (h[f"{w}_yes_pct"] + h[f"{w}_no_pct"]))
    # the second poll of 29 November equals the benchmark file used for the frozen predictions
    now = h.set_index("anr").loc[["690", "691", "692", "693"], "w2_yes_share"].round(2).tolist()
    assert now == [47.42, 64.29, 42.55, 51.58]


def test_forward_forecasts_do_not_use_later_results(monkeypatch):
    base = poll_model.forward()
    original = poll_model.frame()
    cut = base["vote_date"].sort_values().unique()[5]
    changed = original.copy()
    later = changed["vote_date"] >= cut
    changed.loc[later & changed["actual"].notna(), "actual"] = 50.0   # rewrite every result from the cut on
    monkeypatch.setattr(poll_model, "frame", lambda: changed)
    again = poll_model.forward()
    cols = ["P2 poll recalibrated", "P3 poll and trend", "P4 model with poll and trend"]
    a = base[base["vote_date"] <= cut].set_index("anr")[cols]
    b = again[again["vote_date"] <= cut].set_index("anr")[cols]
    assert len(a) > 5 and np.allclose(a, b.loc[a.index])
