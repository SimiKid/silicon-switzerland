"""Swiss respondents of the European Social Survey (ESS), round 11, for the persona attitudes of
prompt v4.

Run: uv run python -m src.ess

Reads data/raw/ess/ESS11e04_2/ESS11e04_2.csv and writes data/processed/ess_ch.csv: Swiss citizens
aged 18 or older, one row per respondent, with party closeness, BFS major region, survey weight and
the attitude answers used in the prompt. Neither file is in git (docs/data_sources.md): every
teammate downloads the ESS file and runs this module.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

RAW_FILE = Path("data/raw/ess/ESS11e04_2/ESS11e04_2.csv")
OUT = Path("data/processed/ess_ch.csv")

# prtclhch, "Which party feel closer to, Switzerland" (codebook ESS11 edition 4.2), to our party codes.
# 11 small leftist parties, 15 Pirate Party and 16 Other become "other".
ESS_PARTY = {1: "svp", 2: "sps", 3: "fdp", 4: "gps", 5: "mitte", 6: "glp", 7: "evp", 8: "edu", 9: "lega",
             10: "pda", 11: "other", 12: "ucsp", 13: "lps", 14: "mcg", 15: "other", 16: "other"}
# ESS region codes are the NUTS-2 regions, which are the BFS major regions (src.data.MAJOR_REGION).
ESS_REGION = {"CH01": "Région lémanique", "CH02": "Espace Mittelland", "CH03": "Suisse du Nord-Ouest",
              "CH04": "Zurich", "CH05": "Suisse orientale", "CH06": "Suisse centrale", "CH07": "Tessin"}
# Attitude questions and their valid range; codes outside the range (77, 88, 99) are missing answers.
ATTITUDES = {"lrscale": (0, 10), "euftf": (0, 10), "imwbcnt": (0, 10), "trstprl": (0, 10),
             "gincdif": (1, 5), "wrclmch": (1, 5), "rlgdgr": (0, 10)}
# rlgdnach, "Religion or denomination belonging to at present, Switzerland".
RELIGION = {110: "Roman Catholic", 190: "Catholic", 191: "Christian Catholic",
            240: "a member of a free evangelical church", 280: "Protestant Reformed", 290: "Protestant",
            390: "Christian Orthodox", 400: "Christian", 500: "Jewish", 600: "Muslim", 710: "Buddhist",
            720: "Hindu", 790: "a member of an Eastern religion", 800: "a member of a non-Christian religion"}
COLUMNS = ["idno", "cntry", "ctzcntr", "agea", "clsprty", "prtclhch", "region", "pspwght", "rlgblg", "rlgdnach",
           *ATTITUDES]


def build_ess_ch(raw: pd.DataFrame) -> pd.DataFrame:
    """Swiss citizens aged 18+ with party, major region, weight and attitudes.

    Respondents who feel close to no party get party "none". Respondents who said they feel close
    to a party but did not say which (refusal, don't know) are left out, because they cannot be
    matched to a persona's party.

    Args:
        raw: The ESS integrated file, at least the columns in COLUMNS.

    Returns:
        One row per respondent: ess_idno, party, major_region, weight, the ATTITUDES columns
        (missing answers as NaN) and religion ("none", a label from RELIGION, or NaN).

    Raises:
        ValueError: If a Swiss region code is not one of the seven major regions.
    """
    d = raw[(raw["cntry"] == "CH") & (raw["ctzcntr"] == 1) & raw["agea"].between(18, 120)].copy()
    party = pd.Series(pd.NA, index=d.index, dtype="object")
    party[d["clsprty"] == 2] = "none"
    named = (d["clsprty"] == 1) & d["prtclhch"].isin(ESS_PARTY.keys())
    party[named] = d.loc[named, "prtclhch"].map(ESS_PARTY)
    d["party"] = party
    d = d[d["party"].notna()]
    d["major_region"] = d["region"].map(ESS_REGION)
    if d["major_region"].isna().any():
        raise ValueError(f"unknown Swiss region codes: {sorted(d.loc[d.major_region.isna(), 'region'].unique())}")
    for col, (lo, hi) in ATTITUDES.items():
        d[col] = d[col].where(d[col].between(lo, hi))
    religion = d["rlgdnach"].map(RELIGION)
    religion[d["rlgblg"] == 2] = "none"
    d["religion"] = religion
    out = d.rename(columns={"idno": "ess_idno", "pspwght": "weight"})
    return out[["ess_idno", "party", "major_region", "weight", *ATTITUDES, "religion"]].reset_index(drop=True)


def load_ess_ch() -> pd.DataFrame:
    if not OUT.exists():
        raise FileNotFoundError(f"{OUT} is missing: download the ESS file (docs/data_sources.md), "
                                "then run uv run python -m src.ess")
    return pd.read_csv(OUT)


def main() -> None:
    raw = pd.read_csv(RAW_FILE, usecols=lambda c: c in COLUMNS, low_memory=False)
    ess = build_ess_ch(raw)
    ess.to_csv(OUT, index=False)
    print(f"{len(ess)} Swiss respondents -> {OUT}")
    print(ess["party"].value_counts().to_dict())


if __name__ == "__main__":
    main()
