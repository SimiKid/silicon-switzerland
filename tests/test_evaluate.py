"""The evaluation must score the frozen numbers against the official ones, proposal by proposal."""
import json
from pathlib import Path

import pandas as pd
import yaml

from src import evaluate


def test_outcome_needs_the_cantons_where_the_proposal_does():
    all_yes = {k: 60.0 for k in evaluate.CANTON_BY_ID.values()}
    few_yes = {k: (60.0 if k in ("zh", "be", "vd", "ge", "bs") else 40.0) for k in all_yes}
    assert evaluate.accepted(55.0, all_yes, True)
    assert not evaluate.accepted(55.0, few_yes, True)       # voters yes, cantons no
    assert evaluate.accepted(55.0, few_yes, False)          # this proposal needs only the voters
    assert not evaluate.accepted(49.9, all_yes, False)
    assert evaluate.accepted(55.0, None, True)              # a forecast without canton values is judged on the voters


def test_errors_are_forecast_minus_result():
    frozen = {"proposals": {"x": {"silicon": {"yes": 60.0, "lo": 50.0, "hi": 70.0, "cantons": None}, "model": {"yes": 40.0, "lo": 30.0, "hi": 44.0},
                                   "poll": {"yes": 47.0}, "combined": {"yes": 50.0}, "variants": {"silicon_haiku_v1": 55.0}}}}
    result = {"proposals": {"x": {"yes": 45.0, "accepted": False, "double_majority": False, "cantons": {}}}}
    ev = evaluate.evaluate(frozen, result).set_index("forecast")
    assert ev.at["silicon", "error"] == 15.0 and not ev.at["silicon", "outcome_right"] and not ev.at["silicon", "inside_range"]
    assert ev.at["model", "error"] == -5.0 and ev.at["model", "outcome_right"] and not ev.at["model", "inside_range"]
    assert ev.at["poll", "abs_error"] == 2.0 and ev.at["poll", "outcome_right"]
    s = evaluate.summarise(ev.reset_index()).set_index("forecast")
    assert s.at["poll", "mean_abs_error"] == 2.0 and s.index[0] == "poll"


def test_site_results_equal_the_official_file():
    web = json.loads(Path("web/data/results.json").read_text())
    raw = json.loads(Path(web["result_file"]).read_text())
    cfg = yaml.safe_load(Path("config/proposals.yaml").read_text())
    by_id = {v["vorlagenId"]: v for v in raw["schweiz"]["vorlagen"]}
    for p in cfg["proposals"]:
        v, shown = by_id[p["bfs_vorlagen_id"]], web["proposals"][p["id"]]
        assert shown["yes"] == round(v["resultat"]["jaStimmenInProzent"], 2)
        assert shown["accepted"] == v["vorlageAngenommen"]
        zh = next(k for k in v["kantone"] if int(k["geoLevelnummer"]) == 1)
        assert shown["cantons"]["zh"] == round(zh["resultat"]["jaStimmenInProzent"], 2) and len(shown["cantons"]) == 26
    ev = pd.read_csv("outputs/evaluation.csv")
    frozen = json.loads(Path("predictions/frozen_2026-11-27.json").read_text())
    row = ev[(ev["proposal"] == "ahv_vat") & (ev["forecast"] == "silicon")].iloc[0]
    assert row["yes"] == frozen["proposals"]["ahv_vat"]["silicon"]["yes"]
