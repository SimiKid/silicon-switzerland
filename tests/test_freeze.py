"""The frozen file must carry the numbers of the output files under the right proposal and canton."""
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import yaml

from src import freeze


def test_frozen_content_matches_the_output_files():
    content = freeze.build(datetime(2026, 11, 24, 12, 0, tzinfo=ZoneInfo("Europe/Zurich")))
    cfg = yaml.safe_load(freeze.INPUTS["proposals"].read_text())
    sil = pd.read_csv(freeze.INPUTS["silicon"], dtype={"anr": str}).set_index("anr")
    sil_kt = pd.read_csv(freeze.INPUTS["silicon_cantons"], dtype={"anr": str})
    mod = pd.read_csv(freeze.INPUTS["model"], dtype={"anr": str}).set_index("anr")
    polls = yaml.safe_load(freeze.INPUTS["poll"].read_text())["polls"]
    assert set(content["proposals"]) == {p["id"] for p in cfg["proposals"]} and len(cfg["proposals"]) == 4
    for p in cfg["proposals"]:
        anr, entry = str(p["swissvotes_anr"]), content["proposals"][p["id"]]
        assert entry["silicon"]["yes"] == round(sil.at[anr, "silicon"], 2)
        assert entry["model"]["yes"] == round(mod.at[anr, "national"], 2)
        assert entry["poll"]["yes"] == round(polls[p["id"]]["poll_yes_share"], 2)
        assert len(entry["silicon"]["cantons"]) == 26 and len(entry["model"]["cantons"]) == 26
        zh = sil_kt[(sil_kt["anr"] == anr) & (sil_kt["canton"] == "zh")]["silicon"].iloc[0]
        assert entry["silicon"]["cantons"]["zh"] == round(zh, 2)
        assert entry["model"]["cantons"]["ge"] == round(mod.at[anr, "kt_ge"], 2)
        assert entry["silicon"]["lo"] < entry["silicon"]["yes"] < entry["silicon"]["hi"]
        assert entry["model"]["lo"] < entry["model"]["lo80"] < entry["model"]["yes"] < entry["model"]["hi80"] < entry["model"]["hi"]
    assert set(content["inputs"]) == set(freeze.INPUTS)
    assert 0 < content["turnout"]["lo"] < content["turnout"]["forecast"] < content["turnout"]["hi"] < 100


def test_two_builds_from_the_same_outputs_freeze_the_same_predictions():
    zone = ZoneInfo("Europe/Zurich")
    a = freeze.build(datetime(2026, 11, 24, 12, 0, tzinfo=zone))
    b = freeze.build(datetime(2026, 11, 26, 9, 0, tzinfo=zone))
    assert freeze.predictions_only(a) == freeze.predictions_only(b) and a["frozen_at"] != b["frozen_at"]
