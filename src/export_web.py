"""Write the JSON files the dashboard reads. No number is typed by hand into the frontend.

Run: uv run python -m src.export_web

  web/data/proposals.json   titles, legal form and dates, from config/proposals.yaml
  web/data/frozen.json      copy of predictions/frozen_2026-11-27.json, only once that file exists
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import yaml

WEB = Path("web/data")
FROZEN = Path("predictions/frozen_2026-11-27.json")

LEGAL_LABEL = {
    "mandatory_referendum": "Mandatory referendum",
    "optional_referendum": "Optional referendum",
    "popular_initiative": "Popular initiative",
}


def main() -> None:
    cfg = yaml.safe_load(Path("config/proposals.yaml").read_text())
    WEB.mkdir(parents=True, exist_ok=True)
    out = {
        "vote_date": str(cfg["vote_date"]),
        "polls_close_at": cfg["polls_close_at"],
        "freeze_at": cfg["freeze_at"],
        "proposals": [
            {
                "id": p["id"],
                "order": p["order"],
                "title": p["title_en"],
                "short": p["short_en"],
                "legal_form": LEGAL_LABEL[p["legal_form"]],
                "double_majority": bool(p["double_majority"]),
            }
            for p in sorted(cfg["proposals"], key=lambda x: x["order"])
        ],
    }
    (WEB / "proposals.json").write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {WEB / 'proposals.json'} ({len(out['proposals'])} proposals)")
    if FROZEN.exists():
        shutil.copyfile(FROZEN, WEB / "frozen.json")
        print(f"copied {FROZEN} -> {WEB / 'frozen.json'}")
    else:
        print("no frozen predictions yet: the dashboard shows the pending state")


if __name__ == "__main__":
    main()
