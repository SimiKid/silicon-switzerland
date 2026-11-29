"""The method page shows numbers from the output files; they must be the right ones."""
import json
import re
from pathlib import Path

import pandas as pd

from src import export_web


def test_method_numbers_match_the_output_files():
    m = export_web.build_method()
    bt = pd.read_csv("outputs/poll_backtest.csv")
    assert m["backtest"]["all"]["n"] == 9 and len(m["backtest"]["votes"]) == 9
    assert m["backtest"]["all"]["silicon"] == round(bt["silicon_err"].abs().mean(), 2)
    assert m["backtest"]["all"]["poll"] == round(bt["poll_err"].abs().mean(), 2)
    sel = json.loads(Path("outputs/statmodel_selection.json").read_text())
    assert m["model"]["test"]["error"] == round(sel["test_2018_2026"]["model"]["mae"], 2)
    yes = pd.read_csv("outputs/research/yes_candidates.csv").set_index("candidate")
    smi = next(i for i in m["ideas"] if i["key"] == "smi_r12")
    assert smi["gain_2005_2017"] == round(yes.at["smi_r12", "sel_gain"], 2)
    assert m["facts"]["ideas_tested"] == len(m["ideas"]) == 39
    ev = pd.read_csv("outputs/evaluation_summary.csv").set_index("forecast")
    shown = {f["key"]: f for f in m["evaluation"]["forecasts"]}
    assert shown["silicon"]["miss"] == round(ev.at["silicon", "mean_abs_error"], 2)
    assert shown["poll"]["outcomes_right"] == int(ev.at["poll", "outcomes_right"])
    floor = pd.read_csv("outputs/research/coalition_floor.csv").iloc[0]
    assert m["floor"]["spread"] == round(floor["mean_distance_from_own_pattern_mean_with_hindsight"], 2)


def test_method_text_has_a_label_for_every_idea_and_no_unknown_placeholder():
    m = export_web.build_method()
    known = {"frozen_at", "personas", "ideas_tested", "cost", "n_all", "model_hit", "model_error_test", "poll_bias", "smi_corr",
             "turnout_without", "turnout_with", "turnout_dates", "turnout_forecast", "turnout_lo", "turnout_hi",
             "n_props", "sil_miss", "model_miss", "poll_miss", "sil_right", "sil_inside", "model_inside", "haiku_miss", "old_sil", "old_model",
             "cut_sil", "floor_spread", "floor_votes", "floor_corr", "pm_n", "pm_without", "pm_with", "pm_corrected", "turnout_real"}
    for lang in ("en", "de"):
        text = json.loads(Path(f"web/i18n/method.{lang}.json").read_text())
        assert {i["key"] for i in m["ideas"]} <= set(text["ideas"])
        assert {f["key"] for f in m["evaluation"]["forecasts"]} <= set(text["forecasts"])
        assert {r["key"] for r in m["floor"]["patterns"]} <= set(text["patterns"])
        used = set(re.findall(r"\{(\w+)\}", json.dumps(text["sections"], ensure_ascii=False)))
        assert used <= known, used - known
