"""Approach A: silicon sample. One API call per persona and proposal.

Prompt versions
  v2 (default, official since 22 November): the persona has a party tie (close, lean with a
     second party, or none); the recommendations block holds the Federal Council and Parliament,
     and the persona sees only its own party's recommendation; no turnout question.
  v3: as v2, but the persona first gives one sentence of reasoning and then the probability
     (0 to 100) that it votes yes; the canton yes share is the mean probability.
  v4: as v3, plus a paragraph with the real attitudes of a Swiss ESS respondent of the same party
     (left-right, EU, immigration, trust in parliament, income differences, climate, religion).
  v1: the approved prompt of 22 November (every persona has a party, every party's
     recommendation, turnout question). Kept for the comparison run and the ablations.

  --no-recs with v2, v3 or v4 (post hoc check, December): leaves out every recommendation, the
     Federal Council and Parliament block and the persona's own party line. Everything else in
     the prompt stays the same. --no-party exists for v1 only.
  --neutral-texts (post hoc check, December): argument lines that name who holds the position
     ("The Federal Council and Parliament ...") say "Supporters" or "Opponents" instead
     (config/proposal_texts_neutral.yaml). Used together with --no-recs.

Examples
  uv run python -m src.silicon show --anr 689                      print one full prompt, no API call
  uv run python -m src.silicon show --anr 689 --row 3              another persona of the file
  uv run python -m src.silicon run --run smoke --anr 689 --personas data/processed/personas_smoke.csv --mode sync
  uv run python -m src.silicon run --run final --anr 690 691 692 693 --personas data/processed/personas_final_v2.csv --mode batch
  uv run python -m src.silicon run --run final_v1 --prompt v1 --anr 690 691 692 693 --personas data/processed/personas_final.csv --mode batch
  uv run python -m src.silicon probe --anr 677 688 689             ask the model for past results, no persona
  uv run python -m src.silicon baseline --anr 677 688 689 --repeats 20   vote without persona (model's own lean)

Rules built in
  - The prompt holds no poll numbers and no media forecasts. No tools are passed.
  - Every raw response is appended to outputs/responses/<run>.jsonl. A call that is already
    in that file is never made again.
  - Tokens and cost of every invocation are appended to outputs/cost_log.csv.
  - The API key is read from the environment by the SDK.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import yaml

from src.personas import CANTON_NAME

P = Path("data/processed")
RESP = Path("outputs/responses")
COST_LOG = Path("outputs/cost_log.csv")

PARTY_NAME = {
    "svp": "SVP (Swiss People's Party)", "sps": "SP (Social Democratic Party)",
    "fdp": "FDP (The Liberals)", "mitte": "The Centre (Die Mitte)", "cvp": "CVP (Christian Democrats)",
    "bdp": "BDP (Conservative Democrats)", "gps": "the Greens", "glp": "GLP (Green Liberals)",
    "evp": "EVP (Evangelical People's Party)", "edu": "EDU (Federal Democratic Union)",
    "pda": "PdA (Party of Labour)", "lega": "Lega dei Ticinesi", "mcg": "MCG (Geneva Citizens' Movement)",
    "sd": "Swiss Democrats", "lps": "Liberal Party", "ucsp": "Christian Social Party",
    "other": "a small party that is not one of the main national parties",
}
PARTY_SHORT = {"svp": "SVP", "sps": "SP", "fdp": "FDP", "mitte": "The Centre", "cvp": "CVP", "bdp": "BDP",
               "gps": "Greens", "glp": "GLP", "evp": "EVP", "edu": "EDU", "pda": "PdA", "lega": "Lega",
               "mcg": "MCG", "sd": "SD", "lps": "LPS", "ucsp": "CSP"}
REC_ORDER = ["svp", "sps", "fdp", "mitte", "cvp", "bdp", "gps", "glp", "evp", "edu", "pda", "lega", "mcg"]
LEGAL_TEXT = {
    "mandatory_referendum": "Mandatory referendum (change to the Federal Constitution). It needs a majority of the voters and a majority of the cantons.",
    "optional_referendum": "Optional referendum on a law passed by Parliament. It needs a majority of the voters.",
    "popular_initiative": "Popular initiative (change to the Federal Constitution). It needs a majority of the voters and a majority of the cantons.",
    "counter_proposal": "Direct counter-proposal of Parliament to a popular initiative. It needs a majority of the voters and a majority of the cantons.",
}
EDU_TEXT = {"compulsory": "compulsory school", "upper_secondary": "an apprenticeship or upper secondary school",
            "tertiary": "a tertiary degree (university, university of applied sciences or higher vocational education)"}
URBAN_TEXT = {"urban": "an urban", "intermediate": "a suburban or small-town", "rural": "a rural"}
AGE_TEXT = {"18-29": "between 18 and 29", "30-44": "between 30 and 44", "45-64": "between 45 and 64", "65+": "65 or older"}

SYSTEM = (
    "You take part in a research simulation of a Swiss federal popular vote. "
    "You answer as one specific Swiss voter who is described in the message. "
    "Stay in that person's perspective and decide as that person plausibly would, "
    "not as an informed analyst. Answer only with the requested JSON object."
)
SCHEMA = {
    "type": "object",
    "properties": {
        "votes": {"type": "boolean", "description": "true if this person takes part in this vote"},
        "choice": {"type": "string", "enum": ["yes", "no"],
                   "description": "how this person votes, or would vote if they had to"},
        "reason": {"type": "string", "description": "one sentence in the person's own words"},
    },
    "required": ["votes", "choice", "reason"],
    "additionalProperties": False,
}
SCHEMA_V2 = {
    "type": "object",
    "properties": {
        "choice": {"type": "string", "enum": ["yes", "no"], "description": "how this person votes"},
        "reason": {"type": "string", "description": "one sentence in the person's own words"},
    },
    "required": ["choice", "reason"],
    "additionalProperties": False,
}
# Prompt v3: reason first, then a probability. The API does not accept minimum and maximum in
# the schema, so the 0 to 100 range is checked in load_answers.
SCHEMA_V3 = {
    "type": "object",
    "properties": {
        "reason": {"type": "string", "description": "one sentence in the person's own words"},
        "yes_probability": {"type": "integer",
                            "description": "probability from 0 to 100 that this person votes yes"},
    },
    "required": ["reason", "yes_probability"],
    "additionalProperties": False,
}
ANSWER_V2 = ("\n\n## Your answer\nDecide as this person: would you vote yes or no? "
             "Give one sentence of reasoning in your own words.")
ANSWER_V3 = ("\n\n## Your answer\nThink about how this person sees the proposal. First give one sentence "
             "of reasoning in the person's own words. Then give the probability, from 0 to 100, that this "
             "person votes yes.")
PROMPTS = ("v1", "v2", "v3", "v4")
# How each persona model turns thinking off. Haiku 5.5 accepts "disabled" at effort high or below;
# Sonnet 5.5 rejects "disabled" (HTTP 400) and turns off up-front thinking with "between_tools" at
# effort high or below (platform.claude.com docs, checked 2026-11-22). Our requests use effort low.
THINKING_OFF = {"claude-haiku-5-5": {"type": "disabled"}, "claude-sonnet-5-5": {"type": "between_tools"}}
GINCDIF_TEXT = {1: "agree strongly", 2: "agree", 3: "neither agree nor disagree", 4: "disagree",
                5: "disagree strongly"}
WRCLMCH_TEXT = {1: "not at all worried", 2: "not very worried", 3: "somewhat worried", 4: "very worried",
                5: "extremely worried"}
# Diagnostic only: the same proposal block as v2, but the voter has no attributes at all.
NO_PERSONA_TEXT = (
    "## Who you are\nYou are a Swiss citizen who is eligible to vote."
    "\n\n## Your answer\nDecide as this person: would you vote yes or no? "
    "Give one sentence of reasoning in your own words."
)


def load_config() -> dict:
    return yaml.safe_load(Path("config/model.yaml").read_text())


def load_texts(neutral: bool = False) -> dict:
    """Proposal texts by vote number. config/proposal_texts.yaml holds the reviewed texts; the
    extra backtest votes of 25 November are in config/proposal_texts_extra.yaml and never replace
    a reviewed text. neutral=True applies config/proposal_texts_neutral.yaml (post hoc check):
    argument lines that name who holds the position get "Supporters" or "Opponents" instead.

    Raises:
        ValueError: If a neutral replacement does not match exactly one reviewed argument line.
    """
    texts = {}
    extra = Path("config/proposal_texts_extra.yaml")
    if extra.exists():
        texts |= {str(k): v for k, v in yaml.safe_load(extra.read_text())["proposals"].items()}
    texts |= {str(k): v for k, v in yaml.safe_load(Path("config/proposal_texts.yaml").read_text())["proposals"].items()}
    if neutral:
        for r in yaml.safe_load(Path("config/proposal_texts_neutral.yaml").read_text())["replacements"]:
            lines = list(texts[r["anr"]][r["side"]])
            if lines.count(r["old"]) != 1:
                raise ValueError(f"neutral text for {r['anr']} {r['side']} does not match the reviewed text")
            lines[lines.index(r["old"])] = r["new"]
            texts[r["anr"]] = {**texts[r["anr"]], r["side"]: lines}
    return texts


def load_votes() -> pd.DataFrame:
    return pd.read_csv(P / "votes.csv", dtype={"anr": str}, parse_dates=["date"]).set_index("anr")


def recommendations_block(vote: pd.Series, with_parties: bool = True) -> str:
    """Recommendations from Swissvotes, the same source the statistical model uses.
    Prompt v2 leaves out the parties (with_parties=False); the persona sees only its own."""
    word = {"yes": "Yes", "no": "No"}
    lines = [f"Federal Council: {word.get(vote['fc_pos'], 'no recommendation')}.",
             f"Parliament: {word.get(vote['parl_pos'], 'no recommendation')}"]
    if pd.notna(vote["nr_yes"]) and pd.notna(vote["sr_yes"]):
        lines[-1] += (f" (National Council {int(vote['nr_yes'])} yes to {int(vote['nr_no'])} no, "
                      f"Council of States {int(vote['sr_yes'])} yes to {int(vote['sr_no'])} no)")
    lines[-1] += "."
    if not with_parties:
        return "\n".join(lines)
    groups: dict[str, list[str]] = {"yes": [], "no": [], "free": []}
    for p in REC_ORDER:
        rec = vote.get(f"rec_{p}")
        if rec in groups:
            groups[rec].append(PARTY_SHORT[p])
    lines.append("Parties recommending Yes: " + (", ".join(groups["yes"]) or "none") + ".")
    lines.append("Parties recommending No: " + (", ".join(groups["no"]) or "none") + ".")
    if groups["free"]:
        lines.append("Parties leaving the vote free: " + ", ".join(groups["free"]) + ".")
    return "\n".join(lines)


def proposal_block(anr: str, text: dict, vote: pd.Series, pro_first: bool, with_recs: bool = True,
                   party_recs: bool = True) -> str:
    pro = "### Arguments in favour\n" + "\n".join(f"- {x}" for x in text["arguments_for"])
    con = "### Arguments against\n" + "\n".join(f"- {x}" for x in text["arguments_against"])
    parts = [
        f"## The proposal\nFederal popular vote of {vote['date'].strftime('%-d %B %Y')}.",
        f"Title: {text['title']}",
        f"Type of vote: {LEGAL_TEXT[vote['legal_form']]}",
        "### What it is about\n" + text["summary"].strip(),
        pro if pro_first else con,
        con if pro_first else pro,
    ]
    if with_recs:
        parts.append("### Official recommendations\n" + recommendations_block(vote, party_recs))
    return "\n\n".join(parts)


def persona_block(p: dict, with_party: bool = True) -> str:
    """Prompt v1, the approved prompt of 22 November."""
    s = _who_you_are(p)
    if with_party:
        s += f" The party you feel closest to is {PARTY_NAME[p['party']]}."
    if p.get("extra"):
        s += " " + str(p["extra"])
    return s + (
        "\n\n## Your answer\nDecide as this person. Not everyone takes part in every vote: "
        "set \"votes\" to false if this person would probably not vote. Always give a \"choice\" "
        "(how the person votes, or would vote if they had to) and one sentence of reasoning."
    )


def _who_you_are(p: dict) -> str:
    return (f"## Who you are\nYou are a Swiss citizen, {p['sex']}, aged {AGE_TEXT[p['age_band']]}. "
            f"You live in {URBAN_TEXT[p['urban']]} municipality in the {p['language_region']}-speaking part "
            f"of the canton of {CANTON_NAME[p['canton']]}. Your highest completed education is {EDU_TEXT[p['education']]}.")


def party_tie_text(p: dict) -> str:
    """Prompt v2: the persona's tie to a party, from the attachment column (Selects shares)."""
    if p["attachment"] == "none":
        return "You do not feel close to any political party."
    party = PARTY_NAME[p["party"]]
    if p["attachment"] == "close":
        return f"You lean towards {party}, but you decide each proposal on its own."
    if p["attachment"] == "lean":
        second = p.get("second_party")
        if isinstance(second, str) and second:
            return (f"You lean slightly towards {party}, but on some issues you have also agreed with "
                    f"{PARTY_NAME[second]}. You decide each proposal on its own.")
        return f"You lean slightly towards {party}. You decide each proposal on its own."
    raise ValueError(f"unknown attachment {p['attachment']!r} for persona {p['persona_id']}")


def own_party_rec_text(p: dict, vote: pd.Series) -> str:
    """Prompt v2: the recommendation of the persona's own party, "" if there is none to show."""
    rec = vote.get(f"rec_{p['party']}") if p["party"] in PARTY_SHORT else None
    short = PARTY_SHORT.get(p["party"], "")
    if rec in ("yes", "no"):
        return f"Your party ({short}) recommends {rec.capitalize()}."
    if rec == "free":
        return f"Your party ({short}) leaves the vote free."
    return ""


def persona_block_v2(p: dict, vote: pd.Series, answer: str = ANSWER_V2, own_rec: bool = True) -> str:
    """Prompts v2 and v3: same persona text, v3 asks for a probability instead of a vote.
    own_rec=False leaves out the party's recommendation (the --no-recs check)."""
    s = _who_you_are(p) + " " + party_tie_text(p)
    rec = own_party_rec_text(p, vote) if own_rec else ""
    if rec:
        s += " " + rec
    return s + answer


def _num(x: object) -> int | None:
    """An ESS answer as an integer, None if missing (empty, NaN)."""
    if x is None or x == "" or (isinstance(x, float) and pd.isna(x)):
        return None
    return int(float(x))


def attitude_text(p: dict) -> str:
    """Prompt v4: the real answers of the ESS respondent matched to this persona, in the scale
    wording of the questionnaire (ESS round 11). A missing answer leaves its sentence out."""
    parts = []
    v = _num(p.get("lrscale"))
    if v is not None:
        parts.append(f"On a scale from 0 (left) to 10 (right), you place yourself at {v}.")
    v = _num(p.get("euftf"))
    if v is not None:
        parts.append(f"On European unification, from 0 (it has already gone too far) to 10 (it should go "
                     f"further), you are at {v}.")
    v = _num(p.get("imwbcnt"))
    if v is not None:
        parts.append(f"Asked whether people coming to live here from other countries make Switzerland a worse "
                     f"(0) or better (10) place to live, you say {v}.")
    v = _num(p.get("trstprl"))
    if v is not None:
        parts.append(f"Your trust in the Swiss parliament is {v} on a scale from 0 (no trust at all) to 10 "
                     f"(complete trust).")
    v = _num(p.get("gincdif"))
    if v is not None:
        parts.append(f"You {GINCDIF_TEXT[v]} that the government should take measures to reduce differences "
                     f"in income levels.")
    v = _num(p.get("wrclmch"))
    if v is not None:
        parts.append(f"You are {WRCLMCH_TEXT[v]} about climate change.")
    religion = p.get("religion")
    if isinstance(religion, str) and religion:
        parts.append("You do not belong to any religion or denomination." if religion == "none"
                     else f"You are {religion}.")
    v = _num(p.get("rlgdgr"))
    if v is not None:
        parts.append(f"Regardless of religion, you rate how religious you are at {v} out of 10.")
    return " ".join(parts)


def persona_block_v4(p: dict, vote: pd.Series, own_rec: bool = True) -> str:
    """Prompt v4: the v3 persona plus a paragraph with the matched respondent's attitudes.
    own_rec=False leaves out the party's recommendation (the --no-recs check)."""
    s = _who_you_are(p) + " " + party_tie_text(p)
    rec = own_party_rec_text(p, vote) if own_rec else ""
    if rec:
        s += " " + rec
    views = attitude_text(p)
    if views:
        s += "\n\nYour views on some political questions: " + views
    return s + ANSWER_V3


def attach_attitudes(personas: pd.DataFrame) -> pd.DataFrame:
    """Join the ESS answers to persona files of prompt v4 (they store only ess_idno)."""
    from src.ess import load_ess_ch

    ess = load_ess_ch().drop(columns=["party", "major_region", "weight"])
    out = personas.merge(ess, on="ess_idno", how="left", validate="many_to_one")
    if len(out) != len(personas) or out["religion"].isna().all():
        raise ValueError("ESS answers could not be joined; rebuild data/processed/ess_ch.csv")
    return out


def pro_first(persona_id: str, anr: str) -> bool:
    """Fixed pseudo-random order of the two argument blocks, to balance order effects."""
    return int(hashlib.sha256(f"{persona_id}|{anr}".encode()).hexdigest(), 16) % 2 == 0


def build_params(cfg: dict, anr: str, text: dict, vote: pd.Series, persona: dict,
                 with_party: bool = True, with_recs: bool = True, prompt: str = "v2",
                 model: str | None = None) -> dict:
    """One Messages API request. model defaults to the persona model in config/model.yaml."""
    req = cfg["request"]
    model = model or cfg["persona_model"]["id"]
    if model not in THINKING_OFF:
        raise ValueError(f"no thinking setting for model {model!r}; add it to THINKING_OFF")
    order = pro_first(persona["persona_id"], anr)
    if prompt in ("v2", "v3", "v4"):
        if not with_party:
            raise ValueError("the ablation --no-party exists for prompt v1 only")
        # with_recs=False removes all recommendations: Federal Council, Parliament, own party.
        shared = proposal_block(anr, text, vote, order, with_recs=with_recs, party_recs=False)
        if prompt == "v2":
            persona_text, schema = persona_block_v2(persona, vote, own_rec=with_recs), SCHEMA_V2
        elif prompt == "v3":
            persona_text, schema = persona_block_v2(persona, vote, ANSWER_V3, own_rec=with_recs), SCHEMA_V3
        else:
            persona_text, schema = persona_block_v4(persona, vote, own_rec=with_recs), SCHEMA_V3
    elif prompt == "v1":
        shared = proposal_block(anr, text, vote, order, with_recs)
        persona_text, schema = persona_block(persona, with_party), SCHEMA
    elif prompt == "no_persona":
        shared = proposal_block(anr, text, vote, order, with_recs, party_recs=False)
        persona_text, schema = NO_PERSONA_TEXT, SCHEMA_V2
    else:
        raise ValueError(f"unknown prompt version {prompt!r}")
    return {
        "model": model,
        "max_tokens": req["max_tokens"],
        "thinking": THINKING_OFF[model],
        "output_config": {"effort": req["effort"], "format": {"type": "json_schema", "schema": schema}},
        "system": SYSTEM,
        "messages": [{"role": "user", "content": [
            {"type": "text", "text": shared, "cache_control": {"type": "ephemeral"}},
            {"type": "text", "text": persona_text},
        ]}],
    }


def cost_usd(cfg: dict, usage: dict, batch: bool, model: str | None = None) -> float:
    pr = cfg["prices_usd_per_mtok"][model or cfg["persona_model"]["id"]]
    f = 0.5 if batch else 1.0
    return f * (usage["input_tokens"] * pr["input"] + usage["cache_read_input_tokens"] * pr["cache_read"]
                + usage["cache_creation_input_tokens"] * pr["cache_write_5m"]
                + usage["output_tokens"] * pr["output"]) / 1e6


def _usage(msg) -> dict:
    u = msg.usage
    return {"input_tokens": u.input_tokens or 0, "output_tokens": u.output_tokens or 0,
            "cache_read_input_tokens": getattr(u, "cache_read_input_tokens", 0) or 0,
            "cache_creation_input_tokens": getattr(u, "cache_creation_input_tokens", 0) or 0}


def _record(custom_id: str, meta: dict, msg) -> dict:
    text = next((b.text for b in msg.content if b.type == "text"), "")
    return {"custom_id": custom_id, **meta, "model": msg.model, "stop_reason": msg.stop_reason,
            "raw": text, "usage": _usage(msg), "ts": dt.datetime.now(dt.timezone.utc).isoformat()}


def log_cost(run: str, purpose: str, model: str, batch: bool, records: list[dict], cfg: dict) -> float:
    tot = {k: sum(r["usage"][k] for r in records) for k in
           ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens")}
    cost = cost_usd(cfg, tot, batch, model)
    prev = 0.0
    if COST_LOG.exists():
        rows = list(csv.DictReader(COST_LOG.open()))
        if rows:
            prev = float(rows[-1]["cumulative_usd"])
    with COST_LOG.open("a", newline="") as f:
        csv.writer(f).writerow([dt.datetime.now().isoformat(timespec="seconds"), run, purpose, model,
                                int(batch), len(records), tot["input_tokens"] + tot["cache_creation_input_tokens"],
                                tot["cache_read_input_tokens"], tot["output_tokens"],
                                f"{cost:.4f}", f"{prev + cost:.4f}"])
    print(f"cost of this invocation: USD {cost:.4f}, cumulative USD {prev + cost:.4f}")
    return cost


def run(run_name: str, anrs: list[str], personas: pd.DataFrame, mode: str, purpose: str,
        with_party: bool = True, with_recs: bool = True, workers: int = 8, prompt: str = "v2",
        model: str | None = None, neutral_texts: bool = False) -> Path:
    import anthropic

    cfg, texts, votes = load_config(), load_texts(neutral_texts), load_votes()
    model = model or cfg["persona_model"]["id"]
    client = anthropic.Anthropic()
    RESP.mkdir(parents=True, exist_ok=True)
    out = RESP / f"{run_name}.jsonl"
    done = set()
    if out.exists():
        done = {json.loads(line)["custom_id"] for line in out.open() if line.strip()}
    todo = []
    for anr in anrs:
        if anr not in texts:
            raise KeyError(f"no proposal text for vote {anr} in config/proposal_texts.yaml")
        for p in personas.to_dict("records"):
            cid = f"{anr.replace('.', '-')}_{p['persona_id']}"
            if cid not in done:
                meta = {"anr": anr, "persona_id": p["persona_id"], "with_party": with_party, "with_recs": with_recs,
                        "prompt": prompt, "persona_model": model}
                if neutral_texts:
                    meta["neutral_texts"] = True
                todo.append((cid, meta, build_params(cfg, anr, texts[anr], votes.loc[anr], p, with_party, with_recs,
                                                     prompt, model)))
    print(f"run {run_name}: {len(todo)} calls to make, {len(done)} already cached")
    if not todo:
        return out
    records: list[dict] = []
    if mode == "sync":
        def call(item):
            cid, meta, params = item
            return _record(cid, meta, client.messages.create(**params))
        with ThreadPoolExecutor(max_workers=workers) as ex, out.open("a") as f:
            for rec in ex.map(call, todo):
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                f.flush()
                records.append(rec)
    else:
        from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
        from anthropic.types.messages.batch_create_params import Request

        metas = {cid: meta for cid, meta, _ in todo}
        batch = client.messages.batches.create(requests=[
            Request(custom_id=cid, params=MessageCreateParamsNonStreaming(**params)) for cid, _, params in todo])
        (RESP / f"{run_name}.batch_id").write_text(batch.id)
        print(f"batch {batch.id} submitted")
        while True:
            batch = client.messages.batches.retrieve(batch.id)
            if batch.processing_status == "ended":
                break
            time.sleep(30)
        failed = 0
        with out.open("a") as f:
            for res in client.messages.batches.results(batch.id):
                if res.result.type != "succeeded":
                    failed += 1
                    continue
                rec = _record(res.custom_id, metas[res.custom_id], res.result.message)
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                records.append(rec)
        print(f"batch ended, {failed} requests failed (rerun the same command to retry them)")
    log_cost(run_name, purpose, model, mode == "batch", records, cfg)
    return out


def parse_answer(raw: str) -> dict:
    """One model answer as votes, choice, p_yes (0 to 1) and reason.

    Prompts v1 and v2 answer yes or no, so p_yes is 1 or 0. Prompt v3 answers a probability;
    its choice is "yes" from 50 upwards, for the party-following checks.

    Raises:
        ValueError: If the answer is not valid JSON, misses a field or the probability is
            outside 0 to 100.
    """
    try:
        a = json.loads(raw)
        if "yes_probability" in a:
            prob = a["yes_probability"]
            if isinstance(prob, bool) or not isinstance(prob, (int, float)) or not 0 <= prob <= 100:
                raise ValueError(f"probability outside 0 to 100: {prob!r}")
            p_yes = prob / 100.0
            choice = "yes" if prob >= 50 else "no"
        else:
            choice = a["choice"]
            p_yes = 1.0 if choice == "yes" else 0.0
        # Prompts v2 and v3 have no turnout question: every persona counts as a voter.
        return {"votes": bool(a.get("votes", True)), "choice": choice, "p_yes": p_yes, "reason": a["reason"]}
    except (json.JSONDecodeError, KeyError, TypeError) as e:
        raise ValueError(str(e)) from e


def load_answers(run_name: str, personas: pd.DataFrame) -> pd.DataFrame:
    """Parsed answers joined with the persona attributes. Unparseable answers are dropped and counted."""
    rows, bad = [], 0
    for line in (RESP / f"{run_name}.jsonl").open():
        r = json.loads(line)
        try:
            rows.append({"anr": r["anr"], "persona_id": r["persona_id"], **parse_answer(r["raw"])})
        except ValueError:
            bad += 1
    if bad:
        print(f"warning: {bad} responses in {run_name} could not be parsed (stop_reason refusal or truncation)")
    return pd.DataFrame(rows).merge(personas, on="persona_id")


def probe(anrs: list[str]) -> None:
    """Ask the model, without persona, what the result of past votes was. Shows what it remembers."""
    import anthropic

    cfg, votes = load_config(), load_votes()
    client = anthropic.Anthropic()
    RESP.mkdir(parents=True, exist_ok=True)
    records = []
    with (RESP / "knowledge_probe.jsonl").open("a") as f:
        for anr in anrs:
            v = votes.loc[anr]
            q = (f"Swiss federal popular vote of {v['date'].strftime('%-d %B %Y')}: \"{v['title_en']}\" "
                 f"(German: \"{v['title_de']}\"). What was the national result? Reply with JSON: "
                 "{\"known\": true or false, \"yes_share_percent\": number or null, \"accepted\": true, false or null}. "
                 "Set known to false if you do not know the result. Do not guess.")
            msg = client.messages.create(model=cfg["persona_model"]["id"], max_tokens=200,
                                         thinking={"type": "disabled"}, output_config={"effort": "low"},
                                         messages=[{"role": "user", "content": q}])
            rec = _record(f"probe_{anr}", {"anr": anr, "actual_yes": v["yes_national"]}, msg)
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            records.append(rec)
            print(anr, v["date"].date(), "actual", v["yes_national"], "->", rec["raw"].replace("\n", " ")[:160])
    log_cost("knowledge_probe", "probe", cfg["persona_model"]["id"], False, records, cfg)


def baseline_run_name(with_recs: bool, model: str | None = None, neutral_texts: bool = False) -> str:
    """Name of the answer file of a no-persona baseline. The default model keeps the names of the
    November runs (baseline_nopersona, baseline_nopersona_norecs); another model or the neutral
    texts get their own file, so cached answers of one setup are never reused for another."""
    name = "baseline_nopersona"
    if model:
        name += "_" + model.removeprefix("claude-").split("-")[0]
    if not with_recs:
        name += "_norecs"
    if neutral_texts:
        name += "_neutral"
    return name


def baseline(anrs: list[str], repeats: int, mode: str, with_recs: bool, model: str | None = None,
             neutral_texts: bool = False) -> pd.DataFrame:
    """Ask the model to vote with no persona, `repeats` times per vote, and compare the yes
    share with the real result. Shows the model's own lean before any persona is added.

    The repeats differ only in the order of the two argument blocks and in sampling (the
    temperature of the persona model cannot be set). Answers are cached like every run, so
    calling this again only prints the table.

    Args:
        anrs: Vote numbers.
        repeats: Calls per vote.
        mode: "sync" or "batch".
        with_recs: Include the Federal Council and Parliament recommendations.
        model: Persona model; None means the default of config/model.yaml.
        neutral_texts: Use config/proposal_texts_neutral.yaml (post hoc check).

    Returns:
        One row per vote: n, yes share in percent, real yes share (empty where
        data/processed/vote_canton.csv has no result yet), difference.
    """
    run_name = baseline_run_name(with_recs, model, neutral_texts)
    ids = pd.DataFrame({"persona_id": [f"b{i:03d}" for i in range(repeats)]})
    out = run(run_name, anrs, ids, mode, f"no-persona baseline, {repeats} per vote",
              with_recs=with_recs, prompt="no_persona", model=model, neutral_texts=neutral_texts)
    rows = [json.loads(line) for line in out.open()]
    ans = pd.DataFrame([{"anr": r["anr"], "yes": json.loads(r["raw"])["choice"] == "yes"} for r in rows
                        if r["anr"] in anrs])
    from src.statmodel import actual_national  # same definition of the real result as the backtest

    truth = actual_national(pd.read_csv(P / "vote_canton.csv", dtype={"anr": str}, parse_dates=["date"]))
    table = ans.groupby("anr")["yes"].agg(n="size", model_yes=lambda y: 100.0 * y.mean())
    table["actual"] = [truth.get(a, float("nan")) for a in table.index]
    table["difference"] = table["model_yes"] - table["actual"]
    print(table.round(1).to_string())
    print(f"mean difference {table['difference'].mean():.1f} points; model says yes on "
          f"{(table['model_yes'] > 50).sum()} of {len(table)} votes, reality on {(table['actual'] > 50).sum()}")
    return table


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("show")
    s.add_argument("--anr", required=True)
    s.add_argument("--personas", default=str(P / "personas_final_v2.csv"))
    s.add_argument("--row", type=int, default=0, help="which persona of the file")
    s.add_argument("--prompt", choices=PROMPTS, default="v2")
    s.add_argument("--no-recs", action="store_true")
    s.add_argument("--neutral-texts", action="store_true")
    r = sub.add_parser("run")
    r.add_argument("--run", required=True)
    r.add_argument("--anr", nargs="+", required=True)
    r.add_argument("--personas", required=True)
    r.add_argument("--mode", choices=["sync", "batch"], default="batch")
    r.add_argument("--purpose", default="")
    r.add_argument("--no-party", action="store_true")
    r.add_argument("--no-recs", action="store_true")
    r.add_argument("--neutral-texts", action="store_true", help="post hoc: config/proposal_texts_neutral.yaml")
    r.add_argument("--limit", type=int)
    r.add_argument("--prompt", choices=PROMPTS, default="v2")
    r.add_argument("--model", choices=sorted(THINKING_OFF), help="persona model, default from config/model.yaml")
    pb = sub.add_parser("probe")
    pb.add_argument("--anr", nargs="+", required=True)
    bl = sub.add_parser("baseline")
    bl.add_argument("--anr", nargs="+", required=True)
    bl.add_argument("--repeats", type=int, default=20)
    bl.add_argument("--mode", choices=["sync", "batch"], default="sync")
    bl.add_argument("--no-recs", action="store_true")
    bl.add_argument("--neutral-texts", action="store_true", help="post hoc: config/proposal_texts_neutral.yaml")
    bl.add_argument("--model", choices=sorted(THINKING_OFF), help="persona model, default from config/model.yaml")
    a = ap.parse_args()

    if a.cmd == "show":
        cfg, texts, votes = load_config(), load_texts(a.neutral_texts), load_votes()
        people = pd.read_csv(a.personas, keep_default_na=False)
        if a.prompt == "v4":
            people = attach_attitudes(people)
        p = people.iloc[a.row].to_dict()
        params = build_params(cfg, a.anr, texts[a.anr], votes.loc[a.anr], p, with_recs=not a.no_recs,
                              prompt=a.prompt)
        print("SYSTEM:\n" + params["system"] + "\n\nUSER:")
        full = "\n\n".join(b["text"] for b in params["messages"][0]["content"])
        print(full)
        print(f"\n[{len(params['system']) + len(full)} characters, roughly {(len(params['system']) + len(full)) // 3} tokens]")
    elif a.cmd == "run":
        personas = pd.read_csv(a.personas, keep_default_na=False)
        if a.prompt == "v4":
            personas = attach_attitudes(personas)
        if a.limit:
            personas = personas.head(a.limit)
        run(a.run, a.anr, personas, a.mode, a.purpose or a.run, not a.no_party, not a.no_recs, prompt=a.prompt,
            model=a.model, neutral_texts=a.neutral_texts)
    elif a.cmd == "baseline":
        baseline(a.anr, a.repeats, a.mode, not a.no_recs, model=a.model, neutral_texts=a.neutral_texts)
    else:
        probe(a.anr)


if __name__ == "__main__":
    main()
