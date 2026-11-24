"""Download the BFS STAT-TAB tables used by the pipeline into data/raw/bfs/.

Run: uv run python -m src.download
Files are written once and never edited. The script prints the SHA-256 of each file,
which is recorded in docs/data_sources.md.
"""
from __future__ import annotations

import hashlib
import json
import time
import urllib.request
from pathlib import Path

RAW = Path("data/raw/bfs")
API = "https://www.pxweb.bfs.admin.ch/api/v1/de/{t}/{t}.px"


def _meta(table: str) -> dict:
    with urllib.request.urlopen(API.format(t=table), timeout=60) as r:
        return json.load(r)


def _post_csv(table: str, query: list[dict]) -> bytes:
    body = json.dumps({"query": query, "response": {"format": "csv"}}).encode()
    req = urllib.request.Request(
        API.format(t=table), data=body, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=300) as r:
        return r.read()


def _item(code: str, values: list[str]) -> dict:
    return {"code": code, "selection": {"filter": "item", "values": values}}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def party_strength() -> Path:
    """National Council elections 1971-2023, party strength in percent, all cantons."""
    out = RAW / "px-x-1702020000_104_parteistaerke_1971-2023.csv"
    if not out.exists():
        table = "px-x-1702020000_104"
        m = {v["code"]: v["values"] for v in _meta(table)["variables"]}
        q = [
            _item("Kanton", m["Kanton"]),
            _item("Jahr", m["Jahr"]),
            _item("Partei", m["Partei"]),
            _item("Ergebnisse", ["3"]),  # 3 = Parteistärke in %
        ]
        out.write_bytes(_post_csv(table, q))
    return out


def election_turnout() -> Path:
    """National Council elections 1971-2023: eligible voters, voters and turnout in percent,
    Switzerland and the 26 cantons."""
    out = RAW / "px-x-1702020000_101_wahlbeteiligung_1971-2023.csv"
    if not out.exists():
        table = "px-x-1702020000_101"
        geo_code = "Kanton (-) / Bezirk (>>) / Gemeinde (......)"
        geo = {v["code"]: v for v in _meta(table)["variables"]}[geo_code]
        # Switzerland and cantons only: districts start with ">>", municipalities with "......".
        top = [c for c, t in zip(geo["values"], geo["valueTexts"]) if not t.startswith((">>", "......"))]
        q = [
            _item(geo_code, top),
            _item("Jahr", [str(y) for y in range(1971, 2024, 4)]),
            _item("Ergebnisse", ["1", "2", "3"]),  # eligible voters, voters, turnout in %
        ]
        out.write_bytes(_post_csv(table, q))
    return out


def statpop_swiss_adults(year: str = "2025") -> Path:
    """Permanent resident Swiss citizens aged 18+ by municipality, sex and single year of age."""
    out = RAW / f"px-x-0102010000_101_swiss_18plus_{year}.csv"
    if out.exists():
        return out
    table = "px-x-0102010000_101"
    variables = {v["code"]: v for v in _meta(table)["variables"]}
    geo_code = "Kanton (-) / Bezirk (>>) / Gemeinde (......)"
    geo = variables[geo_code]
    # Municipalities only: their labels start with "......".
    munis = [c for c, t in zip(geo["values"], geo["valueTexts"]) if t.startswith("......")]
    ages = [str(a) for a in range(18, 101)]
    parts: list[bytes] = []
    step = 300
    for i in range(0, len(munis), step):
        q = [
            _item("Jahr", [year]),
            _item(geo_code, munis[i : i + step]),
            _item("Bevölkerungstyp", ["1"]),  # permanent resident population
            _item("Staatsangehörigkeit (Kategorie)", ["1"]),  # Swiss
            _item("Geschlecht", ["1", "2"]),
            _item("Alter", ages),
        ]
        raw = _post_csv(table, q)
        lines = raw.splitlines(keepends=True)
        parts.append(raw if i == 0 else b"".join(lines[1:]))
        time.sleep(1.0)
    out.write_bytes(b"".join(parts))
    return out


def bfs_results(since: str = "2024-06-01", until: str = "2026-11-01") -> list[Path]:
    """Official BFS result files for vote days in [since, until]. Swissvotes has no canton
    results after 3 March 2024, so these files supply them."""
    listing = json.loads((RAW / "ckan_package_show.json").read_text())["result"]["resources"]
    out = []
    for res in listing:
        day = (res.get("coverage") or "")[:10]
        if not (since <= day <= until):
            continue
        path = RAW / f"sd-t-17-02-{day.replace('-', '')}-eidgAbstimmung.json"
        if not path.exists():
            req = urllib.request.Request(res["download_url"], headers={"User-Agent": "Mozilla/5.0 (research-script)"})
            with urllib.request.urlopen(req, timeout=120) as r:
                path.write_bytes(r.read())
            time.sleep(0.5)
        out.append(path)
    return sorted(set(out))


SNB_RAW = Path("data/raw/snb")
SNB_API = "https://data.snb.ch/api/cube/{cube}/data/csv/en"
# Cubes of the Swiss National Bank data portal used in the model research round (src/research.py):
# capchstocki = Swiss stock indices, daily from 1989 (series SMISMIDR = SMI without dividends);
# amarbma = labour market, monthly (series T1 = jobless rate in percent, from 1984).
SNB_CUBES = ("capchstocki", "amarbma")


def snb_cube(cube: str) -> Path:
    """One full cube of the SNB data portal as CSV (semicolon separated, three header lines)."""
    SNB_RAW.mkdir(parents=True, exist_ok=True)
    out = SNB_RAW / f"{cube}.csv"
    if not out.exists():
        with urllib.request.urlopen(SNB_API.format(cube=cube), timeout=120) as r:
            out.write_bytes(r.read())
        time.sleep(0.5)
    return out


# Two single files of the model research round. SECO links the consumer sentiment file from
# https://www.seco.admin.ch/en/consumer-sentiment (checked 2026-11-24).
EXTRA_FILES = {
    Path("data/raw/seco/ks-seco.csv"): "https://scheduler.swissdatas.ch/scheduled/ks-seco.csv",
    Path("data/raw/seco/ch-seco-ks.json"): "https://scheduler.swissdatas.ch/scheduled/ch-seco-ks.json",
    Path("data/raw/foeg/Abstimmungsmonitor_ZB_November_2026.pdf"):
        "https://www.foeg.uzh.ch/dam/jcr:e8ca7528-b6fb-4e9a-a866-fe3ed2273e9d/Abstimmungsmonitor_ZB_November_2026.pdf",
}


def extra_files() -> list[Path]:
    """SECO consumer sentiment and the fög interim report. Existing files are never replaced."""
    for path, url in EXTRA_FILES.items():
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            with urllib.request.urlopen(url, timeout=120) as r:
                path.write_bytes(r.read())
            time.sleep(0.5)
    return list(EXTRA_FILES)


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    for f in (party_strength(), election_turnout(), statpop_swiss_adults(), *bfs_results(),
              *(snb_cube(c) for c in SNB_CUBES), *extra_files()):
        print(f"{f}  {f.stat().st_size} bytes  sha256 {sha256(f)}")


if __name__ == "__main__":
    main()
