"""Class poll: the predicted yes share per age, region and leaning cell.

Run: uv run python -m src.class_lookup

Reads the answers of the official silicon run as exported for the persona explorer
(web/data/personas/, written by src.export_web from personas_final_v4.csv and
outputs/responses/final_v4_sonnet.jsonl) and writes web/data/class_lookup.json in the format of
docs/frontend.md. No model is called. Each value is the plain mean of the stated yes probability
of the simulated voters in the cell, in percent. The class is not a sample of Swiss voters; the
table illustrates the method and measures nothing.

Mapping, decided by Simone on 29 November 2026 (docs/decisions.md):
  left    SP, Greens, PdA            centre  Die Mitte, GLP, EVP
  right   FDP, SVP, EDU, Lega, MCG, LPS
  none    ("rather not say") all simulated voters of that age and region, whatever their party
  abroad  all language regions together, for that age and leaning
A cell with fewer than MIN_N simulated voters takes the mean over all ages for the same region
and leaning, and if that is still too thin, over all ages and regions for the leaning.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

SRC = Path("web/data/personas")
OUT = Path("web/data/class_lookup.json")
AGES = ("18-29", "30-44", "45-64", "65+")
REGIONS = ("german", "french", "italian", "abroad")
LEANINGS = ("left", "centre", "right", "none")
LEANING = {"sps": "left", "gps": "left", "pda": "left", "mitte": "centre", "glp": "centre", "evp": "centre",
           "fdp": "right", "svp": "right", "edu": "right", "lega": "right", "mcg": "right", "lps": "right"}
REGION = {"German": "german", "French": "french", "Italian": "italian"}
MIN_N = 10


def cell_values(personas: pd.DataFrame, yes: pd.Series) -> tuple[dict[str, float], dict[str, str]]:
    """The 64 cell values for one proposal and, per cell, how it was built.

    Args:
        personas: One row per simulated voter with age_band, language_region and party.
        yes: Stated yes probability in percent, same index as personas.

    Returns:
        (values by "age|region|leaning", basis by the same key: "cell n=..", "all ages n=.." or
        "all ages and regions n=..").

    Raises:
        ValueError: If a cell stays empty after both fallbacks.
    """
    d = pd.DataFrame({"age": personas["age_band"], "region": personas["language_region"].map(REGION),
                      "leaning": personas["party"].map(LEANING), "yes": yes}).dropna(subset=["yes"])
    values, basis = {}, {}
    for age in AGES:
        for region in REGIONS:
            for leaning in LEANINGS:
                in_region = pd.Series(True, index=d.index) if region == "abroad" else d["region"] == region
                in_leaning = pd.Series(True, index=d.index) if leaning == "none" else d["leaning"] == leaning
                steps = (("cell", (d["age"] == age) & in_region & in_leaning), ("all ages", in_region & in_leaning),
                         ("all ages and regions", in_leaning))
                for name, mask in steps:
                    if mask.sum() >= MIN_N:
                        break
                else:
                    raise ValueError(f"no simulated voters for {age}|{region}|{leaning}")
                key = f"{age}|{region}|{leaning}"
                values[key] = round(float(d.loc[mask, "yes"].mean()), 1)
                basis[key] = f"{name} n={int(mask.sum())}"
    return values, basis


def main() -> None:
    meta = json.loads((SRC / "personas.json").read_text())
    personas = pd.DataFrame(meta["personas"], columns=meta["fields"])
    proposals, basis = {}, {}
    for p in meta["proposals"]:
        answers = json.loads((SRC / p["file"]).read_text())
        yes = pd.Series(answers["yes_probability"], index=personas.index, dtype="float")
        proposals[p["id"]], basis = cell_values(personas, yes)
    wide = sorted(k for k, v in basis.items() if not v.startswith("cell"))
    out = {"source": (f"Mean stated yes probability of the simulated voters of the official run ({meta['personas_file']}, "
                      f"{meta['responses_file']}) per cell, built by src/class_lookup.py. Left: SP, Greens, PdA. Centre: Die Mitte, "
                      "GLP, EVP. Right: FDP, SVP, EDU, Lega, MCG, LPS. 'none' is every simulated voter of that age and region, "
                      f"'abroad' is all language regions together. Cells with fewer than {MIN_N} simulated voters use a wider mean."),
           "cells_with_wider_mean": {k: basis[k] for k in wide},
           "proposals": proposals}
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {OUT}: {len(proposals)} proposals x {len(basis)} cells, {len(wide)} cells with a wider mean")
    for k in wide:
        print(f"  {k}: {basis[k]}")
    t = pd.DataFrame(proposals)
    print(t.describe().loc[["min", "mean", "max"]].round(1).to_string())


if __name__ == "__main__":
    main()
