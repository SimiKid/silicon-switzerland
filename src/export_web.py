"""Write the JSON files the dashboard reads. No number is typed by hand into the frontend.

Run: uv run python -m src.export_web

  web/data/proposals.json   titles in German, French, Italian and English, legal form and dates
  web/data/frozen.json      copy of predictions/frozen_2026-11-27.json, only once that file exists

Sources of the titles
  full title:  official BFS result file (vorlagenTitel, all four languages)
  short title: the short names used on the admin.ch overview pages in German, French and
               Italian (config/proposals.yaml, short_official). The English admin.ch page has
               no short names, so the English page shows the full title only.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import yaml

WEB = Path("web/data")
FROZEN = Path("predictions/frozen_2026-11-27.json")
BFS = Path("data/raw/bfs/sd-t-17-02-20261129-eidgAbstimmung.json")
LANGS = ["de", "fr", "it", "en"]


def main() -> None:
    cfg = yaml.safe_load(Path("config/proposals.yaml").read_text())
    bfs = {v["vorlagenId"]: {t["langKey"]: t["text"] for t in v["vorlagenTitel"]}
           for v in json.loads(BFS.read_text())["schweiz"]["vorlagen"]}

    proposals = []
    for p in sorted(cfg["proposals"], key=lambda x: x["order"]):
        titles = bfs[p["bfs_vorlagen_id"]]
        missing = [lang for lang in LANGS if not titles.get(lang)]
        if missing:
            raise ValueError(f"{p['id']}: no official title in {missing}")
        proposals.append({
            "id": p["id"],
            "order": p["order"],
            "title": {lang: titles[lang] for lang in LANGS},
            "short": dict(p["short_official"]),
            "legal_form": p["legal_form"],
            "double_majority": bool(p["double_majority"]),
        })

    WEB.mkdir(parents=True, exist_ok=True)
    out = {
        "vote_date": str(cfg["vote_date"]),
        "polls_close_at": cfg["polls_close_at"],
        "freeze_at": cfg["freeze_at"],
        "proposals": proposals,
    }
    (WEB / "proposals.json").write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {WEB / 'proposals.json'} ({len(proposals)} proposals, languages {', '.join(LANGS)})")
    if FROZEN.exists():
        shutil.copyfile(FROZEN, WEB / "frozen.json")
        print(f"copied {FROZEN} -> {WEB / 'frozen.json'}")
    else:
        print("no frozen predictions yet: the dashboard shows the pending state")


if __name__ == "__main__":
    main()
