"""Post hoc checks (December 2026): which voters the simulated sample missed, and what it said.

Run: uv run python -m src.posthoc_groups

Checks on the official run (final_v4_sonnet, 3000 personas, official weights) after the vote of
29 November 2026. The real values come from the LeeWas post-vote survey
(data/raw/leewas/real_swiss_voting_data.csv, see docs/data_sources.md). Writes

  outputs/posthoc_groups.csv            yes share per group (sex, age, education, settlement,
                                        party, left-right): simulated voters and LeeWas
  outputs/posthoc_group_gaps.csv        difference between two groups (women minus men, ...):
                                        simulated voters and LeeWas
  outputs/posthoc_reasons.csv           share of persona reasons that name a theme, AHV financing
                                        and fireworks initiative (keyword search)
  outputs/posthoc_norecs_bootstrap.csv  95 percent interval of the shifts in src.posthoc_norecs
                                        (personas resampled within canton)
  outputs/posthoc_age_mix.csv           age mix: Swiss citizens 18+ (BFS 2025, persona_cells.csv),
                                        the 3000 personas, and the personas weighted by turnout
  outputs/posthoc_sg_voter_age.csv      age mix of people who actually voted in 8 municipalities of
                                        St. Gallen (27 September 2026), a proxy for real voters

Needs data/processed/ess_ch.csv for the left-right scale. That file stays local
(docs/data_sources.md); only group shares of the simulated answers are written.

Post hoc: interpretation only, never part of the frozen predictions. LeeWas is a survey with its
own error (2 to 17 points for a group in this file, larger for small groups), and four proposals
are a very small sample.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from src.aggregate import canton_weights, silicon_national
from src.posthoc_norecs import PERSONAS as PERSONAS_NORECS
from src.posthoc_norecs import RUNS, voting_answers

LEEWAS = Path("data/raw/leewas/real_swiss_voting_data.csv")
PERSONAS = Path("data/processed/personas_final_v4.csv")
ESS = Path("data/processed/ess_ch.csv")
RESPONSES = Path("outputs/responses/final_v4_sonnet.jsonl")
OFFICIAL_RUN = "final_v4_sonnet"
VOTE_DATE = "2026-11-29"
OUT = Path("outputs")

# Proxy for the age of people who actually voted: open data of the canton of St. Gallen, the last
# vote before 29 November with data. National data on who voted comes weeks after a vote.
SG_TURNOUT = Path("data/raw/sg/stimmbeteiligung-nach-alter-und-geschlecht-9-gemeinden-des-kantons-stgallen.csv")
SG_DATE = "2026-09-27"
# St. Gallen age class -> wider band that both sources can show. "unbekannt" (unknown) is dropped.
SG_BANDS = {"18-24": "18-44", "25-34": "18-44", "35-44": "18-44", "45-54": "45-64", "55-64": "45-64",
            "65-74": "65+", "75+": "65+"}
PERSONA_TO_SG_BAND = {"18-29": "18-44", "30-44": "18-44", "45-64": "45-64", "65+": "65+"}

# Proposal number in the LeeWas file for each Swissvotes number.
ANR_TO_LEEWAS = {"690": "1", "691": "2", "692": "3", "693": "4"}

# Persona group -> LeeWas categories in it. Where two LeeWas categories fall into one persona
# group, the real value is their plain average (LeeWas gives no group sizes). The age bands do
# not match exactly: the personas use 18-29, LeeWas 18-34, and so on.
GROUPS: dict[str, dict[str, list[str]]] = {
    "sex": {"female": ["Frauen"], "male": ["Männer"]},
    "age_band": {"18-29": ["18-34"], "30-44": ["35-49"], "45-64": ["50-64"], "65+": ["ab 65"]},
    "education": {"compulsory": ["Obligatorische Schule"],
                  "upper_secondary": ["Berufslehre, Handelsdiplom",
                                      "Diplommittelschule, Gymnasium, Fach- oder Berufsmatur, Lehrerseminar"],
                  "tertiary": ["Höhere Fach- oder Berufsausbildung, höhere Fachschule", "Uni/Fachhochschule"]},
    "urban": {"urban": ["Stadt"], "intermediate": ["Agglo"], "rural": ["Land"]},
    "party": {"sps": ["SP"], "gps": ["GPS"], "glp": ["GLP"], "mitte": ["Mitte"], "fdp": ["FDP"], "svp": ["SVP"]},
    "lr_group": {"left (0-3)": ["1", "2", "3"], "centre-left (4-5)": ["4", "5"],
                 "centre-right (6-7)": ["6", "7"], "right (8-10)": ["8", "9", "10"]},
}
LEEWAS_BREAKDOWN = {"sex": "sex", "age_band": "age", "education": "education", "urban": "settlement_type",
                    "party": "party", "lr_group": "left_right"}

# (label, dimension, group A, group B): the gap is yes share of A minus yes share of B.
GAP_PAIRS = [
    ("women minus men", "sex", "female", "male"),
    ("youngest minus oldest", "age_band", "18-29", "65+"),
    ("tertiary minus compulsory school", "education", "tertiary", "compulsory"),
    ("urban minus rural", "urban", "urban", "rural"),
    ("SP minus SVP", "party", "sps", "svp"),
    ("left minus right", "lr_group", "left (0-3)", "right (8-10)"),
]

# Keyword themes in the persona reasons (English, case-insensitive). A reason can name several.
THEMES: dict[str, dict[str, str]] = {
    "690": {
        "13th pension decided, must be paid": r"13th|thirteenth|13\. ?AHV",
        "secure or stable OASI": r"stable|secure|financ|deficit|debt|sustainab",
        "food and medicines exempt": r"food|medicine",
        "burden on consumers or low incomes": r"burden|regressive|poor|low.income|cost of living|prices|consumer|squeez",
        "structural reform first": r"structural|reform|retirement age",
        "save elsewhere or cut spending": r"\bsav(?:e|es|ing|ings)\b|spending cut|cut spending|\bcuts\b",
        "names Federal Council, Parliament or party": r"federal council|parliament|my party|recommend",
    },
    "691": {
        "tradition or celebration": r"tradition|1 august|national day|new year|celebrat|custom",
        "animals": r"animal|pet|dog|wildlife|livestock",
        "environment or pollution": r"environment|pollut|\bair\b|nature|fine dust|particulate|waste",
        "noise": r"noise|noisy|bang|loud",
        "too far, ban or freedom": r"too far|\bban\b|banning|freedom|nanny|prohibit|overreach",
        "already regulated, cantons decide": r"already|canton|municipal|local rules|regulated",
        "names Federal Council, Parliament or party": r"federal council|parliament|my party|recommend",
    },
}


def lr_group(v: float) -> str | None:
    """Put an ESS left-right value (0 to 10) into one of four bins.

    LeeWas uses a scale from 1 to 10, so the bins match only approximately.
    """
    if pd.isna(v):
        return None
    if v <= 3:
        return "left (0-3)"
    if v <= 5:
        return "centre-left (4-5)"
    if v <= 7:
        return "centre-right (6-7)"
    return "right (8-10)"


def persona_weights(g: pd.DataFrame, weights: pd.Series) -> pd.Series:
    """Weight of each persona, so that a weighted mean gives the official national figure.

    Each canton gets its share of valid votes; inside a canton, personas count in proportion to
    their turnout propensity. This is the weighting of src.aggregate.silicon_national, written
    per persona so that it can be summed over any group.

    Args:
        g: Answers of the voting personas for one proposal, with columns canton and propensity.
        weights: Share of valid votes per canton, summing to 1.

    Returns:
        One weight per row of g. The weights sum to the share of cantons present (1 if all are).
    """
    p = g["propensity"].astype(float)
    return g["canton"].map(weights) * p / p.groupby(g["canton"]).transform("sum")


def load_leewas_yes(path: Path = LEEWAS) -> pd.DataFrame:
    """The yes rows ("Ja") of the LeeWas file, with value as a float."""
    df = pd.read_csv(path, encoding="utf-8-sig", dtype=str, keep_default_na=False)
    df = df[df["response"] == "Ja"].copy()
    df["value"] = df["value"].astype(float)
    return df


def group_table(answers: pd.DataFrame, leewas: pd.DataFrame, weights: pd.Series) -> pd.DataFrame:
    """Yes share per group for each proposal: simulated voters next to LeeWas.

    Args:
        answers: Voting answers of the official run with p_yes, propensity and one column per
            dimension in GROUPS.
        leewas: Yes rows of the LeeWas file (load_leewas_yes).
        weights: Share of valid votes per canton.

    Returns:
        One row per proposal and group: n personas, the group's share of the simulated voters,
        simulated yes share, LeeWas yes share, and the national figures.

    Raises:
        ValueError: If a LeeWas category of GROUPS is missing for a proposal.
    """
    rows = []
    for anr, g in answers.groupby("anr"):
        g = g.copy()
        g["W"] = persona_weights(g, weights)
        g["y"] = g["p_yes"].astype(float)
        national = 100 * (g["W"] * g["y"]).sum() / g["W"].sum()
        lw = leewas[leewas["proposal_no"] == ANR_TO_LEEWAS[anr]]
        real_national = float(lw.loc[lw["breakdown"] == "national", "value"].iloc[0])
        for dim, groups in GROUPS.items():
            for group, cats in groups.items():
                b = g[g[dim] == group]
                vals = lw.loc[(lw["breakdown"] == LEEWAS_BREAKDOWN[dim]) & lw["category"].isin(cats), "value"]
                if len(vals) != len(cats):
                    raise ValueError(f"LeeWas rows missing for {anr} {dim} {group}")
                rows.append({"anr": anr, "dim": dim, "group": group, "n_personas": len(b),
                             "silicon_voter_share": 100 * b["W"].sum() / g["W"].sum(),
                             "silicon_yes": 100 * (b["W"] * b["y"]).sum() / b["W"].sum(),
                             "leewas_yes": vals.mean(), "silicon_national": national,
                             "real_national": real_national})
    out = pd.DataFrame(rows)
    out["difference"] = out["silicon_yes"] - out["leewas_yes"]
    return out


def group_gaps(groups: pd.DataFrame) -> pd.DataFrame:
    """Gap between two groups (GAP_PAIRS), per proposal and as the mean of the absolute gaps.

    Args:
        groups: Output of group_table.

    Returns:
        One row per pair and proposal, plus one row per pair with anr "mean |gap|".
    """
    idx = groups.set_index(["anr", "dim", "group"])
    rows = []
    for label, dim, a, b in GAP_PAIRS:
        for anr in sorted(groups["anr"].unique()):
            rows.append({"pair": label, "anr": anr,
                         "silicon_gap": idx.loc[(anr, dim, a), "silicon_yes"] - idx.loc[(anr, dim, b), "silicon_yes"],
                         "leewas_gap": idx.loc[(anr, dim, a), "leewas_yes"] - idx.loc[(anr, dim, b), "leewas_yes"]})
    out = pd.DataFrame(rows)
    mean = (out.assign(silicon_gap=out["silicon_gap"].abs(), leewas_gap=out["leewas_gap"].abs())
            .groupby("pair", sort=False)[["silicon_gap", "leewas_gap"]].mean().reset_index())
    mean["anr"] = "mean |gap|"
    return pd.concat([out, mean[out.columns]], ignore_index=True)


def theme_shares(reasons: pd.DataFrame, themes: dict[str, dict[str, str]]) -> pd.DataFrame:
    """Share of reasons that match each theme, for all answers and for each side.

    Args:
        reasons: Columns anr, p (yes probability 0 to 100) and reason.
        themes: Per proposal, theme name -> regular expression (case-insensitive).

    Returns:
        One row per proposal and theme: percent of all reasons, of the yes side (p >= 50) and
        of the no side (p < 50) that match.
    """
    rows = []
    for anr, th in themes.items():
        g = reasons[reasons["anr"] == anr]
        yes = g["p"] >= 50
        for name, pattern in th.items():
            hit = g["reason"].str.contains(pattern, flags=re.IGNORECASE, regex=True)
            rows.append({"anr": anr, "theme": name, "n": len(g), "all": 100 * hit.mean(),
                         "yes_side": 100 * hit[yes].mean() if yes.any() else np.nan,
                         "no_side": 100 * hit[~yes].mean() if (~yes).any() else np.nan})
    return pd.DataFrame(rows)


def load_reasons(path: Path = RESPONSES, anrs: tuple[str, ...] = ("690", "691")) -> pd.DataFrame:
    """Yes probability and reason of every answer of the official run for the given proposals."""
    rows = []
    with path.open() as f:
        for line in f:
            r = json.loads(line)
            if r["anr"] in anrs:
                a = json.loads(r["raw"])
                rows.append({"anr": r["anr"], "persona_id": r["persona_id"],
                             "p": float(a["yes_probability"]), "reason": a["reason"]})
    return pd.DataFrame(rows)


def bootstrap_shifts(answers: dict[str, pd.DataFrame], weights: pd.Series, n_boot: int = 2000,
                     seed: int = 0) -> pd.DataFrame:
    """95 percent interval of the change in the national yes share between post hoc runs.

    The same personas answered in every run, so each draw resamples personas within each canton
    once and applies the draw to all runs (a paired bootstrap). This covers which personas were
    drawn, not the chance in the model's answers.

    Args:
        answers: Run name -> voting answers (src.posthoc_norecs.voting_answers), with the keys
            with_recs, no_recs and no_recs_neutral.
        weights: Share of valid votes per canton.
        n_boot: Number of draws.
        seed: Seed of the random generator.

    Returns:
        One row per proposal and comparison: mean shift and its 2.5 and 97.5 percentiles.
    """
    rng = np.random.default_rng(seed)
    comparisons = [("no_recs", "with_recs"), ("no_recs_neutral", "with_recs"), ("no_recs_neutral", "no_recs")]
    rows = []
    for anr in sorted(answers["with_recs"]["anr"].unique()):
        wide = answers["with_recs"].loc[answers["with_recs"]["anr"] == anr,
                                        ["persona_id", "canton", "propensity", "p_yes"]]
        wide = wide.rename(columns={"p_yes": "with_recs"})
        for name in ["no_recs", "no_recs_neutral"]:
            other = answers[name].loc[answers[name]["anr"] == anr, ["persona_id", "p_yes"]]
            wide = wide.merge(other.rename(columns={"p_yes": name}), on="persona_id", validate="one_to_one")
        draws = {name: np.zeros(n_boot) for name in RUNS}
        for canton, g in wide.groupby("canton"):
            idx = rng.integers(0, len(g), size=(n_boot, len(g)))
            pw = g["propensity"].to_numpy(dtype=float)[idx]
            for name in RUNS:
                y = g[name].to_numpy(dtype=float)[idx]
                draws[name] += weights[canton] * 100 * (y * pw).sum(axis=1) / pw.sum(axis=1)
        for new, old in comparisons:
            d = draws[new] - draws[old]
            lo, hi = np.percentile(d, [2.5, 97.5])
            rows.append({"anr": anr, "comparison": f"{new} minus {old}", "shift": d.mean(), "lo": lo, "hi": hi})
    return pd.DataFrame(rows)


def age_mix(cells: pd.DataFrame, personas: pd.DataFrame, answers: pd.DataFrame, weights: pd.Series,
            anr: str) -> pd.DataFrame:
    """Share of each age band: electorate, personas, and personas weighted as voters.

    Args:
        cells: data/processed/persona_cells.csv, Swiss citizens 18+ per cell (column n), from BFS.
        personas: All personas of the run, voters and non-voters.
        answers: Voting answers of the official run with age_band, canton and propensity.
        weights: Share of valid votes per canton.
        anr: The proposal whose voting personas give the weighted share. The persona shares do
            not depend on it.

    Returns:
        One row per age band, shares in percent.
    """
    g = answers[answers["anr"] == anr].copy()
    g["W"] = persona_weights(g, weights)
    out = pd.DataFrame({
        "electorate_bfs": 100 * cells.groupby("age_band")["n"].sum() / cells["n"].sum(),
        "personas": 100 * personas["age_band"].value_counts(normalize=True),
        "personas_turnout_weighted": 100 * g.groupby("age_band")["W"].sum() / g["W"].sum(),
    })
    return out.rename_axis("age_band").reset_index()


def sg_voter_age_mix(sg: pd.DataFrame, date: str = SG_DATE) -> pd.DataFrame:
    """Age mix of the people who voted, and turnout per age band, in the St. Gallen data.

    Args:
        sg: The St. Gallen file: one row per vote date, municipality, age class and sex, with the
            counts teilgenommen (voted) and nicht_teilgenommen (did not vote).
        date: The vote date to use.

    Returns:
        One row per band of SG_BANDS: people who voted, people eligible, share of all voters with
        a known age, and turnout, both in percent.
    """
    d = sg[(sg["datum"] == date) & sg["altersklassen"].isin(SG_BANDS)].copy()
    d["band"] = d["altersklassen"].map(SG_BANDS)
    out = d.groupby("band")[["teilgenommen", "nicht_teilgenommen"]].sum()
    out["eligible"] = out["teilgenommen"] + out["nicht_teilgenommen"]
    out["voter_share"] = 100 * out["teilgenommen"] / out["teilgenommen"].sum()
    out["turnout"] = 100 * out["teilgenommen"] / out["eligible"]
    out = out.rename(columns={"teilgenommen": "voted"}).drop(columns="nicht_teilgenommen")
    return out.rename_axis("band").reset_index()


def main() -> None:
    weights =canton_weights(pd.read_csv("data/processed/vote_canton.csv", dtype={"anr": str}), before=VOTE_DATE)

    personas = pd.read_csv(PERSONAS, keep_default_na=False)
    ess = pd.read_csv(ESS)[["ess_idno", "lrscale"]]
    personas["ess_idno"] = pd.to_numeric(personas["ess_idno"], errors="coerce")
    personas = personas.merge(ess, on="ess_idno", how="left", validate="many_to_one")
    personas["lr_group"] = personas["lrscale"].map(lr_group)
    answers = voting_answers(OFFICIAL_RUN, personas)
    answers = answers[answers["anr"].isin(ANR_TO_LEEWAS)]
    for anr, g in answers.groupby("anr"):  # same weighting as the official pipeline
        check = silicon_national(g, weights, weight_col="propensity")
        mine = 100 * (persona_weights(g, weights) * g["p_yes"].astype(float)).sum()
        if abs(check - mine) > 1e-9:
            raise ValueError(f"weights differ from the pipeline for {anr}: {mine} vs {check}")

    groups = group_table(answers, load_leewas_yes(), weights)
    gaps = group_gaps(groups)
    reasons = theme_shares(load_reasons(), THEMES)
    ages = age_mix(pd.read_csv("data/processed/persona_cells.csv"), personas, answers, weights, "691")
    sg = sg_voter_age_mix(pd.read_csv(SG_TURNOUT, sep=";", encoding="utf-8-sig"))
    wide = ages.assign(band=ages["age_band"].map(PERSONA_TO_SG_BAND)).groupby("band")["personas_turnout_weighted"].sum()
    sg["personas_turnout_weighted"] = sg["band"].map(wide)
    sub = pd.read_csv(PERSONAS_NORECS, keep_default_na=False)
    boot = bootstrap_shifts({name: voting_answers(run, sub) for name, run in RUNS.items()}, weights)

    for df, name in [(groups, "posthoc_groups"), (gaps, "posthoc_group_gaps"), (reasons, "posthoc_reasons"),
                     (boot, "posthoc_norecs_bootstrap"), (ages, "posthoc_age_mix"), (sg, "posthoc_sg_voter_age")]:
        df.round(2).to_csv(OUT / f"{name}.csv", index=False)

    pd.set_option("display.width", 200)
    print(gaps[gaps["anr"] == "mean |gap|"].round(1).to_string(index=False))
    print(reasons.round(0).to_string(index=False))
    print(boot.round(1).to_string(index=False))
    print(ages.round(1).to_string(index=False))
    print(sg.round(1).to_string(index=False))


if __name__ == "__main__":
    main()
