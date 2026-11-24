"""Freeze the predictions for the vote of 29 November 2026.

Run: uv run python -m src.freeze --dry-run     build the file content, print it and its hash, write nothing
     uv run python -m src.freeze               write predictions/frozen_2026-11-27.json
     uv run python -m src.freeze --replace     replace an earlier freeze (only before the deadline)
     uv run python -m src.freeze --check       compare the frozen file with what the outputs give now

Every number is read from a file that an earlier step wrote; nothing is computed or typed here.
The frozen file lists these input files with their SHA-256. After the deadline (`freeze_at` in
config/proposals.yaml) the script refuses to write: later runs belong in predictions/post_hoc/.

After writing: uv run python -m src.export_web copies the file to the site. The git tag
`predictions-frozen` is set on the commit that holds the file once it is on main.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import yaml

FROZEN = Path("predictions/frozen_2026-11-27.json")
GIT_TAG = "predictions-frozen"
OUT = Path("outputs")
INPUTS = {
    "proposals": Path("config/proposals.yaml"),
    "silicon": OUT / "silicon_final_v4_sonnet.csv",
    "silicon_cantons": OUT / "silicon_final_v4_sonnet_cantons.csv",
    "model": OUT / "statmodel_final.csv",
    "combined": OUT / "combined_final.csv",
    "poll": Path("data/benchmarks/srg_wave2.yaml"),
    "turnout": OUT / "research" / "turnout_forecast_media_2026-11-29.csv",
    "variant_silicon_haiku_v1": OUT / "silicon_final_v1_haiku.csv",
    "variant_silicon_haiku_v3": OUT / "silicon_final_v3_haiku.csv",
    "variant_model_flags_shift": OUT / "statmodel_variant_flags_shift_final.csv",
    "variant_model_second_level": OUT / "research" / "categories_second_level_2026-11-29.csv",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _r(x: float) -> float:
    return round(float(x), 2)


def build(now: datetime) -> dict:
    """The content of the frozen file from the input files.

    Args:
        now: Time of the freeze, with time zone.

    Returns:
        The frozen predictions (format in docs/frontend.md): per proposal the silicon sample, the
        statistical model and the SRG poll, plus the combined forecast and the labelled variants,
        and the turnout forecast for the vote date.

    Raises:
        ValueError: If a proposal is missing in an input file or a canton set is incomplete.
    """
    from src.research import official_turnout

    cfg = yaml.safe_load(INPUTS["proposals"].read_text())
    ids = {str(p["swissvotes_anr"]): p["id"] for p in cfg["proposals"]}
    read = lambda key: pd.read_csv(INPUTS[key], dtype={"anr": str}).set_index("anr")
    sil, mod, comb = read("silicon"), read("model"), read("combined")
    sil_kt = pd.read_csv(INPUTS["silicon_cantons"], dtype={"anr": str})
    haiku1, haiku3 = read("variant_silicon_haiku_v1"), read("variant_silicon_haiku_v3")
    flags, second = read("variant_model_flags_shift"), read("variant_model_second_level")
    polls = yaml.safe_load(INPUTS["poll"].read_text())["polls"]

    proposals = {}
    for anr, pid in ids.items():
        for name, table in (("silicon", sil), ("model", mod), ("combined", comb), ("haiku v1", haiku1),
                            ("haiku v3", haiku3), ("flags variant", flags), ("second-level variant", second)):
            if anr not in table.index:
                raise ValueError(f"proposal {anr} is missing in the {name} file")
        s_cantons = sil_kt[sil_kt["anr"] == anr].set_index("canton")["silicon"]
        m_cantons = mod.loc[anr].filter(like="kt_").rename(lambda c: c[3:])
        if len(s_cantons) != 26 or len(m_cantons) != 26 or set(s_cantons.index) != set(m_cantons.index):
            raise ValueError(f"proposal {anr}: canton values are incomplete")
        poll = polls[pid]
        proposals[pid] = {
            "silicon": {"yes": _r(sil.at[anr, "silicon"]), "lo": _r(sil.at[anr, "interval_lo"]),
                        "hi": _r(sil.at[anr, "interval_hi"]), "interval": 95,
                        "cantons": {k: _r(v) for k, v in sorted(s_cantons.items())}},
            "model": {"yes": _r(mod.at[anr, "national"]), "lo": _r(mod.at[anr, "lo95"]), "hi": _r(mod.at[anr, "hi95"]),
                      "interval": 95, "lo80": _r(mod.at[anr, "lo80"]), "hi80": _r(mod.at[anr, "hi80"]),
                      "cantons": {k: _r(v) for k, v in sorted(m_cantons.items())}},
            "poll": {"yes": _r(poll["poll_yes_share"]), "yes_pct": poll["yes_pct"], "no_pct": poll["no_pct"],
                     "undecided_pct": poll["undecided_pct"]},
            # not shown on the dashboard: the 50/50 average and the labelled comparison runs
            "combined": {"yes": _r(comb.at[anr, "combined"]), "lo": _r(comb.at[anr, "interval_lo"]),
                         "hi": _r(comb.at[anr, "interval_hi"]), "interval": 95},
            "variants": {
                "silicon_haiku_v1": _r(haiku1.at[anr, "silicon"]),
                "silicon_haiku_v3": _r(haiku3.at[anr, "silicon"]),
                "model_flags_shift": _r(flags.at[anr, "national"]),
                "model_second_level_fields": _r(second.at[anr, "with_second_level"]),
            },
        }
    turnout = official_turnout()
    turnout.pop("source")
    return {
        "file": str(FROZEN),
        "git_tag": GIT_TAG,
        "frozen_at": now.isoformat(timespec="seconds"),
        "deadline": cfg["freeze_at"],
        "vote_date": str(cfg["vote_date"]),
        "official": {"silicon": "prompt v4, claude-sonnet-5-5, 3000 personas, turnout-weighted",
                     "model": "ridge regression on past votes, window 1990, penalty 3000",
                     "poll": "second SRG poll (gfs.bern), benchmark only, yes / (yes + no)"},
        "proposals": proposals,
        "turnout": turnout,
        "inputs": {key: {"path": str(path), "sha256": sha256(path)} for key, path in INPUTS.items()},
    }


def dumps(content: dict) -> str:
    return json.dumps(content, indent=2, ensure_ascii=False) + "\n"


def predictions_only(content: dict) -> dict:
    """The parts of a frozen file that must not differ between two builds from the same outputs."""
    return {k: content[k] for k in ("proposals", "turnout", "inputs")}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--replace", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()

    now = datetime.now(ZoneInfo("Europe/Zurich"))
    content = build(now)
    deadline = datetime.fromisoformat(content["deadline"])

    if a.check:
        old = json.loads(FROZEN.read_text())
        same = predictions_only(old) == predictions_only(content)
        print(f"{FROZEN}  sha256 {sha256(FROZEN)}  frozen at {old['frozen_at']}")
        print("the outputs still give the frozen predictions" if same else "DIFFERENT: the outputs no longer give the frozen predictions")
        raise SystemExit(0 if same else 1)
    if a.dry_run:
        text = dumps(content)
        print(text)
        print(f"dry run, nothing written. sha256 of this content: {hashlib.sha256(text.encode()).hexdigest()}")
        return
    if now >= deadline:
        raise SystemExit(f"the deadline {deadline.isoformat()} has passed: nothing is frozen any more. "
                         "Later runs go to predictions/post_hoc/ and are labelled post hoc.")
    if FROZEN.exists() and not a.replace:
        raise SystemExit(f"{FROZEN} exists. Use --check to compare, or --replace to freeze again before the deadline.")
    FROZEN.parent.mkdir(parents=True, exist_ok=True)
    FROZEN.write_text(dumps(content))
    print(f"wrote {FROZEN}\nfrozen at {content['frozen_at']} (deadline {content['deadline']})\nsha256 {sha256(FROZEN)}")
    print(f"next: uv run python -m src.export_web, commit, merge, then: git tag {GIT_TAG} <commit> && git push origin {GIT_TAG}")


if __name__ == "__main__":
    main()
