// Silicon Switzerland dashboard.
// Reads data/proposals.json (always), data/frozen.json (exists only after the freeze),
// data/results.json (exists only after the vote) and i18n/<language>.json for the interface text.
// No number is written in this file or in the HTML. The file formats are in docs/frontend.md.

const LANGS = ["de", "fr", "it", "en"];
const LOCALE = { de: "de-CH", fr: "fr-FR", it: "it-IT", en: "en-GB" }; // fr-CH and it-CH put a comma after the weekday
const TIME_ZONE = "Europe/Zurich";
const ROWS = ["silicon", "model", "poll"]; // order of the bars in each proposal card
const SOURCES = ["silicon", "model", "result"]; // what the canton map can show

// Canton pixel map: [column, row] of each canton, placed roughly where it lies
const CANTON_GRID = {
  bs: [2, 0], sh: [5, 0], tg: [6, 0],
  ju: [1, 1], bl: [2, 1], so: [3, 1], ag: [4, 1], zh: [5, 1], sg: [6, 1], ar: [7, 1], ai: [8, 1],
  ne: [0, 2], fr: [1, 2], be: [2, 2], lu: [3, 2], zg: [4, 2], sz: [5, 2], gl: [6, 2],
  vd: [1, 3], vs: [2, 3], ow: [3, 3], nw: [4, 3], ur: [5, 3], gr: [6, 3],
  ge: [0, 4], ti: [5, 4],
};
const MAP_LOW = 25; // the colour runs from this yes share ...
const MAP_HIGH = 75; // ... to this one, so differences between cantons stay visible

let meta = null;
let frozen = null;
let frozenHash = null;
let results = null;
let mapProposal = null;
let mapSource = "silicon";

async function getText(path) {
  try {
    const res = await fetch(path, { cache: "no-store" });
    if (!res.ok) return null;
    return await res.text();
  } catch {
    return null;
  }
}

async function getJson(path) {
  const text = await getText(path);
  if (text === null) return null;
  try {
    return JSON.parse(text);
  } catch {
    return null;
  }
}

// SHA-256 of the frozen file exactly as served, computed in the reader's browser
async function sha256(text) {
  if (!globalThis.crypto?.subtle) return null; // only available over https and on localhost
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, "0")).join("");
}

function pickLanguage() {
  const fromUrl = new URLSearchParams(location.search).get("lang");
  if (LANGS.includes(fromUrl)) return fromUrl;
  try {
    const stored = localStorage.getItem("lang");
    if (LANGS.includes(stored)) return stored;
  } catch { /* storage can be blocked, the page works without it */ }
  for (const pref of navigator.languages || [navigator.language || ""]) {
    const short = pref.slice(0, 2).toLowerCase();
    if (LANGS.includes(short)) return short;
  }
  return "en";
}

function fill(template, values) {
  return template.replace(/\{(\w+)\}/g, (_, key) => values[key] ?? "");
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

const clamp = (v) => Math.min(100, Math.max(0, v));
const SVG = "http://www.w3.org/2000/svg";

function svg(tag, attrs, text) {
  const node = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  if (text !== undefined) node.textContent = text;
  return node;
}

// Yes from the left, no from the right; the colour comes from the kind class of a parent
function splitBar(yes, t, fmt, decision) {
  const bar = el("div", "split");
  bar.setAttribute("role", "img");
  const label = fill(t.split_label, { yes: fmt.pct(yes), no: fmt.pct(100 - yes) });
  bar.setAttribute("aria-label", decision ? `${label}. ${decision}` : label);
  const y = el("span", "y");
  y.append(el("b", "", t.yes_word), ` ${fmt.pct0(yes)}`);
  y.style.width = `${clamp(yes)}%`;
  y.setAttribute("aria-hidden", "true");
  const n = el("span", "n");
  n.append(`${fmt.pct0(100 - yes)} `, el("b", "", t.no_word));
  n.setAttribute("aria-hidden", "true");
  bar.append(y, n);
  return bar;
}

// Label on the left, the decision (yes, no, accepted, rejected) centred above the 50 percent line,
// range and error on the right
function barHead(label, decision, metaBox) {
  const head = el("div", "bar-head");
  const mid = el("span", "decision", decision ?? "");
  mid.setAttribute("aria-hidden", "true"); // the bar's own label says it
  head.append(el("span", "", label), mid, metaBox ?? el("span"));
  return head;
}

// Half cantons count half in the canton majority, 23 canton votes in all
const HALF_CANTONS = new Set(["ow", "nw", "bs", "bl", "ar", "ai"]);

// Accepted needs a majority of the voters and, where the proposal needs it, of the cantons.
// Without canton values (the SRG poll) only the voters can be judged.
function accepted(yes, cantons, needsCantons) {
  if (!(yes > 50)) return false;
  if (!needsCantons || !cantons) return true;
  let votes = 0;
  for (const [k, v] of Object.entries(cantons)) if (v > 50) votes += HALF_CANTONS.has(k) ? 0.5 : 1;
  return votes > 11.5;
}
const decide = (isAccepted, t) => (isAccepted ? t.accepted : t.rejected);

// One bar of a proposal card: label, range and error on top, then the bar, then the range bracket
function barRow(key, label, entry, result, needsCantons, t, fmt) {
  const row = el("li", `k-${key}`);
  const metaBox = el("span", "bar-meta");
  const hasRange = Number.isFinite(entry.lo) && Number.isFinite(entry.hi);
  if (hasRange) {
    const range = el("span", "", fill(t.range_short, { lo: fmt.int(entry.lo), hi: fmt.int(entry.hi) }));
    range.setAttribute("aria-hidden", "true");
    metaBox.append(range, el("span", "sr", fill(t.range_label, { lo: fmt.int(entry.lo), hi: fmt.int(entry.hi) })));
  }
  if (result !== null) metaBox.append(el("span", "", fill(t.off_by, { n: fmt.dec(Math.abs(entry.yes - result)) })));
  const decision = decide(accepted(entry.yes, entry.cantons, needsCantons), t);
  row.append(barHead(label, decision, metaBox), splitBar(entry.yes, t, fmt, decision));

  if (hasRange) {
    const whisker = el("div", "whisker");
    whisker.setAttribute("aria-hidden", "true");
    const span = el("span");
    span.style.left = `${clamp(entry.lo)}%`;
    span.style.width = `${clamp(entry.hi) - clamp(entry.lo)}%`;
    whisker.append(span);
    row.append(whisker);
  }
  if (key === "poll" && Number.isFinite(entry.yes_pct)) {
    row.append(el("p", "bar-note", fill(t.poll_raw, {
      yes: fmt.pct0(entry.yes_pct), no: fmt.pct0(entry.no_pct), undecided: fmt.pct0(entry.undecided_pct),
    })));
  }
  return row;
}

function bars(prediction, result, official, needsCantons, t, fmt, dates) {
  const box = el("div");
  const list = el("ul", "bars");
  for (const key of ROWS) {
    const entry = prediction[key];
    if (entry && Number.isFinite(entry.yes)) list.append(barRow(key, t[`legend_${key}`], entry, result, needsCantons, t, fmt));
  }
  // The official result: a red bar once counted, a dashed placeholder until then
  const row = el("li", "k-result");
  // The official outcome from results.json wins; otherwise it is worked out like the predictions
  const decision = result === null ? null
    : decide(typeof official?.accepted === "boolean" ? official.accepted : accepted(result, official?.cantons, needsCantons), t);
  row.append(barHead(t.legend_result, decision));
  if (result !== null) row.append(splitBar(result, t, fmt, decision));
  else row.append(el("div", "empty-bar", fill(t.result_pending_bar, dates)));
  list.append(row);
  box.append(list);
  return box;
}

// Values per canton for the chosen proposal and source, or null when that source has none
function cantonValues(id, source) {
  if (source === "result") return results?.proposals?.[id]?.cantons ?? null;
  return frozen?.proposals?.[id]?.[source]?.cantons ?? null;
}

function drawMap(lang, t, fmt) {
  const section = document.getElementById("cantons-section");
  const available = meta.proposals.filter((p) => SOURCES.some((s) => cantonValues(p.id, s)));
  section.hidden = !frozen || available.length === 0;
  if (section.hidden) return;
  if (!available.some((p) => p.id === mapProposal)) mapProposal = available[0].id;
  const sources = SOURCES.filter((s) => cantonValues(mapProposal, s));
  if (!sources.includes(mapSource)) mapSource = sources[0];

  const tabs = document.getElementById("canton-proposals");
  tabs.setAttribute("aria-label", t.cantons_proposal_label);
  tabs.replaceChildren(...available.map((p) => {
    const b = el("button", "", p.short[lang] || p.title[lang]);
    b.type = "button";
    b.setAttribute("aria-pressed", String(p.id === mapProposal));
    b.addEventListener("click", () => { mapProposal = p.id; drawMap(lang, t, fmt); });
    return b;
  }));
  const switcher = document.getElementById("canton-source");
  switcher.setAttribute("aria-label", t.cantons_source_label);
  switcher.replaceChildren(...sources.map((s) => {
    const b = el("button", "", t[`legend_${s}`]);
    b.type = "button";
    b.setAttribute("aria-pressed", String(s === mapSource));
    b.addEventListener("click", () => { mapSource = s; drawMap(lang, t, fmt); });
    return b;
  }));

  const values = cantonValues(mapProposal, mapSource);
  const box = document.getElementById("pixel-map");
  box.className = `pixel-map k-${mapSource}`;
  document.getElementById("scale-key").className = `scale-key k-${mapSource}`;
  const size = 34, gap = 3, step = size + gap;
  const map = svg("svg", { viewBox: `0 0 ${9 * step - gap} ${5 * step - gap}`, role: "img" });
  const shown = Object.keys(CANTON_GRID).filter((k) => Number.isFinite(values[k]));
  const lo = Math.min(...shown.map((k) => values[k])), hi = Math.max(...shown.map((k) => values[k]));
  map.setAttribute("aria-label", fill(t.canton_map_label, {
    source: t[`legend_${mapSource}`], lo: fmt.pct0(lo), hi: fmt.pct0(hi),
  }));
  for (const k of shown) {
    const [col, row] = CANTON_GRID[k], v = values[k];
    const strength = Math.round(clamp((v - MAP_LOW) / (MAP_HIGH - MAP_LOW) * 100));
    const shade = Math.max(0, strength);
    const ink = shade >= 55 ? "var(--on-yes)" : "var(--on-no)";
    const x = col * step, y = row * step;
    const g = svg("g", {});
    g.append(
      svg("title", {}, `${k.toUpperCase()} ${fmt.pct(v)}`),
      svg("rect", { x, y, width: size, height: size, rx: 7, style: `fill: color-mix(in srgb, var(--yes) ${shade}%, var(--no))` }),
      svg("text", { x: x + size / 2, y: y + size / 2 - 6, style: `fill: ${ink}` }, k.toUpperCase()),
      svg("text", { x: x + size / 2, y: y + size / 2 + 8, class: "v", style: `fill: ${ink}` }, fmt.int(v)),
    );
    map.append(g);
  }
  box.replaceChildren(map);
  document.getElementById("scale-lo").textContent = fill(t.scale_low, { v: fmt.pct0(MAP_LOW) });
  document.getElementById("scale-hi").textContent = fill(t.scale_high, { v: fmt.pct0(MAP_HIGH) });
}

function render(lang, t) {
  const num = (digits) => new Intl.NumberFormat(LOCALE[lang], { minimumFractionDigits: digits, maximumFractionDigits: digits });
  const fmt = { // percent with a non-breaking space in every language, as on the pending scale
    pct: (v) => `${num(1).format(v)} %`,
    pct0: (v) => `${num(0).format(v)} %`,
    dec: (v) => num(1).format(v),
    int: (v) => num(0).format(v),
  };
  const fmtDate = new Intl.DateTimeFormat(LOCALE[lang], {
    weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone: TIME_ZONE,
  });
  const fmtTime = new Intl.DateTimeFormat(LOCALE[lang], {
    hour: "2-digit", minute: "2-digit", hourCycle: "h23", timeZone: TIME_ZONE,
  });
  const freeze = new Date(meta.freeze_at);
  const close = new Date(meta.polls_close_at);
  const dates = {
    date: fmtDate.format(close),
    freeze_date: fmtDate.format(freeze), freeze_time: fmtTime.format(freeze),
    close_date: fmtDate.format(close), close_time: fmtTime.format(close),
  };

  document.documentElement.lang = lang;
  document.title = t.page_title;
  for (const node of document.querySelectorAll("[data-i18n]")) node.textContent = t[node.dataset.i18n];
  document.getElementById("lede").textContent = fill(t.lede, dates);
  document.getElementById("languages").setAttribute("aria-label", t.language_label);
  document.getElementById("legend").setAttribute("aria-label", frozen ? t.legend_label_frozen : t.legend_label);
  for (const button of document.querySelectorAll("#languages button")) {
    const active = button.dataset.lang === lang;
    button.setAttribute("aria-pressed", String(active));
  }

  const stage = results ? "result" : frozen ? "frozen" : "pending";
  document.querySelector(".status").classList.toggle("is-frozen", Boolean(frozen));
  document.getElementById("status-title").textContent = t[`status_${stage}_title`];
  document.getElementById("status-detail").textContent = fill(t[`status_${stage}_detail`], dates);
  document.querySelector("[data-i18n='proposals_hint']").textContent = frozen ? t.proposals_hint_frozen : t.proposals_hint;

  document.getElementById("explorer-link").hidden = !frozen; // the explorer opens with the freeze
  if (frozen) {
    document.getElementById("proof-file").textContent = frozen.file ?? t.not_created;
    document.getElementById("proof-tag").textContent = frozen.git_tag ?? t.not_created;
    document.getElementById("proof-hash").textContent = frozenHash ?? t.not_created;
  }

  const list = document.getElementById("proposals");
  list.replaceChildren();
  for (const p of meta.proposals) {
    const title = p.title[lang];
    const short = p.short[lang]; // official short names exist in German, French and Italian only
    const item = el("li", "proposal");
    item.append(el("h3", "", short || title));
    if (short && short !== title) item.append(el("p", "full-title", title));

    const form = t[`legal_${p.legal_form}`];
    const shown = `${short || ""} ${title}`.toLowerCase();
    const needs = p.double_majority ? t.needs_voters_cantons : t.needs_voters;
    item.append(el("p", "needs", shown.includes(form.toLowerCase()) ? needs : `${form}. ${needs}`));

    const prediction = frozen?.proposals?.[p.id];
    if (prediction) {
      const official = results?.proposals?.[p.id];
      const result = Number.isFinite(official?.yes) ? official.yes : null;
      item.append(bars(prediction, result, official, p.double_majority, t, fmt, dates));
      list.append(item);
      continue;
    }

    const scale = el("div", "scale");
    const track = el("div", "track");
    track.setAttribute("role", "img");
    track.setAttribute("aria-label", t.scale_label);
    const ticks = el("div", "ticks");
    ticks.setAttribute("aria-hidden", "true");
    ticks.append(el("span", "", "0 %"), el("span", "", "50 %"), el("span", "", "100 %"));
    scale.append(track, ticks);
    item.append(scale, el("p", "pending-note", t.no_prediction));
    list.append(item);
  }

  drawMap(lang, t, fmt);
}

async function setLanguage(lang, remember) {
  const t = await getJson(`i18n/${lang}.json`);
  if (!t) return;
  if (remember) {
    try { localStorage.setItem("lang", lang); } catch { /* ignore */ }
    const url = new URL(location.href);
    url.searchParams.set("lang", lang);
    history.replaceState(null, "", url);
  }
  render(lang, t);
}

async function main() {
  const lang = pickLanguage();
  let frozenText;
  [meta, frozenText, results] = await Promise.all([
    getJson("data/proposals.json"), getText("data/frozen.json"), getJson("data/results.json"),
  ]);
  if (frozenText !== null) {
    try {
      frozen = JSON.parse(frozenText);
      frozenHash = await sha256(frozenText);
    } catch { /* a broken file is treated as not frozen yet */ }
  }
  if (!frozen) results = null; // a result is only shown next to frozen predictions
  if (!meta) {
    const t = (await getJson(`i18n/${lang}.json`)) || {};
    document.getElementById("status-title").textContent = t.error_title || "The page could not load its data";
    document.getElementById("status-detail").textContent = t.error_detail || "Reload the page.";
    return;
  }
  for (const button of document.querySelectorAll("#languages button")) {
    button.addEventListener("click", () => setLanguage(button.dataset.lang, true));
  }
  await setLanguage(lang, false);
}

main();
