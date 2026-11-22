"""Swiss respondents of the European Social Survey (ESS), round 11, for the persona attitudes of
prompt v4.

Run: uv run python -m src.ess

Reads data/raw/ess/ESS11e04_2/ESS11e04_2.csv and writes, for Swiss citizens aged 18 or older:
  data/processed/ess_ch.csv               one row per respondent: party closeness, BFS major region,
                                          survey weight and the attitude answers used in the prompt
  data/processed/turnout_propensity.csv   chance of voting by age band and education (12 cells),
                                          used to weight persona answers by turnout
None of these files is in git (docs/data_sources.md): every teammate downloads the ESS file and
runs this module.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

RAW_FILE = Path("data/raw/ess/ESS11e04_2/ESS11e04_2.csv")
OUT = Path("data/processed/ess_ch.csv")
TURNOUT_OUT = Path("data/processed/turnout_propensity.csv")
AGE_BANDS = [(18, 29, "18-29"), (30, 44, "30-44"), (45, 64, "45-64"), (65, 120, "65+")]
# eisced (ES-ISCED) to the three persona education levels: I-II compulsory, III upper secondary,
# IV-V tertiary (advanced vocational counts as tertiary, as in the BFS education table).
EDUCATION = {1: "compulsory", 2: "compulsory", 3: "upper_secondary", 4: "upper_secondary",
             5: "tertiary", 6: "tertiary", 7: "tertiary"}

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
           "vote", "eisced", *ATTITUDES]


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


def build_turnout_propensity(raw: pd.DataFrame) -> pd.DataFrame:
    """Chance of voting by age band and education, Swiss citizens aged 18+.

    From the ESS question "Did you vote in the last national election?" (vote: 1 yes, 2 no;
    3 not eligible and missing answers are left out). A logistic regression with age band and
    education as categories, weighted with pspwght, gives one chance per cell. People over-report
    voting (about 69 percent say yes against a real turnout of about 47 percent), so only the
    differences between the cells are used, as relative weights.

    Args:
        raw: The ESS integrated file, at least the columns in COLUMNS.

    Returns:
        12 rows: age_band, education, propensity (0 to 1), n (respondents in the cell).
    """
    from sklearn.linear_model import LogisticRegression

    d = raw[(raw["cntry"] == "CH") & (raw["ctzcntr"] == 1) & raw["agea"].between(18, 120)
            & raw["vote"].isin([1, 2]) & raw["eisced"].isin(EDUCATION.keys())].copy()
    d["age_band"] = pd.cut(d["agea"], [lo - 1 for lo, _, _ in AGE_BANDS] + [AGE_BANDS[-1][1]],
                           labels=[b for _, _, b in AGE_BANDS]).astype(str)
    d["education"] = d["eisced"].map(EDUCATION)
    x = pd.get_dummies(d[["age_band", "education"]], drop_first=True, dtype=float)
    model = LogisticRegression(penalty=None, max_iter=1000)
    model.fit(x, (d["vote"] == 1).astype(int), sample_weight=d["pspwght"])
    cells = pd.DataFrame([(b, e) for _, _, b in AGE_BANDS for e in ["compulsory", "upper_secondary", "tertiary"]],
                         columns=["age_band", "education"])
    xc = pd.get_dummies(cells, drop_first=True, dtype=float).reindex(columns=x.columns, fill_value=0.0)
    cells["propensity"] = model.predict_proba(xc)[:, 1]
    cells["n"] = cells.merge(d.groupby(["age_band", "education"]).size().rename("n").reset_index(),
                             how="left", on=["age_band", "education"])["n"].fillna(0).astype(int)
    return cells


def load_turnout_propensity() -> pd.DataFrame:
    if not TURNOUT_OUT.exists():
        raise FileNotFoundError(f"{TURNOUT_OUT} is missing: run uv run python -m src.ess")
    return pd.read_csv(TURNOUT_OUT)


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
    turnout = build_turnout_propensity(raw)
    turnout.to_csv(TURNOUT_OUT, index=False)
    print(f"turnout propensity -> {TURNOUT_OUT}")
    print(turnout.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
