"""How far was the second SRG poll from the result on the nine backtest votes?

Run: uv run python -m src.poll_history

The poll is a benchmark, never an input. Poll numbers: data/benchmarks/srg_wave2_history.yaml.
Results and the errors of both approaches: outputs/silicon_backtest_v4_sonnet_turnout.csv (the
official silicon configuration and the statistical model on the same nine votes).
Writes outputs/poll_backtest.csv.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import yaml

from src.aggregate import poll_yes_share

POLLS = Path("data/benchmarks/srg_wave2_history.yaml")
BACKTEST = Path("outputs/silicon_backtest_v4_sonnet_turnout.csv")
OUT = Path("outputs/poll_backtest.csv")


def table() -> pd.DataFrame:
    polls = yaml.safe_load(POLLS.read_text())["polls"]
    b = pd.read_csv(BACKTEST, dtype={"anr": str})
    missing = set(b["anr"]) - set(polls)
    if missing:
        raise ValueError(f"no poll for the backtest votes {sorted(missing)}")
    b["poll_yes_pct"] = [polls[a]["yes_pct"] for a in b["anr"]]
    b["poll_no_pct"] = [polls[a]["no_pct"] for a in b["anr"]]
    b["poll_stated"] = [polls[a]["how"] == "stated" for a in b["anr"]]
    b["poll"] = [poll_yes_share(y, n) for y, n in zip(b["poll_yes_pct"], b["poll_no_pct"])]
    b["poll_err"] = b["poll"] - b["actual"]              # our fixed rule: yes / (yes + no)
    b["poll_raw_err"] = b["poll_yes_pct"] - b["actual"]  # raw yes share, undecided left out of the yes
    return b[["anr", "date", "title", "group", "actual", "poll_yes_pct", "poll_no_pct", "poll_stated", "poll",
              "silicon", "statmodel", "poll_err", "poll_raw_err", "silicon_err", "statmodel_err"]]


def main() -> None:
    t = table()
    t.to_csv(OUT, index=False)
    print(t.drop(columns=["date", "group", "poll_stated"]).round(1).to_string(index=False))
    for label, g in (("all nine votes", t), ("six initiatives", t[t["anr"].isin(["677", "680", "681", "686", "688", "689"])]),
                     ("two clean votes", t[t["group"] == "clean"])):
        if len(g):
            row = {c: g[c].abs().mean() for c in ("poll_err", "poll_raw_err", "silicon_err", "statmodel_err")}
            hits = {c: int(((g[c] > 50) == (g["actual"] > 50)).sum()) for c in ("poll", "silicon", "statmodel")}
            print(f"{label} ({len(g)}): mean absolute error poll {row['poll_err']:.1f} (raw yes share {row['poll_raw_err']:.1f}), "
                  f"silicon {row['silicon_err']:.1f}, statistical model {row['statmodel_err']:.1f}; "
                  f"outcomes right poll {hits['poll']}, silicon {hits['silicon']}, model {hits['statmodel']}")
    print(f"mean error (bias) of the poll: {t['poll_err'].mean():+.1f} points; largest miss {t['poll_err'].abs().max():.1f}")


if __name__ == "__main__":
    main()
