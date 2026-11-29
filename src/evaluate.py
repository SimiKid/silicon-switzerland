"""Evaluation: the frozen predictions against the official result of 29 November 2026.

Run: uv run python -m src.evaluate

Reads predictions/frozen_2026-11-27.json (never changed here) and the newest official result
file of the Federal Statistical Office in data/raw/bfs/result_20261129_as_of_*.json. Writes

  outputs/evaluation.csv            one row per proposal and forecast
  outputs/evaluation_summary.csv    one row per forecast
  outputs/evaluation_cantons.csv    canton errors of the two approaches
  web/data/results.json             what the site shows (format in docs/frontend.md)

Forecasts that were tested before the vote but are not in the frozen file are added from their
output files, if present, and marked "not frozen". Four proposals are a very small sample.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import yaml

from src.data import CANTON_BY_ID
from src.freeze import FROZEN, sha256

RAW = Path("data/raw/bfs")
OUT = Path("outputs")
WEB = Path("web/data/results.json")
HALF_CANTONS = {"ow", "nw", "bs", "bl", "ar", "ai"}
LABELS = {
    "silicon": "simulated voters (official)", "model": "statistical model (official)", "poll": "second SRG poll (benchmark)",
    "combined": "50/50 average of the two approaches", "silicon_haiku_v1": "variant: simulated voters, Haiku, first prompt",
    "silicon_haiku_v3": "variant: simulated voters, Haiku, prompt v3", "model_flags_shift": "variant: model with coalition flags and shift",
    "model_second_level_fields": "variant: model with second-level policy fields",
}
# tested before the vote, on a branch, but never frozen: file, column, label
NOT_FROZEN = [
    (OUT / "poll_model" / "forecast_2026-11-29.csv", "P2 poll recalibrated", "not frozen: poll corrected for its overshoot"),
    (OUT / "poll_model" / "forecast_2026-11-29.csv", "P4 model with poll and trend", "not frozen: model with poll"),
    (OUT / "combined_learned_2026-11-29.csv", "learned", "not frozen: learned combination"),
]


def latest_result_file() -> Path:
    files = sorted(RAW.glob("result_20261129_as_of_*.json"))
    if not files:
        raise FileNotFoundError("no official result file in data/raw/bfs/ (result_20261129_as_of_*.json)")
    return files[-1]


def official(path: Path, cfg: dict) -> dict:
    """The official result per proposal id: yes share, accepted, turnout, canton yes shares.

    Raises:
        ValueError: If a proposal is missing, not fully counted, or lacks one of the 26 cantons.
    """
    d = json.loads(path.read_text())
    by_id = {v["vorlagenId"]: v for v in d["schweiz"]["vorlagen"]}
    out = {}
    for p in cfg["proposals"]:
        v = by_id.get(p["bfs_vorlagen_id"])
        if v is None:
            raise ValueError(f"{p['id']}: not in the result file")
        if not v["resultat"]["gebietAusgezaehlt"]:
            raise ValueError(f"{p['id']}: not fully counted yet")
        cantons = {CANTON_BY_ID[int(k["geoLevelnummer"])]: float(k["resultat"]["jaStimmenInProzent"]) for k in v["kantone"]}
        if len(cantons) != 26:
            raise ValueError(f"{p['id']}: {len(cantons)} cantons in the result file")
        out[p["id"]] = {"yes": float(v["resultat"]["jaStimmenInProzent"]), "accepted": bool(v["vorlageAngenommen"]),
                        "turnout": float(v["resultat"]["stimmbeteiligungInProzent"]), "provisional": bool(v.get("provisorisch")),
                        "double_majority": bool(v["doppeltesMehr"]), "cantons": cantons}
    return {"timestamp": d["timestamp"], "proposals": out}


def accepted(yes: float, cantons: dict | None, double_majority: bool) -> bool:
    """What a forecast implies: a majority of the voters and, where needed, of the 23 canton votes."""
    if not yes > 50:
        return False
    if not double_majority or not cantons:
        return True
    return sum(0.5 if k in HALF_CANTONS else 1.0 for k, v in cantons.items() if v > 50) > 11.5


def evaluate(frozen: dict, result: dict, extras: dict[str, dict[str, float]] | None = None) -> pd.DataFrame:
    """One row per proposal and forecast: forecast, result, error, whether the outcome was called
    right and, where the forecast has a range, whether the result lies inside it."""
    rows = []
    for pid, res in result["proposals"].items():
        p = frozen["proposals"][pid]
        entries = {k: p[k] for k in ("silicon", "model", "poll", "combined")}
        entries |= {k: {"yes": v} for k, v in p.get("variants", {}).items()}
        entries |= {label: {"yes": values[pid]} for label, values in (extras or {}).items()}
        for key, e in entries.items():
            lo, hi = e.get("lo"), e.get("hi")
            call = accepted(e["yes"], e.get("cantons"), res["double_majority"])
            rows.append({"proposal": pid, "forecast": key, "label": LABELS.get(key, key), "frozen": key in LABELS,
                         "yes": e["yes"], "result": res["yes"], "error": e["yes"] - res["yes"],
                         "abs_error": abs(e["yes"] - res["yes"]), "called_accepted": call, "accepted": res["accepted"],
                         "outcome_right": call == res["accepted"], "lo": lo, "hi": hi, "interval": e.get("interval"),
                         "inside_range": (lo <= res["yes"] <= hi) if lo is not None and hi is not None else None})
    return pd.DataFrame(rows)


def summarise(ev: pd.DataFrame) -> pd.DataFrame:
    g = ev.groupby(["forecast", "label", "frozen"], sort=False)
    out = g.agg(proposals=("proposal", "size"), mean_abs_error=("abs_error", "mean"), mean_error=("error", "mean"),
                largest_miss=("abs_error", "max"), outcomes_right=("outcome_right", "sum"),
                inside_range=("inside_range", lambda s: int(s.dropna().sum()) if s.notna().any() else None)).reset_index()
    return out.sort_values("mean_abs_error").reset_index(drop=True)


def canton_errors(frozen: dict, result: dict) -> pd.DataFrame:
    rows = []
    for pid, res in result["proposals"].items():
        for source in ("silicon", "model"):
            pred = frozen["proposals"][pid][source]["cantons"]
            err = pd.Series({k: pred[k] - res["cantons"][k] for k in res["cantons"]})
            right = sum((pred[k] > 50) == (res["cantons"][k] > 50) for k in res["cantons"])
            corr = pd.Series(pred).corr(pd.Series(res["cantons"]))
            rows.append({"proposal": pid, "forecast": source, "mean_abs_error_cantons": err.abs().mean(),
                         "cantons_on_the_right_side": int(right), "correlation_across_cantons": corr})
    return pd.DataFrame(rows)


def main() -> None:
    cfg = yaml.safe_load(Path("config/proposals.yaml").read_text())
    frozen = json.loads(FROZEN.read_text())
    path = latest_result_file()
    result = official(path, cfg)
    by_anr = {str(p["swissvotes_anr"]): p["id"] for p in cfg["proposals"]}
    extras = {}
    for file, col, label in NOT_FROZEN:
        if file.exists():
            t = pd.read_csv(file, dtype={"anr": str}).set_index("anr")
            extras[label] = {by_anr[a]: float(t.at[a, col]) for a in by_anr}

    ev = evaluate(frozen, result, extras)
    summary = summarise(ev)
    cantons = canton_errors(frozen, result)
    ev.to_csv(OUT / "evaluation.csv", index=False)
    summary.to_csv(OUT / "evaluation_summary.csv", index=False)
    cantons.to_csv(OUT / "evaluation_cantons.csv", index=False)

    turnout = sum(r["turnout"] for r in result["proposals"].values()) / len(result["proposals"])
    provisional = any(r["provisional"] for r in result["proposals"].values())
    web = {"source": "Federal Statistical Office, official result file of the vote of 29 November 2026",
           "result_file": str(path), "result_file_sha256": sha256(path), "as_of": result["timestamp"], "provisional": provisional,
           "frozen_file_sha256": sha256(FROZEN), "turnout": round(turnout, 2),
           "proposals": {pid: {"yes": round(r["yes"], 2), "accepted": r["accepted"],
                               "cantons": {k: round(v, 2) for k, v in sorted(r["cantons"].items())}}
                         for pid, r in result["proposals"].items()}}
    WEB.write_text(json.dumps(web, indent=2, ensure_ascii=False) + "\n")

    print(f"result file {path} (as of {result['timestamp']}, {'provisional' if provisional else 'final'}), frozen file sha256 {sha256(FROZEN)[:16]}…")
    show = ev[ev["forecast"].isin(["silicon", "model", "poll", "combined"])].pivot(index="proposal", columns="forecast", values="yes")
    show.insert(0, "result", pd.Series({p: r["yes"] for p, r in result["proposals"].items()}))
    print(show.round(1).to_string())
    print(summary.drop(columns=["forecast"]).round(2).to_string(index=False))
    print(cantons.round(2).to_string(index=False))
    t = frozen.get("turnout")
    if t:
        print(f"turnout: forecast {t['forecast']} ({t['lo']} to {t['hi']}), real {turnout:.2f}, off by {abs(t['forecast'] - turnout):.2f}")
    print("Four proposals are a very small sample.")


if __name__ == "__main__":
    main()
