"""Generate simulated voters (personas) from canton demographics.

Run: uv run python -m src.personas --n 3000 --out data/processed/personas_final.csv

Population: Swiss citizens aged 18+ living in Switzerland (2025).
Joint within a canton: age band, sex, urban type, language region (from municipality data).
Independent within a canton: party preference (National Council election 2023) and
education (distribution of the BFS major region). See docs/limitations.md.

No party: in each canton a fixed share of personas equal to the 2023 non-turnout of the
National Council election gets party "none" (docs/decisions.md). This draw uses its own random stream,
so all other attributes are the same as without it. It can also be applied to an existing
persona file: --base data/processed/personas_backtest.csv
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
PERSONA_COLUMNS = ["persona_id", "canton", "age_band", "sex", "urban", "language_region", "education", "party"]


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


def assign_no_party(personas: pd.DataFrame, turnout: pd.Series, seed: int) -> pd.DataFrame:
    """Set the party of some personas to "none": in each canton, the share 100 minus turnout.

    The number per canton is fixed (rounded to the nearest persona); which personas get
    "none" is random. A fixed number avoids extra sampling noise in small cantons. The draw
    uses its own random stream, so the other columns stay unchanged.

    Args:
        personas: One row per persona with columns canton and party.
        turnout: Turnout in percent per canton code.
        seed: Seed of the random stream for this draw.

    Returns:
        A copy of personas in which some parties are "none".

    Raises:
        ValueError: If a persona's canton has no turnout value.
    """
    missing = set(personas["canton"]) - set(turnout.dropna().index)
    if missing:
        raise ValueError(f"no turnout for cantons: {sorted(missing)}")
    out = personas.copy()
    rng = np.random.default_rng([seed, 1])
    for kt in sorted(out["canton"].unique()):
        rows = out.index[out["canton"] == kt].to_numpy()
        n_none = int(np.floor(len(rows) * (100.0 - turnout[kt]) / 100.0 + 0.5))
        out.loc[rng.choice(rows, size=n_none, replace=False), "party"] = "none"
    return out


def load_turnout(election_year: int = 2023) -> pd.Series:
    t = pd.read_csv(P / "turnout.csv")
    return t[t["year"] == election_year].set_index("canton")["turnout"]


def generate(n: int, floor: int = 50, seed: int = 20261129, election_year: int = 2023,
             weights_before: str = "2026-11-29", no_party: bool = True) -> pd.DataFrame:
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
    if no_party:
        df = assign_no_party(df, load_turnout(election_year), seed)
    return df[PERSONA_COLUMNS]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, help="number of personas to generate (not with --base)")
    ap.add_argument("--base", help="existing persona file: only add the no-party draw to it")
    ap.add_argument("--everyone-has-party", action="store_true", help="old behaviour, no 'none' party")
    ap.add_argument("--floor", type=int, default=50)
    ap.add_argument("--seed", type=int, default=20261129)
    ap.add_argument("--election-year", type=int, default=2023)
    ap.add_argument("--weights-before", default="2026-11-29")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.base:
        if a.everyone_has_party:
            ap.error("--base only adds the no-party draw; --everyone-has-party makes it a copy")
        df = assign_no_party(pd.read_csv(a.base), load_turnout(a.election_year), a.seed)
    elif a.n:
        df = generate(a.n, a.floor, a.seed, a.election_year, a.weights_before, not a.everyone_has_party)
    else:
        ap.error("give --n or --base")
    df.to_csv(a.out, index=False)
    print(f"{len(df)} personas -> {a.out}")
    print(df["canton"].value_counts().sort_values().head(3).to_dict(), df["party"].value_counts(normalize=True).round(3).head(6).to_dict())


if __name__ == "__main__":
    main()
