"""Class poll lookup table: cells, the wider mean for thin cells, and the committed file."""
import importlib.util
import json
from pathlib import Path

import pandas as pd
import pytest

from src.class_lookup import AGES, LEANINGS, MIN_N, OUT, REGIONS, cell_values


def people(n, age, region, party, yes):
    return pd.DataFrame({"age_band": age, "language_region": region, "party": party, "yes": [yes] * n})


def test_cells_and_wider_mean():
    d = pd.concat([people(MIN_N, a, r, p, y) for a in AGES for r, p, y in
                   (("German", "sps", 80.0), ("German", "mitte", 50.0), ("German", "svp", 20.0), ("French", "sps", 60.0),
                    ("French", "glp", 40.0), ("French", "fdp", 30.0), ("German", "none", 10.0))]
                  + [people(3, "18-29", "Italian", "sps", 90.0), people(MIN_N, "65+", "Italian", "sps", 70.0),
                     people(MIN_N, "65+", "Italian", "mitte", 55.0), people(MIN_N, "65+", "Italian", "svp", 25.0)],
                  ignore_index=True)
    values, basis = cell_values(d, d["yes"])
    assert len(values) == len(AGES) * len(REGIONS) * len(LEANINGS) == 64
    assert values["18-29|german|left"] == 80.0 and basis["18-29|german|left"] == f"cell n={MIN_N}"
    # three young Italian-speaking left voters are too few: all ages of that region and leaning
    assert basis["18-29|italian|left"] == f"all ages n={MIN_N + 3}"
    assert values["18-29|italian|left"] == round((3 * 90 + MIN_N * 70) / (MIN_N + 3), 1)
    # "none" takes every simulated voter of the age and region, including those without a party
    assert values["30-44|german|none"] == round((80 + 50 + 20 + 10) / 4, 1)
    # "abroad" takes all regions for the age and leaning
    assert values["30-44|abroad|left"] == round((80 + 60) / 2, 1)


def test_an_empty_leaning_is_an_error():
    d = people(MIN_N, "18-29", "German", "sps", 50.0)
    with pytest.raises(ValueError):
        cell_values(d, d["yes"])


def test_committed_table_is_accepted_by_the_poll_api():
    spec = importlib.util.spec_from_file_location("poll_server", Path("api/server.py"))
    server = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(server)
    ids = tuple(p["id"] for p in json.loads(Path("web/data/proposals.json").read_text())["proposals"])
    status, tables = server.load_lookup(OUT, ids)
    assert status == "ok" and set(tables) == set(ids)
