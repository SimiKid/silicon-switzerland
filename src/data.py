"""Build the processed tables from the raw downloads.

Run: uv run python -m src.data

Outputs in data/processed/:
  votes.csv            one row per federal vote: date, legal form, policy area, recommendations
  vote_canton.csv      one row per vote and canton: yes share, valid votes, camp strengths
  party_strength.csv   canton party strength per National Council election (Swissvotes party codes)
  turnout.csv          canton turnout per National Council election, in percent
  party_agreement.csv  how often two parties made the same recommendation (2011 to 2024)
  persona_cells.csv    Swiss citizens 18+ (2025) per canton x age band x sex x urban type x language region
  canton_features.csv  canton shares derived from persona_cells
  education_region.csv education of Swiss citizens 15+ (2025) per BFS major region

Column meanings of the Swissvotes file follow docs/data_sources.md (taken from the codebook).
"""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

RAW = Path("data/raw")
OUT = Path("data/processed")

CANTONS = ["zh", "be", "lu", "ur", "sz", "ow", "nw", "gl", "zg", "fr", "so", "bs", "bl",
           "sh", "ar", "ai", "sg", "gr", "ag", "tg", "ti", "vd", "vs", "ne", "ge", "ju"]

# BFS canton names (party strength table) -> canton code
BFS_CANTON = {
    "Zürich": "zh", "Bern / Berne": "be", "Luzern": "lu", "Uri": "ur", "Schwyz": "sz",
    "Obwalden": "ow", "Nidwalden": "nw", "Glarus": "gl", "Zug": "zg",
    "Fribourg / Freiburg": "fr", "Solothurn": "so", "Basel-Stadt": "bs",
    "Basel-Landschaft": "bl", "Schaffhausen": "sh", "Appenzell Ausserrhoden": "ar",
    "Appenzell Innerrhoden": "ai", "St. Gallen": "sg",
    "Graubünden / Grigioni / Grischun": "gr", "Aargau": "ag", "Thurgau": "tg",
    "Ticino": "ti", "Vaud": "vd", "Valais / Wallis": "vs", "Neuchâtel": "ne",
    "Genève": "ge", "Jura": "ju",
}

# BFS party label -> Swissvotes party code (suffix of the p- columns)
BFS_PARTY = {
    "FDP": "fdp", "Mitte": "mitte", "SP": "sps", "SVP": "svp", "LPS": "lps", "EVP": "evp",
    "CSP": "ucsp", "GLP": "glp", "PdA": "pda", "Grüne": "gps", "SD": "sd", "EDU": "edu",
    "Lega": "lega", "MCR": "mcg", "CVP": "cvp", "BDP": "bdp", "LdU": "ldu", "POCH": "poch",
    "Rep.": "rep", "FPS": "fps",
}

# BFS major regions (Grossregionen), French labels as in the education table
MAJOR_REGION = {
    "Région lémanique": ["vd", "vs", "ge"],
    "Espace Mittelland": ["be", "fr", "so", "ne", "ju"],
    "Suisse du Nord-Ouest": ["bs", "bl", "ag"],
    "Zurich": ["zh"],
    "Suisse orientale": ["gl", "sh", "ar", "ai", "sg", "gr", "tg"],
    "Suisse centrale": ["lu", "ur", "sz", "ow", "nw", "zg"],
    "Tessin": ["ti"],
}

CANTON_BY_ID = dict(zip(range(1, 27), CANTONS))  # BFS canton numbers 1 to 26

ELECTION_YEARS = [1971, 1975, 1979, 1983, 1987, 1991, 1995, 1999, 2003, 2007, 2011, 2015, 2019, 2023]

REC = {"1": "yes", "2": "no", "3": "none", "4": "blank", "5": "free"}
LEGAL_FORM = {"1": "mandatory_referendum", "2": "optional_referendum", "3": "popular_initiative",
              "4": "counter_proposal", "5": "tie_break"}
MAIN_PARTIES = ["svp", "sps", "fdp", "mitte", "cvp", "bdp", "gps", "glp", "evp", "edu", "pda",
                "lega", "mcg", "sd", "lps", "ldu", "poch", "rep", "fps", "ucsp"]


def _num(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s.replace(".", pd.NA), errors="coerce")


def load_swissvotes() -> pd.DataFrame:
    df = pd.read_csv(RAW / "swissvotes/swissvotes_dataset.csv", sep=";", encoding="utf-8-sig", dtype=str)
    df["date"] = pd.to_datetime(df["datum"], format="%d.%m.%Y")
    return df


def last_election_year(date: pd.Timestamp) -> int | None:
    """National Council elections take place in the second half of October."""
    years = [y for y in ELECTION_YEARS if (y < date.year) or (y == date.year and date.month >= 11)]
    return max(years) if years else None


def build_party_strength() -> pd.DataFrame:
    ps = pd.read_csv(RAW / "bfs/px-x-1702020000_104_parteistaerke_1971-2023.csv", encoding="latin1")
    ps.columns = ["canton_name", "year", "party_bfs", "strength"]
    ps = ps[ps["canton_name"] != "Schweiz"].copy()
    ps["canton"] = ps["canton_name"].map(BFS_CANTON)
    if ps["canton"].isna().any():
        raise ValueError(f"unmapped canton names: {ps.loc[ps.canton.isna(), 'canton_name'].unique()}")
    ps["party"] = ps["party_bfs"].map(BFS_PARTY)  # unmapped (PSA, Sep., Übrige) stay NaN -> "other"
    ps["party"] = ps["party"].fillna("other")
    # "..." marks parties that did not stand in the canton -> strength 0
    ps["strength"] = pd.to_numeric(ps["strength"], errors="coerce").fillna(0.0)
    ps = ps.groupby(["year", "canton", "party"], as_index=False)["strength"].sum()
    return ps


def build_turnout() -> pd.DataFrame:
    """Turnout in percent per canton and National Council election, 1971 to 2023."""
    t = pd.read_csv(RAW / "bfs/px-x-1702020000_101_wahlbeteiligung_1971-2023.csv", encoding="latin1")
    t.columns = ["canton_name", "year", "eligible", "voters", "turnout"]
    t = t[t["canton_name"] != "Schweiz"].copy()
    t["canton"] = t["canton_name"].map(BFS_CANTON)
    if t["canton"].isna().any():
        raise ValueError(f"unmapped canton names: {t.loc[t.canton.isna(), 'canton_name'].unique()}")
    # "..." marks elections without a ballot (silent election) or before Jura existed -> NaN
    for c in ["eligible", "voters", "turnout"]:
        t[c] = pd.to_numeric(t[c], errors="coerce")
    t[["eligible", "voters"]] = t[["eligible", "voters"]].astype("Int64")
    latest = t[t["year"] == t["year"].max()]
    if len(latest) != 26 or latest["turnout"].isna().any():
        raise ValueError("turnout of the latest election is missing for some cantons")
    if not t["turnout"].dropna().between(0, 100).all():
        raise ValueError("turnout outside 0 to 100 percent")
    return t[["year", "canton", "eligible", "voters", "turnout"]].sort_values(["year", "canton"])


def build_votes(sv: pd.DataFrame) -> pd.DataFrame:
    v = pd.DataFrame({
        "anr": sv["anr"],
        "date": sv["date"],
        "title_de": sv["titel_kurz_d"],
        "title_en": sv["titel_kurz_e"],
        "legal_form": sv["rechtsform"].map(LEGAL_FORM),
        "policy_area": _num(sv["d1e1"]).astype("Int64"),
        "fc_pos": sv["br-pos"].map(REC),
        "parl_pos": sv["bv-pos"].map(REC),
        "nr_yes": _num(sv["nrja"]),
        "nr_no": _num(sv["nrnein"]),
        "sr_yes": _num(sv["srja"]),
        "sr_no": _num(sv["srnein"]),
        "yes_camp_national": _num(sv["ja-lager"]),
        "no_camp_national": _num(sv["nein-lager"]),
        "yes_national": _num(sv["volkja-proz"]),
        "accepted": _num(sv["annahme"]),
    })
    for p in MAIN_PARTIES:
        v[f"rec_{p}"] = sv[f"p-{p}"].map(REC)
    v["election_year"] = [last_election_year(d) for d in v["date"]]
    return v


AGREEMENT_PARTIES = ["svp", "sps", "fdp", "mitte", "gps", "glp", "evp", "edu", "pda", "lega", "mcg"]


def build_party_agreement(votes: pd.DataFrame, since: str = "2011-01-01", until: str = "2025-01-01",
                          min_votes: int = 10) -> pd.DataFrame:
    """Share of federal votes in which two parties made the same yes or no recommendation.

    Used to pick a persona's second party. The window ends before the backtest votes. Before
    the Centre existed (2021), the recommendation of the CVP stands in for it.

    Args:
        votes: One row per vote with columns date and rec_<party>.
        since: First vote date included.
        until: First vote date no longer included.
        min_votes: Pairs with fewer votes in which both parties said yes or no are left out.

    Returns:
        One row per ordered pair: party, other, n_votes, agreement (percent).
    """
    v = votes[(pd.to_datetime(votes["date"]) >= since) & (pd.to_datetime(votes["date"]) < until)].copy()
    v["rec_mitte"] = v["rec_mitte"].fillna(v["rec_cvp"])
    rows = []
    for a in AGREEMENT_PARTIES:
        for b in AGREEMENT_PARTIES:
            if a == b:
                continue
            both = v[f"rec_{a}"].isin(["yes", "no"]) & v[f"rec_{b}"].isin(["yes", "no"])
            if both.sum() < min_votes:
                continue
            same = (v.loc[both, f"rec_{a}"] == v.loc[both, f"rec_{b}"]).mean()
            rows.append({"party": a, "other": b, "n_votes": int(both.sum()), "agreement": round(100.0 * same, 1)})
    return pd.DataFrame(rows)


def build_vote_canton(sv: pd.DataFrame, votes: pd.DataFrame, ps: pd.DataFrame) -> pd.DataFrame:
    """One row per vote and canton with result and the canton strength of the yes and no camps."""
    strength = {(int(r.year), r.canton, r.party): r.strength for r in ps.itertuples()}
    dev_cols = [c for c in sv.columns if c.startswith("pdev-")]
    rows = []
    for i, vote in votes.iterrows():
        ey = vote["election_year"]
        # canton-specific deviations of party sections, e.g. pdev-sps_GE = 2
        dev: dict[tuple[str, str], str] = {}
        for c in dev_cols:
            val = sv.at[i, c]
            if isinstance(val, str) and val in REC:
                m = re.fullmatch(r"pdev-([a-z]+)_([A-Z]{2})", c)
                if m and m.group(2).lower() in CANTONS:
                    dev[(m.group(1), m.group(2).lower())] = REC[val]
        for kt in CANTONS:
            yes_camp = no_camp = float("nan")
            if pd.notna(ey):
                yes_camp = no_camp = 0.0
                for p in MAIN_PARTIES:
                    rec = dev.get((p, kt), vote[f"rec_{p}"])
                    s = strength.get((int(ey), kt, p), 0.0)
                    if rec == "yes":
                        yes_camp += s
                    elif rec == "no":
                        no_camp += s
            rows.append({
                "anr": vote["anr"], "date": vote["date"], "canton": kt,
                "yes_share": _num(pd.Series([sv.at[i, f"{kt}-japroz"]])).iloc[0],
                "valid_votes": _num(pd.Series([sv.at[i, f"{kt}-gultig"]])).iloc[0],
                "yes_camp_canton": yes_camp, "no_camp_canton": no_camp,
            })
    return pd.DataFrame(rows)


def bfs_canton_results() -> pd.DataFrame:
    """Canton results from the official BFS files: date, national yes share, canton, yes share, valid votes."""
    import json

    rows = []
    for path in sorted((RAW / "bfs").glob("sd-t-17-02-*-eidgAbstimmung.json")):
        j = json.loads(path.read_text())
        date = pd.to_datetime(j["abstimmtag"], format="%Y%m%d")
        for v in j["schweiz"]["vorlagen"]:
            nat = v["resultat"]["jaStimmenInProzent"]
            if nat is None:
                continue
            for k in v["kantone"]:
                rows.append({"date": date, "bfs_id": v["vorlagenId"], "yes_national_bfs": nat,
                             "canton": CANTON_BY_ID[int(k["geoLevelnummer"])],
                             "yes_share": k["resultat"]["jaStimmenInProzent"],
                             "valid_votes": k["resultat"]["gueltigeStimmen"]})
    return pd.DataFrame(rows)


def fill_from_bfs(vc: pd.DataFrame, votes: pd.DataFrame) -> pd.DataFrame:
    """Fill canton results that Swissvotes lacks (all votes after 3 March 2024).

    A BFS proposal is matched to a Swissvotes vote by date and number: the BFS vorlagenId is
    ten times the Swissvotes number (688 -> 6880, 682.1 -> 6821). The national yes shares of
    both sources are compared and differences above 0.02 points are written to
    data/processed/bfs_swissvotes_differences.csv.
    """
    bfs = bfs_canton_results()
    n_missing = vc[vc["yes_share"].isna()].groupby("anr").size()
    need = votes[votes["yes_national"].notna() & (votes["date"] >= "2024-06-01")
                 & votes["anr"].isin(n_missing[n_missing == 26].index)]
    vc = vc.set_index(["anr", "canton"])
    diffs = []
    for vote in need.itertuples():
        cand = bfs[(bfs["date"] == vote.date) & (bfs["bfs_id"] == round(float(vote.anr) * 10))]
        if len(cand) != 26:
            raise ValueError(f"vote {vote.anr} ({vote.date.date()}): {len(cand)} BFS canton rows")
        nat = cand["yes_national_bfs"].iloc[0]
        if abs(nat - vote.yes_national) > 0.02:
            diffs.append({"anr": vote.anr, "date": vote.date.date(), "swissvotes": vote.yes_national, "bfs": round(nat, 3)})
        for r in cand.itertuples():
            vc.loc[(vote.anr, r.canton), ["yes_share", "valid_votes"]] = [r.yes_share, r.valid_votes]
    pd.DataFrame(diffs, columns=["anr", "date", "swissvotes", "bfs"]).to_csv(OUT / "bfs_swissvotes_differences.csv", index=False)
    return vc.reset_index()


AGE_BANDS = [(18, 29, "18-29"), (30, 44, "30-44"), (45, 64, "45-64"), (65, 200, "65+")]
URBAN = {1: "urban", 2: "intermediate", 3: "rural"}
LANG = {1: "German", 2: "French", 3: "Italian", 4: "Romansh"}


def build_persona_cells() -> pd.DataFrame:
    pop = pd.read_csv(RAW / "bfs/px-x-0102010000_101_swiss_18plus_2025.csv", encoding="latin1")
    geo_col = pop.columns[1]
    pop["bfs"] = pop[geo_col].str.extract(r"\.{6}(\d{4})")[0].astype(int)
    pop["sex"] = pop["Geschlecht"].map({"Mann": "male", "Frau": "female"})
    age_cols = [c for c in pop.columns if re.match(r"\d+ Jahr", c)]
    long = pop.melt(id_vars=["bfs", "sex"], value_vars=age_cols, var_name="age", value_name="n")
    long["age"] = long["age"].str.extract(r"(\d+)")[0].astype(int)
    long["age_band"] = pd.cut(long["age"], bins=[17, 29, 44, 64, 200], labels=[b[2] for b in AGE_BANDS])

    lv = pd.read_csv(RAW / "bfs/gemeinde_levels_2025-12-31.csv")
    lv = lv[["BfsCode", "CantonId", "STALAN2020", "SPRGEB2020"]].rename(columns={"BfsCode": "bfs"})
    merged = long.merge(lv, on="bfs", how="left")
    missing = merged.loc[merged["CantonId"].isna(), ["bfs", "n"]]
    lost = missing["n"].sum() / merged["n"].sum()
    if lost > 0.0:
        ids = sorted(missing["bfs"].unique())
        raise ValueError(f"{len(ids)} municipalities without typology ({lost:.4%} of persons): {ids[:20]}")
    merged["canton"] = merged["CantonId"].astype(int).map(CANTON_BY_ID)
    merged["urban"] = merged["STALAN2020"].astype(int).map(URBAN)
    merged["language_region"] = merged["SPRGEB2020"].astype(int).map(LANG)
    cells = (merged.groupby(["canton", "age_band", "sex", "urban", "language_region"], observed=True)["n"]
             .sum().reset_index())
    return cells[cells["n"] > 0]


def build_canton_features(cells: pd.DataFrame) -> pd.DataFrame:
    tot = cells.groupby("canton")["n"].sum()
    out = pd.DataFrame({"swiss_adults": tot})
    for col, prefix in [("age_band", "age"), ("urban", "urb"), ("language_region", "lang")]:
        sh = cells.pivot_table(index="canton", columns=col, values="n", aggfunc="sum", observed=True).fillna(0)
        sh = sh.div(tot, axis=0)
        sh.columns = [f"{prefix}_{str(c).lower().replace('+', 'plus').replace('-', '_')}" for c in sh.columns]
        out = out.join(sh)
    out["female"] = cells[cells.sex == "female"].groupby("canton")["n"].sum() / tot
    return out.loc[CANTONS].reset_index()


def build_education() -> pd.DataFrame:
    """Education of Swiss citizens 15+ in 2025 by major region, three levels (thousands)."""
    import openpyxl

    wb = openpyxl.load_workbook(RAW / "bfs/grossregionen_bildungsstand_nationalitaet_36890552.xlsx", read_only=True)
    rows = [[c for c in r] for r in wb["Suisses-Annuel"].iter_rows(values_only=True)]
    header = next(r for r in rows if r and r[0] == "Total Suisses")
    col = header.index(2025)
    wanted = {"École obligatoire": "compulsory", "Degré secondaire II": "upper_secondary", "Degré tertiaire": "tertiary"}
    out, level, in_first_block = [], None, False
    for r in rows:
        label = r[0] if r else None
        if label == "Suisses de 15 ans et plus":
            in_first_block = True
            continue
        if not in_first_block or label is None:
            continue
        if isinstance(label, str) and label.startswith("Suisses de") and out:
            break  # next age block starts
        if label in wanted:
            level = wanted[label]
            continue
        if label in MAJOR_REGION and level is not None and r[col] is not None:
            out.append({"major_region": label, "education": level, "thousands": float(r[col])})
        elif label not in MAJOR_REGION and label != "Suisse":
            level = None  # a sub-level we do not use (e.g. "Formation professionnelle initiale")
    edu = pd.DataFrame(out).drop_duplicates(["major_region", "education"])
    if len(edu) != 21:
        raise ValueError(f"expected 7 regions x 3 levels, got {len(edu)} rows")
    edu["share"] = edu["thousands"] / edu.groupby("major_region")["thousands"].transform("sum")
    return edu


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    sv = load_swissvotes()
    ps = build_party_strength()
    turnout = build_turnout()
    votes = build_votes(sv)
    vc = fill_from_bfs(build_vote_canton(sv, votes, ps), votes)
    cells = build_persona_cells()
    feats = build_canton_features(cells)
    edu = build_education()
    ps.to_csv(OUT / "party_strength.csv", index=False)
    turnout.to_csv(OUT / "turnout.csv", index=False)
    build_party_agreement(votes).to_csv(OUT / "party_agreement.csv", index=False)
    votes.to_csv(OUT / "votes.csv", index=False)
    vc.to_csv(OUT / "vote_canton.csv", index=False)
    cells.to_csv(OUT / "persona_cells.csv", index=False)
    feats.to_csv(OUT / "canton_features.csv", index=False)
    edu.to_csv(OUT / "education_region.csv", index=False)
    print(f"votes {len(votes)}, vote_canton {len(vc)}, cells {len(cells)}, "
          f"Swiss adults {int(cells.n.sum()):,}, party rows {len(ps)}")


if __name__ == "__main__":
    main()
