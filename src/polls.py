"""Collect the SRG trend polls of gfs.bern for past federal votes.

Run: uv run python -m src.polls            download (once) and build data/benchmarks/srg_polls_history.csv

Source: the cockpit pages of gfs.bern (https://cockpit.gfsbern.ch), one page per vote date and
poll. Each page embeds Datawrapper charts; the chart with the voting intentions holds, for every
proposal of the date, both polls with the shares "bestimmt dafür, eher dafür, weiss nicht/keine
Antwort, eher dagegen, bestimmt dagegen". The page and the chart data are saved unchanged in
data/raw/gfs/ and listed with their hash in docs/data_sources.md.

The polls are BENCHMARK data. They never enter a persona prompt or the official statistical
model. src/research.py uses them only in the labelled poll experiments.
"""
from __future__ import annotations

import hashlib
import io
import re
import time
import urllib.request
from pathlib import Path

import pandas as pd

RAW = Path("data/raw/gfs")
SITEMAP = "https://cockpit.gfsbern.ch/de/wp-sitemap-posts-cpt_cockpit-1.xml"
AGENT = {"User-Agent": "Mozilla/5.0 (research-script)"}
SHARES = ["bestimmt dafür", "eher dafür", "weiss nicht/keine Antwort", "eher dagegen", "bestimmt dagegen"]
MONTHS = {"Januar": 1, "Februar": 2, "März": 3, "April": 4, "Mai": 5, "Juni": 6, "Juli": 7, "August": 8,
          "September": 9, "Oktober": 10, "November": 11, "Dezember": 12}


def fetch(url: str, path: Path) -> bytes:
    """Download once; an existing file is never replaced."""
    if not path.exists():
        with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=60) as r:
            path.write_bytes(r.read())
        time.sleep(0.6)
    return path.read_bytes()


def trend_pages() -> list[str]:
    """Cockpit pages of the SRG trend polls (not the background and method pages)."""
    RAW.mkdir(parents=True, exist_ok=True)
    xml = fetch(SITEMAP, RAW / "sitemap_cockpit.xml").decode()
    urls = re.findall(r"<loc>([^<]+)</loc>", xml)
    return sorted(u for u in urls if re.search(r"/(srg_trend_|trend_w[12]_)", u))


def intention_tables(url: str) -> list[tuple[str, pd.DataFrame]]:
    """All chart tables of one page that hold voting intentions for proposals by poll date."""
    slug = url.rstrip("/").split("/")[-1]
    page = fetch(url, RAW / f"{slug}.html").decode("utf-8", errors="replace")
    out = []
    for chart in dict.fromkeys(re.findall(r"datawrapper\.dwcdn\.net/([A-Za-z0-9]+)/", page)):
        path = RAW / f"{slug}__{chart}.csv"
        try:
            raw = fetch(f"https://datawrapper.dwcdn.net/{chart}/1/dataset.csv", path)
        except Exception:   # a chart without public data
            continue
        head = raw.decode("utf-8", errors="replace").splitlines()[0] if raw else ""
        if all(s in head for s in SHARES) and " / " in raw.decode("utf-8", errors="replace"):
            out.append((chart, pd.read_csv(io.BytesIO(raw))))
        else:
            path.unlink()   # keep only the charts we use
    return out


def infogram_tables(url: str) -> list[tuple[str, pd.DataFrame]]:
    """The same tables on the older pages (2021 and 2022), which embed Infogram charts. The chart
    page holds its data as JSON; the first row of a table is the header."""
    import json

    slug = url.rstrip("/").split("/")[-1]
    page = fetch(url, RAW / f"{slug}.html").decode("utf-8", errors="replace")
    out = []
    # only the overview chart of the page: its title ends in "Übersicht"; the other charts break
    # the same question down by party, region and so on
    embeds = re.findall(r'class="infogram-embed" data-id="([^"]+)"[^>]*data-title="([^"]*)"', page)
    overview = [i for i, title in embeds if "bersicht" in title] or [i for i, _ in embeds[:1]]
    for chart in dict.fromkeys(overview[:1]):
        name = re.sub(r"[^A-Za-z0-9-]", "", chart)
        path = RAW / f"{slug}__infogram_{name}.html"
        try:
            raw = fetch(f"https://e.infogram.com/{chart}?src=embed", path).decode("utf-8", errors="replace")
        except Exception:
            continue
        m = re.search(r"window\.infographicData\s*=\s*(\{.*?\});\s*</script>", raw, flags=re.S)
        tables: list[list] = []
        def walk(o: object) -> None:
            if isinstance(o, dict):
                data = o.get("data")
                if isinstance(data, list) and data and isinstance(data[0], list) and data[0] and isinstance(data[0][0], list):
                    tables.extend(data)
                for v in o.values():
                    walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)
        if m:
            walk(json.loads(m.group(1)))
        cell = lambda c: c.get("value") if isinstance(c, dict) else c
        used = False
        for t in tables:
            head = [str(cell(c) or "").strip() for c in t[0]]
            if head[1:] == SHARES:
                rows = [[cell(c) for c in r][:6] for r in t[1:] if len(r) >= 6 and str(cell(r[0]) or "").strip()]
                df = pd.DataFrame(rows, columns=["label", *SHARES])
                df[SHARES] = df[SHARES].apply(pd.to_numeric, errors="coerce")
                out.append((f"infogram_{name}", df))
                used = True
        if not used:
            path.unlink()   # keep only the charts we use
    return out


DATE_TEXT = r"((?:\d{1,2}|x)\.\s*[A-Za-zäöü]+\s+\d{4}|\d{1,2}\.\d{1,2}\.\d{4})"


def split_label(label: str) -> tuple[str, str]:
    """Proposal name and date text of a row label: "Name / 5. Oktober 2024" or "Name 8. August 2022"."""
    label = re.sub(r"<[^>]+>", "", label).strip()
    m = re.search(DATE_TEXT + r"\s*$", label)
    if not m:
        return label, ""
    return label[: m.start()].rstrip(" /").strip(), m.group(1)


def parse_date(text: str) -> pd.Timestamp | None:
    m = re.fullmatch(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", text.strip())
    if m:
        return pd.Timestamp(int(m[3]), int(m[2]), int(m[1]))
    m = re.search(r"(\d{1,2})\.\s*([A-Za-zäöü]+)\s+(\d{4})", text)
    return pd.Timestamp(int(m[3]), MONTHS[m[2]], int(m[1])) if m and m[2] in MONTHS else None


def collect() -> pd.DataFrame:
    """One row per page, chart, proposal label and poll date."""
    rows = []
    for url in trend_pages():
        for chart, t in intention_tables(url) + infogram_tables(url):
            label_col = t.columns[0]
            for order, (_, r) in enumerate(t.iterrows()):
                name, when = split_label(str(r[label_col]))
                if not when or pd.isna(r[SHARES[0]]) or pd.isna(r[SHARES[4]]):
                    continue
                rows.append({"page": url, "chart": chart, "row": order, "label": name,
                             "poll_date": parse_date(when), "poll_date_text": when,
                             **{s: float(r[s]) for s in SHARES}})
    return pd.DataFrame(rows)


LABEL_MAP = Path("data/benchmarks/srg_polls_label_map.yaml")
HISTORY = Path("data/benchmarks/srg_polls_history.csv")


def build_history(collected: pd.DataFrame) -> pd.DataFrame:
    """One row per federal vote with both SRG polls.

    yes = "bestimmt dafür" + "eher dafür", no = "eher dagegen" + "bestimmt dagegen", the rest is
    undecided. poll_yes_share follows the project's fixed rule yes / (yes + no). The first poll
    of a page's table is poll 1, the second poll 2.

    Raises:
        ValueError: If a label has no vote in the map, a mapped vote has not exactly two polls,
            or the five shares of a poll do not add up to about 100.
    """
    import yaml

    from src.aggregate import poll_yes_share

    label_map = yaml.safe_load(LABEL_MAP.read_text())
    d = collected.copy()
    d["slug"] = d["page"].str.rstrip("/").str.split("/").str[-1]
    d = d[d["slug"].isin(label_map)]
    unknown = d[~d.apply(lambda r: r["label"] in label_map[r["slug"]], axis=1)]
    if len(unknown):
        raise ValueError(f"labels without a vote: {sorted(set(zip(unknown['slug'], unknown['label'])))}")
    d["anr"] = d.apply(lambda r: label_map[r["slug"]][r["label"]], axis=1)
    total = d[SHARES].sum(axis=1)
    if ((total - 100).abs() > 1.5).any():
        raise ValueError(f"shares do not add up to 100: {d.loc[(total - 100).abs() > 1.5, ['slug', 'label']].values.tolist()}")
    votes = pd.read_csv("data/processed/votes.csv", dtype={"anr": str}).set_index("anr")
    rows = []
    for anr, g in d.sort_values("row").groupby("anr", sort=False):
        if len(g) != 2:
            raise ValueError(f"vote {anr}: {len(g)} polls found, expected two")
        row = {"anr": anr, "vote_date": votes.at[anr, "date"], "label": g["label"].iloc[0], "page": g["page"].iloc[0]}
        for i, (_, r) in enumerate(g.iterrows(), start=1):
            yes, no = r[SHARES[0]] + r[SHARES[1]], r[SHARES[3]] + r[SHARES[4]]
            row |= {f"w{i}_date": r["poll_date_text"], f"w{i}_yes_pct": yes, f"w{i}_no_pct": no,
                    f"w{i}_undecided_pct": r[SHARES[2]], f"w{i}_definitely_yes_pct": r[SHARES[0]],
                    f"w{i}_definitely_no_pct": r[SHARES[4]], f"w{i}_yes_share": poll_yes_share(yes, no)}
        rows.append(row)
    out = pd.DataFrame(rows).sort_values("anr", key=lambda s: s.astype(float)).reset_index(drop=True)
    expected = sum(len(v) for v in label_map.values())
    if len(out) != expected:
        raise ValueError(f"{len(out)} votes built, {expected} in the label map")
    return out


def main() -> None:
    d = collect()
    d.to_csv(RAW / "collected_intentions.csv", index=False)
    print(f"{d['page'].nunique()} pages with a table, {len(d)} rows, {d['label'].nunique()} labels")
    print(d.groupby("page").agg(rows=("label", "size"), labels=("label", "nunique"), first=("poll_date", "min"), last=("poll_date", "max")).to_string())
    h = build_history(d)
    h.to_csv(HISTORY, index=False)
    print(f"wrote {HISTORY}: {len(h)} votes, {h['vote_date'].min()} to {h['vote_date'].max()}")
    # manifest of everything downloaded, with hashes (referenced from docs/data_sources.md)
    manifest = pd.DataFrame([{"file": f.name, "bytes": f.stat().st_size, "sha256": hashlib.sha256(f.read_bytes()).hexdigest()}
                             for f in sorted(RAW.glob("*")) if f.name not in ("manifest.csv", "collected_intentions.csv")])
    manifest.to_csv(RAW / "manifest.csv", index=False)
    files = sorted(RAW.glob("*"))
    print(len(files), "files in", RAW, "total", sum(f.stat().st_size for f in files) // 1024, "kB")


if __name__ == "__main__":
    main()
