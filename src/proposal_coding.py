"""What would a yes do? A language model codes each proposal from its title (research candidate).

Run: uv run python -m src.proposal_coding            code every vote since 1990 (cached, about USD 0.05)
     uv run python -m src.proposal_coding --show 665  print the prompt for one vote, no API call

The model reads only the official German title, the Swissvotes keyword and the type of vote. It
has no tools. Answers are cached in outputs/research/proposal_coding.jsonl, so a second run costs
nothing. The cost is logged in outputs/cost_log.csv.

Known weakness (docs/decisions.md, 25 November): the model knows how almost every past vote
ended, and a title says little, so the coding can carry hindsight. A gain on votes before the
knowledge cutoff of June 2026 is suspect.
"""
from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from src.silicon import _record, load_config, log_cost

RAW = Path("data/raw/swissvotes/swissvotes_dataset.csv")
CACHE = Path("outputs/research/proposal_coding.jsonl")
MODEL = "claude-haiku-5-5"
LEGAL_TEXT = {"1": "mandatory referendum (a proposal of Parliament that needs the voters and the cantons)",
              "2": "optional referendum (a law of Parliament, challenged by a signature collection)",
              "3": "popular initiative (a change of the Constitution proposed by citizens)",
              "4": "counter-proposal of Parliament to a popular initiative"}
PROPERTIES = {
    "gives_money": "A yes gives most voters, or a large group such as pensioners, families or tenants, more money or a new entitlement.",
    "costs_money": "A yes makes most voters pay more: higher taxes, fees, premiums or prices, or working longer.",
    "cuts_benefit": "A yes reduces or removes a benefit or entitlement that people have today.",
    "restricts_behaviour": "A yes bans or restricts something individuals or firms may do today.",
    "international": "1 if a yes ties Switzerland closer to other countries or international bodies, -1 if it moves away from them, 0 otherwise.",
    "tougher_on_migration_or_security": "A yes makes rules on immigration, asylum, policing or defence stricter or stronger.",
    "environmental_regulation": "A yes adds environmental, climate, animal or landscape protection.",
    "size_of_change": "0 for a small or technical change, 1 for a clear change, 2 for a fundamental change of the system.",
}
SCHEMA = {
    "type": "object",
    "properties": {k: {"type": "integer", "description": v} for k, v in PROPERTIES.items()},
    "required": list(PROPERTIES),
    "additionalProperties": False,
}
SYSTEM = ("You code Swiss federal ballot proposals for a research dataset. You describe what a proposal would do "
          "if it were accepted. You never judge whether it is a good idea or whether it will pass or has passed, "
          "and you do not use any knowledge of how the vote ended. Use 1 for yes and 0 for no unless a property "
          "says otherwise. If the title does not let you tell, answer 0.")


def proposals() -> pd.DataFrame:
    r = pd.read_csv(RAW, sep=";", encoding="utf-8-sig", dtype=str)
    r["date"] = pd.to_datetime(r["datum"], dayfirst=True)
    r = r[(r["date"] >= "1990-01-01") & r["rechtsform"].isin(LEGAL_TEXT)]
    return r[["anr", "date", "titel_off_d", "stichwort", "rechtsform"]].reset_index(drop=True)


def prompt(row: pd.Series) -> str:
    keyword = row["stichwort"] if isinstance(row["stichwort"], str) and row["stichwort"] not in (".", "") else "none"
    lines = "\n".join(f"- {k}: {v}" for k, v in PROPERTIES.items())
    return (f"Official title (German): {row['titel_off_d']}\nKeyword: {keyword}\nType of vote: {LEGAL_TEXT[row['rechtsform']]}\n\n"
            f"Code what a YES to this proposal would do:\n{lines}")


def params(row: pd.Series) -> dict:
    return {"model": MODEL, "max_tokens": 200, "thinking": {"type": "disabled"},
            "output_config": {"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
            "system": SYSTEM, "messages": [{"role": "user", "content": prompt(row)}]}


def load() -> pd.DataFrame:
    """The cached coding, one row per vote."""
    rows = []
    for line in CACHE.open():
        rec = json.loads(line)
        rows.append({"anr": rec["anr"], **json.loads(rec["raw"])})
    return pd.DataFrame(rows).drop_duplicates("anr")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--show")
    a = ap.parse_args()
    props = proposals()
    if a.show:
        print(SYSTEM + "\n\n" + prompt(props[props["anr"] == a.show].iloc[0]))
        return
    import anthropic

    CACHE.parent.mkdir(parents=True, exist_ok=True)
    done = {json.loads(line)["anr"] for line in CACHE.open()} if CACHE.exists() else set()
    todo = props[~props["anr"].isin(done)]
    print(f"{len(todo)} proposals to code, {len(done)} cached")
    if len(todo):
        client = anthropic.Anthropic()
        def one(row: pd.Series) -> dict:
            msg = client.messages.create(**params(row))
            return _record(f"code_{row['anr']}", {"anr": row["anr"]}, msg)
        with ThreadPoolExecutor(6) as pool:
            records = list(pool.map(one, [r for _, r in todo.iterrows()]))
        bad = [r["anr"] for r in records if r["stop_reason"] != "end_turn"]
        with CACHE.open("a") as f:
            for rec in records:
                if rec["stop_reason"] == "end_turn":
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        if bad:
            print("not coded (rerun to retry):", bad)
        log_cost("proposal_coding", "research: code proposal properties from titles", MODEL, False, records, load_config())
    c = load()
    print(len(c), "proposals coded")
    print(c.drop(columns="anr").mean().round(2).to_string())


if __name__ == "__main__":
    main()
