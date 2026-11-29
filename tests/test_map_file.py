"""The map file must hold exactly the 26 cantons the predictions use, each with a drawable shape."""
import json
from pathlib import Path

from src.data import CANTONS


def test_map_file_has_a_shape_for_every_canton():
    m = json.loads(Path("web/data/cantons_map.json").read_text())
    assert set(m["cantons"]) == set(CANTONS) and len(CANTONS) == 26
    for key, shape in m["cantons"].items():
        assert shape["d"].startswith("M") and shape["d"].endswith("Z"), key
        assert 0 <= shape["x"] <= m["width"] and 0 <= shape["y"] <= m["height"], key
    frozen = json.loads(Path("predictions/frozen_2026-11-27.json").read_text())
    for proposal in frozen["proposals"].values():
        assert set(proposal["silicon"]["cantons"]) == set(m["cantons"])
