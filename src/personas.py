"""Generate simulated voters (personas) from canton demographics.

Run: uv run python -m src.personas --n 3000 --out data/processed/personas_final.csv

Population: Swiss citizens aged 18+ living in Switzerland (2025).
Joint within a canton: age band, sex, urban type, language region (from municipality data).
Independent within a canton: party preference (National Council election 2023) and
education (distribution of the BFS major region). See docs/limitations.md.

Attitudes (prompt v4): --base <v2 file> --add-attitudes matches every persona to a real Swiss
respondent of the European Social Survey with the same party (src.ess).

Party attachment (docs/decisions.md): in each canton 47 percent of personas are close to their
party, 38 percent lean only a little towards it and get a second party they have also agreed
with, 15 percent have no party (Selects 2019, voters). This draw uses its own random stream, so
all other attributes are the same as without it. It can also be applied to an existing persona
file: --base data/processed/personas_backtest.csv
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from src.aggregate import canton_weights
from src.data import CANTONS, MAJOR_REGION

P = Path("data/processed")

CANTON_NAME = {
    "zh": "Zurich", "be": "Bern", "lu": "Lucerne", "ur": "Uri", "sz": "Schwyz", "ow": "Obwalden",
    "nw": "Nidwalden", "gl": "Glarus", "zg": "Zug", "fr": "Fribourg", "so": "Solothurn",
    "bs": "Basel-Stadt", "bl": "Basel-Landschaft", "sh": "Schaffhausen",
    "ar": "Appenzell Ausserrhoden", "ai": "Appenzell Innerrhoden", "sg": "St. Gallen",
    "gr": "Graubünden", "ag": "Aargau", "tg": "Thurgau", "ti": "Ticino", "vd": "Vaud",
    "vs": "Valais", "ne": "Neuchâtel", "ge": "Geneva", "ju": "Jura",
}
BASE_COLUMNS = ["persona_id", "canton", "age_band", "sex", "urban", "language_region", "education", "party"]
PERSONA_COLUMNS = BASE_COLUMNS + ["attachment", "second_party"]


def allocate(weights: pd.Series, n: int, floor: int) -> pd.Series:
    """Personas per canton: `floor` each, the rest proportional to the canton weight
    (largest remainder method). Sums exactly to n."""
    if n < floor * len(weights):
        raise ValueError("n is smaller than floor times the number of cantons")
    rest = n - floor * len(weights)
    exact = weights / weights.sum() * rest
    base = np.floor(exact).astype(int)
    order = (exact - base).sort_values(ascending=False).index
    base.loc[order[: rest - base.sum()]] += 1
    return base + floor


# Party attachment of voters, Selects 2019 post-election survey (FORS Guide No. 12, pages 14-15):
# close to a party, a little closer to one party than the others, no party.
ATTACHMENT_SHARES = {"close": 0.47, "lean": 0.38, "none": 0.15}


def fixed_counts(k: int, shares: dict[str, float]) -> dict[str, int]:
    """Split k personas into groups by share, rounded so that the counts sum to k
    (largest remainder method)."""
    exact = {g: k * s / sum(shares.values()) for g, s in shares.items()}
    counts = {g: int(np.floor(x)) for g, x in exact.items()}
    by_remainder = sorted(shares, key=lambda g: exact[g] - counts[g], reverse=True)
    for g in by_remainder[: k - sum(counts.values())]:
        counts[g] += 1
    return counts


def draw_second_party(party: str, strength: pd.Series, agreement: dict[tuple[str, str], float],
                      rng: np.random.Generator) -> str:
    """Draw a second party for a persona who leans only a little towards `party`.

    The chance of each other party is its strength in the canton times how often it made the
    same recommendation as `party` (2011 to 2024).

    Args:
        party: The persona's own party.
        strength: Party strength in percent in the persona's canton, indexed by party code.
        agreement: Percent of votes with the same recommendation, keyed by (party, other).
        rng: Random stream of the attachment draw.

    Returns:
        A party code, or "" if no other party has both strength and agreement data
        (for example small parties without recommendations).
    """
    candidates = strength.drop([party, "other"], errors="ignore")
    candidates = candidates[candidates > 0]
    weights = np.array([candidates[c] * agreement.get((party, c), 0.0) for c in candidates.index])
    if weights.sum() == 0:
        return ""
    return str(rng.choice(candidates.index.to_numpy(), p=weights / weights.sum()))


def assign_attachment(personas: pd.DataFrame, strength: pd.DataFrame, agreement: pd.DataFrame,
                      seed: int, shares: dict[str, float] = ATTACHMENT_SHARES) -> pd.DataFrame:
    """Give every persona a party attachment: close, lean (with a second party) or none.

    In each canton the number of personas per attachment is fixed by `shares`; which personas
    get which is random. Personas with "none" lose their party. The draw uses its own random
    stream, so age, sex, region, education and the remaining parties stay unchanged.

    Args:
        personas: One row per persona with columns canton and party.
        strength: Party strength of one election with columns canton, party, strength.
        agreement: Rows party, other, agreement (percent), from party_agreement.csv.
        seed: Seed of the random stream for this draw.
        shares: Share of each attachment, keys close, lean and none.

    Returns:
        A copy of personas with party ("none" for no party), attachment and second_party
        ("" unless the attachment is lean and a second party could be drawn).
    """
    agree = {(r.party, r.other): r.agreement for r in agreement.itertuples()}
    out = personas.copy()
    out["attachment"] = "close"
    out["second_party"] = ""
    rng = np.random.default_rng([seed, 1])
    for kt in sorted(out["canton"].unique()):
        rows = rng.permutation(out.index[out["canton"] == kt].to_numpy())
        n = fixed_counts(len(rows), shares)
        none_rows, lean_rows = rows[: n["none"]], rows[n["none"]: n["none"] + n["lean"]]
        out.loc[none_rows, "party"] = "none"
        out.loc[none_rows, "attachment"] = "none"
        out.loc[lean_rows, "attachment"] = "lean"
        kt_strength = strength[strength["canton"] == kt].set_index("party")["strength"]
        for r in lean_rows:
            out.at[r, "second_party"] = draw_second_party(out.at[r, "party"], kt_strength, agree, rng)
    return out


# Attitudes (prompt v4): each persona gets the answers of one real Swiss ESS respondent with the same
# party, from the same major region where possible. Parties with fewer than MIN_PARTY respondents use
# the party they most often agreed with (data/processed/party_agreement.csv); LPS, CSP and SD have no
# agreement data and are mapped by judgement (docs/decisions.md).
MIN_PARTY = 20
MIN_CELL = 10
POOL_PARTY = {"evp": "sps", "pda": "sps", "edu": "svp", "lega": "svp", "mcg": "svp", "sd": "svp",
              "lps": "fdp", "ucsp": "mitte"}
REGION_OF = {kt: r for r, kts in MAJOR_REGION.items() for kt in kts}


def respondent_pool(party: str, region: str, ess: pd.DataFrame) -> tuple[pd.DataFrame, str]:
    """The ESS respondents a persona can be matched to, and how they were chosen.

    Args:
        party: The persona's party code, or "none".
        region: The persona's BFS major region.
        ess: Swiss respondents with columns party, major_region, weight (src.ess).

    Returns:
        The candidate respondents and a label: "party and region", "party", or the same with
        "via <party>" when a small party uses another party's respondents, or "any party".

    Raises:
        ValueError: If a small party has no mapping in POOL_PARTY.
    """
    if party == "other":
        return ess[ess["party"] != "none"], "any party"
    pool_party, via = party, ""
    if (ess["party"] == party).sum() < MIN_PARTY:
        if party not in POOL_PARTY:
            raise ValueError(f"party {party!r} has fewer than {MIN_PARTY} respondents and no fallback")
        pool_party, via = POOL_PARTY[party], f" via {POOL_PARTY[party]}"
    same_party = ess[ess["party"] == pool_party]
    cell = same_party[same_party["major_region"] == region]
    if len(cell) >= MIN_CELL:
        return cell, "party and region" + via
    return same_party, "party" + via


def assign_attitudes(personas: pd.DataFrame, ess: pd.DataFrame, seed: int) -> pd.DataFrame:
    """Match every persona to one ESS respondent, drawn with the survey weights.

    Only the respondent's id is stored (ess_idno); the answers are joined from
    data/processed/ess_ch.csv when the prompt is built, so the persona file holds no survey data.
    The draw uses its own random stream; all other columns stay unchanged.

    Args:
        personas: One row per persona with columns canton and party.
        ess: Swiss respondents (src.ess.load_ess_ch).
        seed: Seed of the random stream for this draw.

    Returns:
        A copy of personas with ess_idno and ess_match (how the respondent pool was chosen).
    """
    rng = np.random.default_rng([seed, 2])
    out = personas.copy()
    ids, how = [], []
    for party, kt in zip(out["party"], out["canton"]):
        pool, label = respondent_pool(party, REGION_OF[kt], ess)
        w = pool["weight"].to_numpy()
        ids.append(int(rng.choice(pool["ess_idno"].to_numpy(), p=w / w.sum())))
        how.append(label)
    out["ess_idno"] = ids
    out["ess_match"] = how
    return out


def load_attachment_inputs(election_year: int = 2023) -> tuple[pd.DataFrame, pd.DataFrame]:
    ps = pd.read_csv(P / "party_strength.csv")
    return ps[ps["year"] == election_year], pd.read_csv(P / "party_agreement.csv")


def generate(n: int, floor: int = 50, seed: int = 20261129, election_year: int = 2023,
             weights_before: str = "2026-11-29", attachment: bool = True) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    cells = pd.read_csv(P / "persona_cells.csv")
    ps = pd.read_csv(P / "party_strength.csv")
    ps = ps[ps["year"] == election_year]
    edu = pd.read_csv(P / "education_region.csv")
    region_of = {kt: r for r, kts in MAJOR_REGION.items() for kt in kts}
    weights = canton_weights(pd.read_csv(P / "vote_canton.csv", dtype={"anr": str}), before=weights_before)
    alloc = allocate(weights.reindex(CANTONS), n, floor)

    rows = []
    for kt in CANTONS:
        k = int(alloc[kt])
        c = cells[cells["canton"] == kt]
        pick = rng.choice(len(c), size=k, p=(c["n"] / c["n"].sum()).to_numpy())
        p = ps[(ps["canton"] == kt) & (ps["strength"] > 0)]
        parties = rng.choice(p["party"].to_numpy(), size=k, p=(p["strength"] / p["strength"].sum()).to_numpy())
        e = edu[edu["major_region"] == region_of[kt]]
        educ = rng.choice(e["education"].to_numpy(), size=k, p=e["share"].to_numpy())
        for j in range(k):
            cell = c.iloc[pick[j]]
            rows.append({"canton": kt, "age_band": cell["age_band"], "sex": cell["sex"],
                         "urban": cell["urban"], "language_region": cell["language_region"],
                         "education": educ[j], "party": parties[j]})
    df = pd.DataFrame(rows)
    df.insert(0, "persona_id", [f"p{i:05d}" for i in range(len(df))])
    if not attachment:
        return df[BASE_COLUMNS]
    df = assign_attachment(df, *load_attachment_inputs(election_year), seed)
    return df[PERSONA_COLUMNS]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, help="number of personas to generate (not with --base)")
    ap.add_argument("--base", help="existing persona file: only add the attachment draw to it")
    ap.add_argument("--no-attachment", action="store_true", help="old behaviour: every persona has a party")
    ap.add_argument("--add-attitudes", action="store_true",
                    help="with --base: only match each persona to an ESS respondent (prompt v4)")
    ap.add_argument("--floor", type=int, default=50)
    ap.add_argument("--seed", type=int, default=20261129)
    ap.add_argument("--election-year", type=int, default=2023)
    ap.add_argument("--weights-before", default="2026-11-29")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.base and a.add_attitudes:
        from src.ess import load_ess_ch

        df = assign_attitudes(pd.read_csv(a.base, keep_default_na=False), load_ess_ch(), a.seed)
    elif a.base:
        if a.no_attachment:
            ap.error("--base only adds the attachment draw; with --no-attachment it would be a copy")
        df = assign_attachment(pd.read_csv(a.base), *load_attachment_inputs(a.election_year), a.seed)
    elif a.n:
        df = generate(a.n, a.floor, a.seed, a.election_year, a.weights_before, not a.no_attachment)
    else:
        ap.error("give --n or --base")
    df.to_csv(a.out, index=False)
    print(f"{len(df)} personas -> {a.out}")
    print(df["canton"].value_counts().sort_values().head(3).to_dict(), df["party"].value_counts(normalize=True).round(3).head(6).to_dict())
    if "attachment" in df:
        print(df["attachment"].value_counts(normalize=True).round(3).to_dict())
    if "ess_match" in df:
        print(df["ess_match"].value_counts().to_dict())


if __name__ == "__main__":
    main()
