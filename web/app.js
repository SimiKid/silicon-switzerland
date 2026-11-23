// Silicon Switzerland dashboard.
// Reads data/proposals.json (always), data/frozen.json (exists only after the freeze),
// data/results.json (exists only after the vote) and i18n/<language>.json for the interface text.
// No number is written in this file or in the HTML. The file formats are in docs/frontend.md.

const LANGS = ["de", "fr", "it", "en"];
const LOCALE = { de: "de-CH", fr: "fr-FR", it: "it-IT", en: "en-GB" }; // fr-CH and it-CH put a comma after the weekday
const TIME_ZONE = "Europe/Zurich";
const ROWS = ["silicon", "model", "poll"]; // order of the estimates under the official result
const SOURCES = ["silicon", "model", "result"]; // what the canton map can show
const FILTERS = ["all", "silicon", "model", "result"]; // the global filter at the top

// Canton pixel map: [column, row] of each canton, placed roughly where it lies
const CANTON_GRID = {
  bs: [2, 0], sh: [5, 0], tg: [6, 0],
  ju: [1, 1], bl: [2, 1], so: [3, 1], ag: [4, 1], zh: [5, 1], sg: [6, 1], ar: [7, 1], ai: [8, 1],
  ne: [0, 2], fr: [1, 2], be: [2, 2], lu: [3, 2], zg: [4, 2], sz: [5, 2], gl: [6, 2],
  vd: [1, 3], vs: [2, 3], ow: [3, 3], nw: [4, 3], ur: [5, 3], gr: [6, 3],
  ge: [0, 4], ti: [5, 4],
};
const MAP_SPAN = 25; // a canton is fully coloured 25 points away from 50 percent

let meta = null;
let frozen = null;
let frozenHash = null;
let results = null;
let filter = "all";
let mapProposal = null;
let mapPair = null;
let shown = null; // language and texts currently on screen, so the filter can redraw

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
  const list = el("ul", "bars");
  // The official result leads, a little larger: everything else is measured against it.
  // The official outcome from results.json wins; otherwise it is worked out like the predictions.
  const real = el("li", "k-result is-real");
  const decision = result === null ? null
    : decide(typeof official?.accepted === "boolean" ? official.accepted : accepted(result, official?.cantons, needsCantons), t);
  real.append(barHead(t.legend_result, decision));
  if (result !== null) real.append(splitBar(result, t, fmt, decision));
  else {
    const empty = el("div", "empty-bar");
    empty.append(el("span", "", fill(t.result_pending_bar, dates)));
    real.append(empty);
  }
  list.append(real);

  for (const key of ROWS) {
    if (filter !== "all" && filter !== key) continue; // "result" shows the official result alone
    const entry = prediction[key];
    if (entry && Number.isFinite(entry.yes)) list.append(barRow(key, t[`legend_${key}`], entry, result, needsCantons, t, fmt));
  }
  return list;
}

// Values per canton for the chosen proposal and source, or null when that source has none
function cantonValues(id, source) {
  if (source === "result") return results?.proposals?.[id]?.cantons ?? null;
  return frozen?.proposals?.[id]?.[source]?.cantons ?? null;
}

// Blue for a yes majority, red for a no majority, the stronger the clearer
function tileColour(v) {
  const strength = Math.round(8 + Math.min(1, Math.abs(v - 50) / MAP_SPAN) * 92);
  return {
    fill: `color-mix(in srgb, var(${v >= 50 ? "--yes" : "--no"}) ${strength}%, var(--track))`,
    ink: strength >= 55 ? "#ffffff" : "var(--text)",
  };
}

function fillSelect(id, options, value, onChange) {
  const box = document.getElementById(id);
  box.replaceChildren(...options.map(([v, label]) => {
    const option = el("option", "", label);
    option.value = v;
    option.selected = v === value;
    return option;
  }));
  box.onchange = () => onChange(box.value);
}

const triangle = (points) => {
  const icon = svg("svg", { viewBox: "0 0 14 14", "aria-hidden": "true" });
  icon.append(svg("polygon", { points }));
  return icon;
};

// The canton map follows the global filter: one source on its own, or with "all" two sources
// side by side, each canton square split along its diagonal
function drawMap(lang, t, fmt, dates) {
  const section = document.getElementById("cantons-section");
  const available = meta.proposals.filter((p) => SOURCES.some((s) => cantonValues(p.id, s)));
  section.hidden = !frozen || available.length === 0;
  if (section.hidden) return;
  if (!available.some((p) => p.id === mapProposal)) mapProposal = available[0].id;
  const redraw = () => drawMap(lang, t, fmt, dates);

  document.getElementById("canton-proposal-label").textContent = t.cantons_proposal_label;
  fillSelect("canton-proposal", available.map((p) => [p.id, p.short[lang] || p.title[lang]]), mapProposal,
    (v) => { mapProposal = v; redraw(); });

  const sources = SOURCES.filter((s) => cantonValues(mapProposal, s));
  const pairs = [];
  for (let i = 0; i < sources.length; i++) for (let j = i + 1; j < sources.length; j++) pairs.push([sources[i], sources[j]]);
  const compare = filter === "all" && pairs.length > 0;
  document.getElementById("canton-pair-field").hidden = !compare;
  if (compare) {
    const key = (pair) => pair.join("|");
    if (!mapPair || !pairs.some((pair) => key(pair) === key(mapPair))) mapPair = pairs.find((pair) => pair.includes("result")) ?? pairs[0];
    document.getElementById("canton-pair-label").textContent = t.map_compare_label;
    fillSelect("canton-pair", pairs.map((pair) => [key(pair), fill(t.map_pair, { a: t[`filter_${pair[0]}`], b: t[`filter_${pair[1]}`] })]),
      key(mapPair), (v) => { mapPair = v.split("|"); redraw(); });
  }

  const [a, b] = compare ? mapPair : [filter === "all" ? sources[0] : filter, null];
  const va = cantonValues(mapProposal, a), vb = b ? cantonValues(mapProposal, b) : null;
  const box = document.getElementById("pixel-map");
  const note = document.getElementById("map-note");
  const legend = document.getElementById("map-legend");
  document.getElementById("scale-lo").textContent = t.scale_more_no;
  document.getElementById("scale-hi").textContent = t.scale_more_yes;
  legend.hidden = !compare;
  document.getElementById("scale-key").hidden = !va;
  if (!va) { // "Actual" before the vote: there is no canton result yet
    box.replaceChildren();
    note.textContent = fill(t.map_result_pending, dates);
    return;
  }
  note.textContent = "";

  const size = 40, gap = 3, step = size + gap;
  const map = svg("svg", { viewBox: `0 0 ${9 * step - gap} ${5 * step - gap}`, role: "img" });
  const keys = Object.keys(CANTON_GRID).filter((k) => Number.isFinite(va[k]) && (!vb || Number.isFinite(vb[k])));
  map.setAttribute("aria-label", compare
    ? fill(t.canton_map_compare_label, { a: t[`legend_${a}`], b: t[`legend_${b}`] })
    : fill(t.canton_map_label, { source: t[`legend_${a}`], lo: fmt.pct0(Math.min(...keys.map((k) => va[k]))), hi: fmt.pct0(Math.max(...keys.map((k) => va[k]))) }));
  const defs = svg("defs", {});
  map.append(defs);
  for (const k of keys) {
    const [col, row] = CANTON_GRID[k], x = col * step, y = row * step;
    const g = svg("g", {});
    const ca = tileColour(va[k]);
    if (!compare) {
      g.append(
        svg("title", {}, `${k.toUpperCase()} ${fmt.pct(va[k])}`),
        svg("rect", { x, y, width: size, height: size, rx: 8, style: `fill: ${ca.fill}` }),
        svg("text", { x: x + size / 2, y: y + size / 2 - 7, style: `fill: ${ca.ink}` }, k.toUpperCase()),
        svg("text", { x: x + size / 2, y: y + size / 2 + 8, class: "v", style: `fill: ${ca.ink}` }, fmt.int(va[k])),
      );
    } else {
      const cb = tileColour(vb[k]);
      const clip = svg("clipPath", { id: `tile-${k}` });
      clip.append(svg("rect", { x, y, width: size, height: size, rx: 8 }));
      defs.append(clip);
      const tile = svg("g", { "clip-path": `url(#tile-${k})` });
      tile.append(
        svg("polygon", { points: `${x},${y} ${x + size},${y} ${x},${y + size}`, style: `fill: ${ca.fill}` }),
        svg("polygon", { points: `${x + size},${y} ${x + size},${y + size} ${x},${y + size}`, style: `fill: ${cb.fill}` }),
        svg("line", { x1: x + size, y1: y, x2: x, y2: y + size, style: "stroke: var(--card); stroke-width: 1.5" }),
      );
      g.append(
        svg("title", {}, `${k.toUpperCase()}: ${t[`legend_${a}`]} ${fmt.pct(va[k])}, ${t[`legend_${b}`]} ${fmt.pct(vb[k])}`),
        tile,
        svg("text", { x: x + 4, y: y + 9, class: "corner", style: `fill: ${ca.ink}; text-anchor: start` }, fmt.int(va[k])),
        svg("text", { x: x + size - 4, y: y + size - 8, class: "corner", style: `fill: ${cb.ink}; text-anchor: end` }, fmt.int(vb[k])),
        svg("text", { x: x + size / 2, y: y + size / 2, class: "halo" }, k.toUpperCase()),
      );
    }
    map.append(g);
  }
  box.replaceChildren(map);

  if (compare) {
    const first = el("span"), second = el("span");
    first.append(triangle("0,0 14,0 0,14"), fill(t.map_top_left, { source: t[`legend_${a}`] }));
    second.append(triangle("14,0 14,14 0,14"), fill(t.map_bottom_right, { source: t[`legend_${b}`] }));
    legend.replaceChildren(first, second);
  }
}

function drawFilter(lang, t) {
  const bar = document.getElementById("filter-bar");
  bar.hidden = !frozen;
  if (bar.hidden) return;
  document.getElementById("filter-label").textContent = t.filter_label;
  const seg = document.getElementById("filter");
  seg.setAttribute("aria-label", t.filter_label);
  seg.replaceChildren(...FILTERS.map((f) => {
    const button = el("button", "", t[`filter_${f}`]);
    button.type = "button";
    button.setAttribute("aria-pressed", String(f === filter));
    button.addEventListener("click", () => { filter = f; render(shown.lang, shown.t); });
    return button;
  }));
}

function render(lang, t) {
  shown = { lang, t };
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
  document.querySelector("[data-i18n='proposals_hint']").hidden = Boolean(frozen); // the legend explains the bars once they are there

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

  drawFilter(lang, t);
  drawMap(lang, t, fmt, dates);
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
