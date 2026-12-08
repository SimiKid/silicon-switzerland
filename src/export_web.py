"""Write the JSON files the dashboard reads. No number is typed by hand into the frontend.

Run: uv run python -m src.export_web
     uv run python -m src.export_web --personas-preview <dir>   explorer preview before the freeze

  web/data/proposals.json   titles in German, French, Italian and English, legal form and dates
  web/data/frozen.json      copy of predictions/frozen_2026-11-27.json, only once that file exists
  web/data/personas/        persona explorer data, only once that file exists (it shows the
                            answers of the official silicon run, so it gives the prediction away)

--personas-preview copies web/ to <dir> and writes the explorer data into <dir>/data/personas/.
Use it to test the explorer before the freeze. It never writes into web/, and <dir> must be
outside web/: every merge to main goes live, and the answers must not be public before the freeze.

Sources of the titles
  full title:  official BFS result file (vorlagenTitel, all four languages)
  short title: the short names used on the admin.ch overview pages in German, French and
               Italian (config/proposals.yaml, short_official). The English admin.ch page has
               no short names, so the English page shows the full title only.

Persona explorer files (formats in docs/frontend.md)
  personas.json     one row per persona of data/processed/personas_final_v4.csv, same order
  <proposal>.json   yes probability and reason of every persona for one proposal, in that order,
                    from outputs/responses/final_v4_sonnet.jsonl (the official run)
"""
from __future__ import annotations

import argparse
import collections
import itertools
import json
import re
import shutil
from pathlib import Path

import pandas as pd
import yaml

from src.silicon import parse_answer

WEB = Path("web/data")
FROZEN = Path("predictions/frozen_2026-11-27.json")
BFS = Path("data/raw/bfs/sd-t-17-02-20261129-eidgAbstimmung.json")
LANGS = ["de", "en"]   # the site is in German and English since 24 November 2026

# Official silicon run (CLAUDE.md, method rules)
PERSONAS_FILE = Path("data/processed/personas_final_v4.csv")
RESPONSES_FILE = Path("outputs/responses/final_v4_sonnet.jsonl")
PERSONA_FIELDS = ["persona_id", "canton", "age_band", "sex", "urban", "language_region", "education",
                  "party", "attachment", "second_party"]
MAX_FILE_BYTES = 1_000_000  # each file the browser loads should stay below this


# Accent repair. About 230 of the 12,000 cached reasons write some accented letters as two
# characters, for example "Ă©" for "é": the two UTF-8 bytes of the letter shown in a single-byte
# code page. The model wrote them like that (the same answer often has correct accents too, and
# several code pages occur), so the cache stays as it is and only the explorer copy is repaired,
# one word at a time:
#   1. Every broken pair is read in each code page below. Only accented letters of French,
#      German and Italian count as readings.
#   2. If a reading of the word occurs in the reasons without broken pairs, the most frequent
#      one is used.
#   3. If no reading is a known word and there is only one, it is used, unless a known word
#      differs from it only in that accent ("aoît" when "août" is known): then it is not used.
#   4. If several readings are left, the one from the code page that explains the other broken
#      pairs of the same reason is used.
# A word that none of these decides is left as written and counted as not repaired.
CODE_PAGES = ("cp1250", "iso8859_2", "iso8859_16", "cp1252", "cp1253", "iso8859_7", "cp1251",
              "cp1257", "cp874", "mac_roman", "mac_latin2")
ACCENTS = frozenset("àâäçèéêëîïôöùûüœÀÂÄÇÈÉÊÎÔÖÙÛÜŒ")


def _byte(ch: str, code_page: str) -> int | None:
    try:
        b = ch.encode(code_page)
    except UnicodeEncodeError:
        return None
    return b[0] if len(b) == 1 else None


# First characters of a broken pair: the UTF-8 lead bytes 0xC3 (à to ÿ) and 0xC5 (œ) in each code
# page. None of them is a letter of the four national languages or English.
LEADS = frozenset(bytes([b]).decode(cp) for cp in CODE_PAGES for b in (0xC3, 0xC5)) - ACCENTS
LEAD_RE = re.compile("[" + re.escape("".join(sorted(LEADS))) + "]")
WORD_RE = re.compile(f"(?:{LEAD_RE.pattern}.?|[^\\W\\d_])+", re.S)


def has_broken_accents(text: str) -> bool:
    return LEAD_RE.search(text) is not None


def _readings(text: str, i: int) -> list[tuple[str, int, frozenset[str]]]:
    """Readings of the broken pair at text[i]: letter, characters it replaces, code pages."""
    lead, nxt = text[i], text[i + 1: i + 2]
    found: dict[tuple[str, int], set[str]] = {}
    for cp in CODE_PAGES:
        b1, b2 = _byte(lead, cp), _byte(nxt, cp) if nxt else None
        if b1 is None or not 0xC2 <= b1 <= 0xDF:
            continue
        if b2 is not None and 0x80 <= b2 <= 0xBF:
            reading = (bytes([b1, b2]).decode("utf-8"), 2)
        elif b1 == 0xC3 and (not nxt or nxt.isspace() or (nxt.isascii() and not nxt.isalnum())):
            # "à" is 0xC3 0xA0, and its no-break space was lost or became a plain space:
            # "Ă  la" (two spaces) is "à la", "déjĂ." is "déjà."
            reading = ("à", 2 if nxt.isspace() and text[i + 2: i + 3].isspace() else 1)
        else:
            continue
        if reading[0] in ACCENTS:
            found.setdefault(reading, set()).add(cp)
    return [(ch, n, frozenset(cps)) for (ch, n), cps in found.items()]


def _pairs(text: str, start: int, end: int) -> list[tuple[int, list]]:
    """Broken pairs between start and end with their readings (empty if none fits)."""
    out, j = [], start
    while (m := LEAD_RE.search(text, j, end)) is not None:
        readings = _readings(text, m.start())
        out.append((m.start(), readings))
        j = m.start() + (readings[0][1] if readings and len({r[1] for r in readings}) == 1 else 1)
    return out


def _rebuild(text: str, start: int, end: int, picks: dict[int, tuple]) -> tuple[str, int]:
    """The word text[start:end] with the picked readings, and where it ends in text."""
    out, j = [], start
    while j < end:
        if j in picks:
            out.append(picks[j][0])
            j += picks[j][1]
        else:
            out.append(text[j])
            j += 1
    return "".join(out), j


def _key(word: str) -> str:
    return "".join(c for c in word if c.isalpha()).lower()


def repair_accents(text: str, vocabulary: collections.Counter) -> str:
    """The text with every broken accent pair replaced that the rules above decide.

    Args:
        text: One reason as written by the model.
        vocabulary: Lower-case word counts of the reasons without broken pairs.
    """
    if not has_broken_accents(text):
        return text
    words = []  # start, end, pairs with their readings, combinations of readings, rebuilt words
    for m in WORD_RE.finditer(text):
        start, end = m.span()
        pairs = _pairs(text, start, end)
        # an upper-case letter is read only at the start of a word
        pairs = [(p, [r for r in rs if p == start or not r[0].isupper()]) for p, rs in pairs]
        if pairs and all(rs for _, rs in pairs):
            combos = list(itertools.product(*[rs for _, rs in pairs]))
            built = [_rebuild(text, start, end, dict(zip([p for p, _ in pairs], c))) for c in combos]
            words.append((start, end, pairs, combos, built))

    choices, votes = {}, collections.Counter()  # votes: code pages of the readings decided so far
    for k, (start, end, pairs, combos, built) in enumerate(words):
        known = [vocabulary[_key(w)] for w, _ in built]
        if max(known) > 0 and known.count(max(known)) == 1:
            choices[k] = known.index(max(known))
        elif max(known) == 0 and len(combos) == 1:
            base = dict(zip([p for p, _ in pairs], combos[0]))
            others = [_rebuild(text, start, end, {**base, p: (x, *base[p][1:])})[0]
                      for p in base for x in ACCENTS if x != base[p][0]]
            if not any(vocabulary[_key(w)] for w in others):
                choices[k] = 0
        if k in choices:
            votes.update(cp for r in combos[choices[k]] for cp in r[2])
    for k, (start, end, pairs, combos, built) in enumerate(words):
        known = [vocabulary[_key(w)] for w, _ in built]
        if k not in choices and len(combos) > 1 and max(known) == 0:
            score = [sum(max(votes[cp] for cp in r[2]) for r in c) for c in combos]
            if max(score) > 0 and score.count(max(score)) == 1:
                choices[k] = score.index(max(score))

    out, last = [], 0
    for k, (start, end, pairs, combos, built) in enumerate(words):
        if k in choices:
            word, stop = built[choices[k]]
            out.append(text[last:start] + word)
            last = stop
    out.append(text[last:])
    return "".join(out)


def vocabulary_of(texts: list[str]) -> collections.Counter:
    """Lower-case word counts of the texts that have no broken accent pair."""
    return collections.Counter(w.lower() for t in texts if not has_broken_accents(t)
                               for w in re.findall(r"[^\W\d_]+", t))


# Persona explorer
def proposal_ids_by_anr(cfg: dict) -> dict[str, str]:
    """Swissvotes number (as in the response file) to proposal id, from config/proposals.yaml."""
    out: dict[str, str] = {}
    for p in cfg["proposals"]:
        anr = str(p["swissvotes_anr"])
        if anr in out:
            raise ValueError(f"swissvotes_anr {anr} is used by {out[anr]} and {p['id']}")
        out[anr] = p["id"]
    return out


def build_explorer(personas: pd.DataFrame, records: list[dict], ids_by_anr: dict[str, str],
                   proposal_order: list[str]) -> tuple[dict, dict[str, dict], dict]:
    """The explorer files: persona attributes and, per proposal, answers in the persona order.

    Args:
        personas: The persona file, one row per persona_id.
        records: Lines of the response file (anr, persona_id, raw).
        ids_by_anr: Swissvotes number to proposal id.
        proposal_order: Proposal ids in the order of the dashboard.

    Returns:
        The personas.json content, the content of each <proposal>.json, and counts for the log.

    Raises:
        ValueError: For a duplicate answer, an unknown persona or a proposal not in the config.
    """
    if not personas["persona_id"].is_unique:
        raise ValueError("persona_id is not unique in the persona file")
    index = {pid: i for i, pid in enumerate(personas["persona_id"])}
    n = len(index)
    answers = {pid: {"yes_probability": [None] * n, "reason": [None] * n} for pid in proposal_order}
    parsed = []
    stats = {"answers": 0, "unparseable": 0, "broken": 0, "repaired": 0, "not_repaired": 0}
    for r in records:
        anr = str(r["anr"])
        if ids_by_anr.get(anr) not in answers:
            raise ValueError(f"answer for unknown proposal anr {anr}")
        if r["persona_id"] not in index:
            raise ValueError(f"answer for unknown persona {r['persona_id']}")
        try:
            a = parse_answer(r["raw"])
        except ValueError:
            stats["unparseable"] += 1
            continue
        parsed.append((ids_by_anr[anr], index[r["persona_id"]], a))

    vocabulary = vocabulary_of([a["reason"] for _, _, a in parsed])
    for pid, i, a in parsed:
        target = answers[pid]
        if target["reason"][i] is not None:
            raise ValueError(f"two answers for persona {personas['persona_id'].iloc[i]} on {pid}")
        reason = a["reason"]
        if has_broken_accents(reason):
            stats["broken"] += 1
            reason = repair_accents(reason, vocabulary)
            stats["not_repaired" if has_broken_accents(reason) else "repaired"] += 1
        p = round(a["p_yes"] * 100, 1)
        target["yes_probability"][i] = int(p) if p == int(p) else p
        target["reason"][i] = reason
        stats["answers"] += 1
    stats["missing"] = n * len(proposal_order) - stats["answers"]

    attributes = {
        "personas_file": PERSONAS_FILE.as_posix(),
        "responses_file": RESPONSES_FILE.as_posix(),
        "fields": PERSONA_FIELDS,
        "proposals": [{"id": pid, "file": f"{pid}.json"} for pid in proposal_order],
        "personas": personas[PERSONA_FIELDS].fillna("").astype(str).values.tolist(),
    }
    files = {pid: {"proposal": pid, **answers[pid]} for pid in proposal_order}
    return attributes, files, stats


def write_explorer(out_dir: Path, cfg: dict) -> None:
    """Build the explorer files of the official run and write them to out_dir."""
    personas = pd.read_csv(PERSONAS_FILE, dtype=str, keep_default_na=False)
    records = [json.loads(line) for line in RESPONSES_FILE.open(encoding="utf-8") if line.strip()]
    order = [p["id"] for p in sorted(cfg["proposals"], key=lambda x: x["order"])]
    attributes, files, stats = build_explorer(personas, records, proposal_ids_by_anr(cfg), order)

    out_dir.mkdir(parents=True, exist_ok=True)
    written = {"personas.json": attributes} | {f"{pid}.json": f for pid, f in files.items()}
    for name, content in written.items():
        path = out_dir / name
        path.write_text(json.dumps(content, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        size = path.stat().st_size
        print(f"wrote {path} ({size / 1000:.0f} kB){'  WARNING: above 1 MB' if size > MAX_FILE_BYTES else ''}")
    print(f"persona explorer: {len(personas)} personas, {stats['answers']} answers, "
          f"{stats['unparseable']} unparseable, {stats['missing']} missing")
    print(f"accent repair: {stats['broken']} reasons with double-encoded accents, {stats['repaired']} repaired, "
          f"{stats['not_repaired']} not fully repaired (the undecided pairs are left as written)")


# ---------------------------------------------------------------- method and findings page

OUT = Path("outputs")
RESEARCH = OUT / "research"
INITIATIVES = {"677", "680", "681", "686", "688", "689"}   # the six initiatives among the nine backtest votes
# research candidates shown on the method page: file, row key, and whether the gain is on 2005 to 2017
IDEA_FILES = [
    ("yes_candidates.csv", ["smi_r12", "smi_r3", "jobless", "consumer_sentiment", "council_of_states", "signature_speed",
                            "n_proposals", "proposals_x_parliament", "government_camp", "time_trend", "turnout_upper_bound"]),
    ("categories.csv", ["no_policy_fields", "second_level", "all_assigned_fields", "field_x_initiative", "field_x_federal_council"]),
    ("sponsor_complexity.csv", ["sponsor_camp", "sponsor_camp_initiatives", "complexity_fields", "complexity_title"]),
    ("field_shift.csv", ["field_shift", "field_and_form_shift"]),
    ("model_class.csv", ["gradient_boosting"]),
    ("party_splits.csv", ["split_counts", "split_governing", "split_all"]),
    ("proposal_properties.csv", ["coded_money", "coded_all"]),
    ("structure.csv", ["S1_party_specific", "S2_coalition_pattern", "S3_recency", "S4_national_model", "S1_S2", "S1_S2_S3"]),
    ("neural_network.csv", ["network_small", "network_medium"]),
    ("combined.csv", ["A_picked_on_2005_2017"]),
]


def build_posthoc(order: list[str], anr_to_id: dict[str, str]) -> dict:
    """Checks run after the vote (docs/posthoc_analysis.md), read from outputs/posthoc_* and predictions/post_hoc/.

    Post hoc only: nothing here is a prediction, and the frozen file is not touched.
    """
    r1 = lambda x: round(float(x), 1)
    by_id = lambda df: df.assign(id=df["anr"].map(anr_to_id)).set_index("id")
    # the official prompt on one third of the personas, with and without recommendations
    nr = by_id(pd.read_csv("predictions/post_hoc/silicon_norecs_v4_sonnet.csv", dtype={"anr": str}))
    n_norecs = len(pd.read_csv("data/processed/personas_posthoc_norecs.csv", keep_default_na=False))
    norecs = {"personas": int(n_norecs),
              "rows": [{"id": i, "result": r1(nr.at[i, "result"]), "with_recs": r1(nr.at[i, "with_recs"]),
                        "no_recs": r1(nr.at[i, "no_recs"]), "neutral": r1(nr.at[i, "no_recs_neutral"])} for i in order],
              "miss": {k: r1(nr[c].abs().mean()) for k, c in (("with_recs", "error_with_recs"), ("no_recs", "error_no_recs"),
                                                             ("neutral", "error_no_recs_neutral"))}}
    # the language model without a persona: percent of the answers that say yes
    bl = pd.read_csv(OUT / "posthoc_baseline_sonnet.csv", dtype={"anr": str})
    wide = by_id(bl.pivot(index="anr", columns="version", values="yes_share").reset_index())
    baseline = {"answers": int(bl["n"].min()),
                "rows": [{"id": i, "with_recs": r1(wide.at[i, "with_recs"]), "no_recs": r1(wide.at[i, "no_recs"]),
                          "neutral": r1(wide.at[i, "no_recs_neutral"])} for i in order]}
    # gaps between groups: simulated voters against the LeeWas post-vote survey
    gp = pd.read_csv(OUT / "posthoc_group_gaps.csv", dtype={"anr": str})
    # mean of the absolute gaps over the proposals, from the rows per proposal (the file's own mean row is already rounded)
    mean = gp[gp["anr"] != "mean |gap|"].set_index("pair")[["silicon_gap", "leewas_gap"]].abs().groupby(level=0).mean()
    one = gp.set_index(["pair", "anr"])
    war = next(a for a, i in anr_to_id.items() if i == "war_materiel")
    gaps = {"rows": [{"key": k, "silicon": r1(mean.at[pair, "silicon_gap"]), "leewas": r1(mean.at[pair, "leewas_gap"])}
                     for k, pair in (("sex", "women minus men"), ("age", "youngest minus oldest"),
                                     ("education", "tertiary minus compulsory school"), ("urban", "urban minus rural"),
                                     ("party", "SP minus SVP"), ("left_right", "left minus right"))],
            "war_sex": {"silicon": r1(abs(one.at[("women minus men", war), "silicon_gap"])),
                        "leewas": r1(abs(one.at[("women minus men", war), "leewas_gap"]))}}
    gr = pd.read_csv(OUT / "posthoc_groups.csv", dtype={"anr": str})
    fw = next(a for a, i in anr_to_id.items() if i == "fireworks")
    age = gr[(gr["anr"] == fw) & (gr["dim"] == "age_band")]
    gaps["fireworks_age"] = {"silicon_lo": r1(age["silicon_yes"].min()), "silicon_hi": r1(age["silicon_yes"].max()),
                             "leewas_lo": r1(age["leewas_yes"].min()), "leewas_hi": r1(age["leewas_yes"].max())}
    lw = pd.read_csv("data/raw/leewas/real_swiss_voting_data.csv", encoding="utf-8-sig")
    gaps["leewas_answers"] = int(lw[(lw["breakdown"] == "sample") & (lw["category"] == "Total")
                                    & (lw["response_code"] == "n_modelled_responses")]["value"].iloc[0])
    # the age mix of the personas against the electorate, and against people who voted in St. Gallen
    am = pd.read_csv(OUT / "posthoc_age_mix.csv")
    sg = pd.read_csv(OUT / "posthoc_sg_voter_age.csv")
    age_mix = {"rows": [{"band": a.age_band, "electorate": r1(a.electorate_bfs), "personas": r1(a.personas),
                         "weighted": r1(a.personas_turnout_weighted)} for a in am.itertuples()],
               "st_gallen": {"voters": int(sg["voted"].sum()),
                             "rows": [{"band": g.band, "voters": r1(g.voter_share), "weighted": r1(g.personas_turnout_weighted)}
                                      for g in sg.itertuples()]}}
    # what the personas argued on the AHV financing, and what real voters named first
    rs = pd.read_csv(OUT / "posthoc_reasons.csv", dtype={"anr": str})
    ahv = next(a for a, i in anr_to_id.items() if i == "ahv_vat")
    theme = rs[rs["anr"] == ahv].set_index("theme")["all"]
    save = lw[(lw["breakdown"] == "total") & (lw["response_code"] == "save_elsewhere")]["value"]
    reasons = {"pension_decided": r1(theme["13th pension decided, must be paid"]),
               "save_elsewhere": r1(theme["save elsewhere or cut spending"]), "leewas_save_elsewhere": r1(save.iloc[0])}
    # the smaller model on the AHV financing (comparison runs, frozen before the vote)
    ev = pd.read_csv(OUT / "evaluation.csv").set_index(["proposal", "forecast"])
    model_choice = {k: r1(ev.at[("ahv_vat", f), "yes"]) for k, f in (("sonnet", "silicon"), ("haiku_v1", "silicon_haiku_v1"),
                                                                    ("haiku_v3", "silicon_haiku_v3"))}
    return {"norecs": norecs, "baseline": baseline, "gaps": gaps, "age_mix": age_mix, "reasons": reasons,
            "ahv_by_model": model_choice}


def build_method() -> dict:
    """Numbers of the method page, all read from files in outputs/. Text is in web/i18n/method.*.json."""
    r2 = lambda x: round(float(x), 2)
    votes = pd.read_csv("data/processed/votes.csv", dtype={"anr": str}).set_index("anr")
    bt = pd.read_csv(OUT / "poll_backtest.csv", dtype={"anr": str})
    def errors(g: pd.DataFrame) -> dict:
        return {"n": int(len(g)), "poll": r2(g["poll_err"].abs().mean()), "silicon": r2(g["silicon_err"].abs().mean()),
                "model": r2(g["statmodel_err"].abs().mean())}
    backtest = {
        "votes": [{"anr": v.anr, "date": v.date, "title": {"en": v.title, "de": votes.at[v.anr, "title_de"]},
                   "clean": v.group == "clean", "actual": r2(v.actual), "poll": r2(v.poll), "silicon": r2(v.silicon),
                   "model": r2(v.statmodel)} for v in bt.itertuples()],
        "all": errors(bt), "initiatives": errors(bt[bt["anr"].isin(INITIATIVES)]), "clean": errors(bt[bt["group"] == "clean"]),
        "poll_bias": r2(bt["poll_err"].mean()),
    }
    versions = []
    for key, file in (("v1_haiku", "silicon_backtest.csv"), ("v3_haiku", "silicon_backtest_v3.csv"),
                      ("v4_haiku", "silicon_backtest_v4.csv"), ("v4_sonnet", "silicon_backtest_v4_sonnet_turnout.csv")):
        v = pd.read_csv(OUT / file, dtype={"anr": str})
        versions.append({"key": key, "error": r2(v["silicon_err"].abs().mean()), "bias": r2(v["silicon_err"].mean()),
                         "canton_error": r2(v["silicon_canton_mae"].mean())})
    sel = json.loads((OUT / "statmodel_selection.json").read_text())
    test = sel["test_2018_2026"]
    model = {"selection": {"n": sel["selection_2005_2017"]["n"], "error": r2(sel["selection_2005_2017"]["mae"])},
             "test": {"n": test["model"]["n"], "error": r2(test["model"]["mae"]), "outcome_hit": r2(100 * test["model"]["outcome_hit"]),
                      "baseline_legal_form": r2(test["baseline_legal_form"]["mae"]), "baseline_camp": r2(test["baseline_camp"]["mae"])}}
    ideas = []
    for file, keys in IDEA_FILES:
        t = pd.read_csv(RESEARCH / file).set_index("candidate")
        ideas += [{"key": k, "gain_2005_2017": r2(t.at[k, "sel_gain"]), "gain_2018_2026": r2(t.at[k, "test_gain"])} for k in keys]
    media = pd.read_csv(RESEARCH / "media_correction.csv").set_index("candidate")
    ideas += [{"key": f"media_{k}", "gain_2005_2017": None, "gain_2018_2026": r2(media.at[k, "gain"])} for k in ("tone", "coverage")]
    econ = pd.read_csv(RESEARCH / "economy_correlations.csv")
    tm = pd.read_csv(RESEARCH / "turnout_models.csv").set_index("model")
    te = pd.read_csv(RESEARCH / "turnout_effect.csv").set_index("type")
    turnout = {
        "dates": int(tm.at["structure_media_max (trained from 2013)", "n_dates"]),
        "baseline_error": r2(tm.at["structure_media_max (trained from 2013)", "baseline_mae"]),
        "without_media": r2(tm.at["structure (trained from 2013)", "mae"]),
        "with_media": r2(tm.at["structure_media_max (trained from 2013)", "mae"]),
        "effect": [{"type": k, "n": int(te.at[k, "n"]), "yes_points_per_turnout_point": r2(te.at[k, "yes_points_per_turnout_point"])}
                   for k in ("popular_initiative", "optional_referendum", "mandatory_referendum")],
    }
    # the vote of 29 November: frozen forecasts against the official result (src.evaluate)
    ev = pd.read_csv(OUT / "evaluation.csv")
    evs = pd.read_csv(OUT / "evaluation_summary.csv")
    order = [p["id"] for p in sorted(yaml.safe_load(Path("config/proposals.yaml").read_text())["proposals"], key=lambda x: x["order"])]
    one = ev.drop_duplicates("proposal").set_index("proposal")
    wide = ev.pivot(index="proposal", columns="forecast", values="yes")
    evaluation = {
        "proposals": [{"id": pid, "result": r2(one.at[pid, "result"]), "accepted": bool(one.at[pid, "accepted"]),
                       "silicon": r2(wide.at[pid, "silicon"]), "model": r2(wide.at[pid, "model"]), "poll": r2(wide.at[pid, "poll"])}
                      for pid in order],
        "forecasts": [{"key": e.forecast, "frozen": bool(e.frozen), "miss": r2(e.mean_abs_error), "largest": r2(e.largest_miss),
                       "outcomes_right": int(e.outcomes_right), "proposals": int(e.proposals),
                       "inside_range": None if pd.isna(e.inside_range) else int(e.inside_range)} for e in evs.itertuples()],
    }
    # the simulated voters by how long before the language model's knowledge cutoff the vote was
    per = pd.read_csv(OUT / "silicon_backtest_by_period.csv")
    by_period = [{"key": k, "votes": int(r.votes), "silicon": r2(r.silicon_mae), "model": r2(r.model_mae)}
                 for k, r in zip(("old", "recent", "after_cutoff"), per.itertuples())]
    # the floor of a model built on recommendations
    fl = pd.read_csv(RESEARCH / "coalition_floor.csv").iloc[0]
    pat = pd.read_csv(RESEARCH / "coalition_patterns.csv").head(4)
    floor = {"votes": int(fl["votes"]), "spread": r2(fl["mean_distance_from_own_pattern_mean_with_hindsight"]),
             "correlation": r2(fl["correlation_official_with_pattern_mean"]),
             "patterns": [{"key": r.pattern, "votes": int(r.votes), "mean": r2(r.mean_yes), "lowest": r2(r.lowest), "highest": r2(r.highest)}
                          for r in pat.itertuples()]}
    # a model that sees the poll, forward in time
    pm = pd.read_csv(OUT / "poll_model" / "summary.csv").set_index("variant")
    poll_model = {"proposals": int(pm["n"].iloc[0]), "without_poll": r2(pm.at["official model", "mae"]),
                  "raw_poll": r2(pm.at["P1 second poll", "mae"]), "poll_corrected": r2(pm.at["P2 poll recalibrated", "mae"]),
                  "model_with_poll": r2(pm.at["P4 model with poll and trend", "mae"])}
    personas = pd.read_csv("data/processed/personas_final_v4.csv", keep_default_na=False)
    cost = pd.read_csv(OUT / "cost_log.csv")
    anr_to_id = {str(p["swissvotes_anr"]): p["id"] for p in yaml.safe_load(Path("config/proposals.yaml").read_text())["proposals"]}
    return {
        "posthoc": build_posthoc(order, anr_to_id),
        "backtest": backtest, "silicon_versions": versions, "model": model, "ideas": ideas,
        "economy": [{"series": e.series, "with_government": r2(e.corr_with_share_voting_with_federal_council),
                     "with_model_error": r2(e.corr_with_official_model_error), "n_votes": int(e.n_votes),
                     "n_dates": int(e.n_dates)} for e in econ.itertuples()],
        "turnout": turnout, "evaluation": evaluation, "by_period": by_period, "floor": floor, "poll_model": poll_model,
        "facts": {"personas": int(len(personas)), "cantons": int(personas["canton"].nunique()),
                  "persona_api_cost_usd": r2(cost["cumulative_usd"].iloc[-1]), "ideas_tested": len(ideas)},
    }


def write_method() -> None:
    (WEB / "method.json").write_text(json.dumps(build_method(), indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {WEB / 'method.json'}")


# ---------------------------------------------------------------- fresh styles and scripts after a deploy

ASSET_REF = re.compile(r'(?P<attr>href|src)="(?P<path>[^"?]+\.(?:css|js))(?:\?v=[0-9a-f]+)?"')


def stamp_assets(site: Path) -> int:
    """Write a version into every link to a style sheet or script of ours: styles.css?v=<hash>.

    Browsers keep style sheets and scripts for a while. Without a version, a reader can get the
    new page with the old script after a deploy. The version is the start of the file's SHA-256,
    so it changes exactly when the file changes.

    Args:
        site: The folder that is served (web/).

    Returns:
        The number of HTML files that changed.
    """
    import hashlib

    changed = 0
    for page in sorted(site.glob("*.html")) + sorted(site.glob("*/*.html")):
        def stamp(m: re.Match) -> str:
            target = (page.parent / m["path"]).resolve()
            if not target.is_file():
                raise ValueError(f"{page}: {m['path']} does not exist")
            return f'{m["attr"]}="{m["path"]}?v={hashlib.sha256(target.read_bytes()).hexdigest()[:10]}"'
        old_text = page.read_text()
        new_text = ASSET_REF.sub(stamp, old_text)
        if new_text != old_text:
            page.write_text(new_text)
            changed += 1
    return changed


def main() -> None:
    ap = argparse.ArgumentParser(description="Write the JSON files the web pages read.")
    ap.add_argument("--personas-preview", type=Path, metavar="DIR",
                    help="copy web/ to DIR and write the persona explorer data there (DIR outside web/)")
    args = ap.parse_args()
    cfg = yaml.safe_load(Path("config/proposals.yaml").read_text())

    if args.personas_preview:
        dest, web = args.personas_preview.resolve(), WEB.parent.resolve()
        if dest == web or web in dest.parents:
            raise SystemExit("the preview directory must be outside web/: everything in web/ goes live")
        shutil.copytree(web, dest, dirs_exist_ok=True)
        write_explorer(dest / "data" / "personas", cfg)
        print(f"preview: serve {dest} and open personas.html")
        return

    bfs = {v["vorlagenId"]: {t["langKey"]: t["text"] for t in v["vorlagenTitel"]}
           for v in json.loads(BFS.read_text())["schweiz"]["vorlagen"]}

    # Compact names for buttons and tables: the Confederation's short name in German; in English,
    # where no official short name exists, the short English title of Swissvotes (titel_kurz_e).
    swissvotes = pd.read_csv("data/processed/votes.csv", dtype={"anr": str}).set_index("anr")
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
            "short": {lang: p["short_official"][lang] for lang in LANGS if lang in p["short_official"]},
            "compact": {"de": p["short_official"]["de"], "en": swissvotes.at[str(p["swissvotes_anr"]), "title_en"]},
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
    write_method()
    print(f"stamped styles and scripts in {stamp_assets(WEB.parent)} HTML files")
    if FROZEN.exists():
        shutil.copyfile(FROZEN, WEB / "frozen.json")
        print(f"copied {FROZEN} -> {WEB / 'frozen.json'}")
        write_explorer(WEB / "personas", cfg)
    else:
        print("no frozen predictions yet: the dashboard shows the pending state and the persona explorer stays closed")


if __name__ == "__main__":
    main()
