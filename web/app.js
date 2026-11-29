// Silicon Switzerland dashboard.
// Reads data/proposals.json (always), data/frozen.json (exists only after the freeze),
// data/results.json (exists only after the vote) and i18n/<language>.json for the interface text.
// No number is written in this file or in the HTML. The file formats are in docs/frontend.md.

const LANGS = ["de", "en"];
const LOCALE = { de: "de-CH", en: "en-GB" };
const TIME_ZONE = "Europe/Zurich";
const ROWS = ["silicon", "model", "poll"]; // order of the estimates under the official result
const SOURCES = ["silicon", "model", "result"]; // what the canton map can show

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
let mapProposal = null;
let mapView = null; // one of MAP_VIEWS
let mapCanton = null; // the canton whose values are shown under the map
let cantonShapes = null; // data/cantons_map.json: the real borders, built by src/build_map.py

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
// With lo and hi the likely range is drawn inside the bar as a lighter zone
function splitBar(yes, t, fmt, decision, lo, hi) {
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
  if (Number.isFinite(lo) && Number.isFinite(hi)) {
    const band = el("span", "band");
    band.setAttribute("aria-hidden", "true");
    band.style.left = `${clamp(lo)}%`;
    band.style.width = `${clamp(hi) - clamp(lo)}%`;
    if (lo <= 0) band.style.borderRadius = "999px 0 0 999px"; // follow the round end of the bar
    if (hi >= 100) band.style.borderRadius = lo <= 0 ? "999px" : "0 999px 999px 0";
    bar.append(band);
  }
  return bar;
}

// Small icons in front of each label: a chip for simulated or computed, a person for real people
const ICONS = {
  ai: "M6 4.5h4a1.5 1.5 0 0 1 1.5 1.5v4a1.5 1.5 0 0 1-1.5 1.5H6A1.5 1.5 0 0 1 4.5 10V6A1.5 1.5 0 0 1 6 4.5zM6.5 1.5v3M9.5 1.5v3M6.5 11.5v3M9.5 11.5v3M1.5 6.5h3M1.5 9.5h3M11.5 6.5h3M11.5 9.5h3",
  human: "M8 7.5a2.75 2.75 0 1 0 0-5.5 2.75 2.75 0 0 0 0 5.5zM2.5 14.5c0-3 2.5-5 5.5-5s5.5 2 5.5 5",
};
const KIND = { silicon: "ai", model: "ai", poll: "human", result: "human" };

function sourceLabel(key, label) {
  const box = el("span", "source");
  const icon = svg("svg", { viewBox: "0 0 16 16", "aria-hidden": "true" });
  icon.append(svg("path", { d: ICONS[KIND[key]] }));
  box.append(icon, el("span", "", label));
  return box;
}

// The same bar before there is a number: an empty track with its 50 percent line
function emptyBar(t) {
  const bar = el("div", "split is-empty");
  bar.setAttribute("aria-hidden", "true"); // the note under it says when the result comes
  const yes = el("span"), no = el("span");
  yes.append(el("b", "", t.yes_word), " –\u00a0%");
  no.append("–\u00a0% ", el("b", "", t.no_word));
  bar.append(yes, no);
  return bar;
}

// Label on the left, the decision (yes, no, accepted, rejected) centred above the 50 percent line,
// range and error on the right
// isAccepted colours the decision: blue when accepted, red when rejected, grey when still open
function barHead(key, label, decision, metaBox, isAccepted) {
  const head = el("div", "bar-head");
  const tone = isAccepted === true ? " is-yes" : isAccepted === false ? " is-no" : " is-open";
  const mid = el("span", `decision${tone}`, decision ?? "");
  mid.setAttribute("aria-hidden", "true"); // the bar's own label says it
  head.append(sourceLabel(key, label), mid, metaBox ?? el("span"));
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

// One bar of a proposal card: label, likely range and error on top, then the bar with the range inside
function barRow(key, label, entry, result, needsCantons, t, fmt) {
  const row = el("li", `k-${key}`);
  const metaBox = el("span", "bar-meta");
  const hasRange = Number.isFinite(entry.lo) && Number.isFinite(entry.hi);
  if (hasRange) {
    const span = { lo: fmt.int(entry.lo), hi: fmt.int(entry.hi), level: fmt.int(entry.interval ?? 95) };
    const range = el("span", "", fill(t.range_short, span));
    range.setAttribute("aria-hidden", "true");
    metaBox.append(range, el("span", "sr", fill(t.range_label, span)));
  }
  if (result !== null) metaBox.append(el("span", "", fill(t.off_by, { n: fmt.dec(Math.abs(entry.yes - result)) })));
  const isAccepted = accepted(entry.yes, entry.cantons, needsCantons);
  const decision = decide(isAccepted, t);
  row.append(barHead(key, label, decision, metaBox, isAccepted),
    splitBar(entry.yes, t, fmt, decision, hasRange ? entry.lo : null, hasRange ? entry.hi : null));
  return row;
}

function bars(prediction, result, official, needsCantons, t, fmt, dates) {
  const list = el("ul", "bars");
  // The official result leads, a little larger: everything else is measured against it.
  // The official outcome from results.json wins; otherwise it is worked out like the predictions.
  const real = el("li", "k-result is-real");
  const isAccepted = result === null ? null
    : typeof official?.accepted === "boolean" ? official.accepted : accepted(result, official?.cantons, needsCantons);
  const decision = isAccepted === null ? t.open : decide(isAccepted, t);
  real.append(barHead("result", t.legend_result, decision, null, isAccepted));
  if (result !== null) real.append(splitBar(result, t, fmt, decision));
  else real.append(emptyBar(t), el("p", "bar-note", fill(t.result_pending_bar, dates)));
  list.append(real);

  // The estimates sit together under their own title, so they read as predictions
  const group = el("li", "predictions");
  const head = el("div", "group-head");
  head.append(el("p", "group-title", t.predictions_title));
  const estimates = el("ul", "bars");
  for (const key of ROWS) {
    const entry = prediction[key];
    if (entry && Number.isFinite(entry.yes)) estimates.append(barRow(key, t[`legend_${key}`], entry, result, needsCantons, t, fmt));
  }
  group.append(head, estimates);
  list.append(group);
  return list;
}

// Values per canton for the chosen proposal and source, or null when that source has none
function cantonValues(id, source) {
  if (source === "result") return results?.proposals?.[id]?.cantons ?? null;
  return frozen?.proposals?.[id]?.[source]?.cantons ?? null;
}

// Yes share in eight steps around 50 percent, in soft tones, so the side of a canton reads at a glance
const YES_STEPS = [35, 40, 45, 50, 55, 60, 65]; // borders between the steps
const YES_MIX = [85, 62, 42, 22, 22, 42, 62, 85]; // strength of red (first four) and blue (last four)
function yesStep(v) { return YES_STEPS.filter((b) => v >= b).length; }
function yesColour(step) {
  return { fill: `color-mix(in srgb, var(${step > YES_STEPS.indexOf(50) ? "--yes" : "--no"}) ${YES_MIX[step]}%, var(--card))`,
    ink: YES_MIX[step] >= 60 ? "#ffffff" : "var(--text)" };
}
// A gap between two sources in four neutral steps: the darker, the further apart
const GAP_STEPS = [2, 5, 10];
const GAP_MIX = [8, 28, 55, 85];
function gapStep(d) { return GAP_STEPS.filter((b) => Math.abs(d) >= b).length; }
function gapColour(step) {
  return { fill: `color-mix(in srgb, var(--text) ${GAP_MIX[step]}%, var(--card))`, ink: GAP_MIX[step] >= 50 ? "#ffffff" : "var(--text)" };
}

// Buttons on wide screens and the same choice as a dropdown on phones, where the buttons would wrap
function segButtons(id, label, options, value, onChange) {
  const box = document.getElementById(id);
  box.setAttribute("aria-label", label);
  box.replaceChildren(...options.map(([v, text]) => {
    const b = el("button", "", text);
    b.type = "button";
    b.setAttribute("aria-pressed", String(v === value));
    b.addEventListener("click", () => onChange(v));
    return b;
  }));
  let menu = document.getElementById(`${id}-menu`);
  if (!menu) {
    menu = el("select", "seg-menu");
    menu.id = `${id}-menu`;
    box.after(menu);
  }
  menu.setAttribute("aria-label", label);
  menu.replaceChildren(...options.map(([v, text]) => {
    const option = el("option", "", text);
    option.value = v;
    option.selected = v === value;
    return option;
  }));
  menu.onchange = () => onChange(menu.value);
}

// The views of the canton map: one source at a time, or the gap between two
const MAP_VIEWS = {
  silicon: { source: "silicon" }, model: { source: "model" }, result: { source: "result" },
  diff: { gap: ["silicon", "model"] }, miss_silicon: { gap: ["silicon", "result"] }, miss_model: { gap: ["model", "result"] },
};

// Canton map: one number per square. A switch picks the source or a gap between two sources,
// the line above the map says what it adds up to, and a click on a canton shows all its values.
function drawMap(lang, t, fmt) {
  const section = document.getElementById("cantons-section");
  const available = meta.proposals.filter((p) => SOURCES.some((s) => cantonValues(p.id, s)));
  section.hidden = !frozen || available.length === 0;
  if (section.hidden) return;
  if (!available.some((p) => p.id === mapProposal)) mapProposal = available[0].id;
  const redraw = () => drawMap(lang, t, fmt);
  const proposal = available.find((p) => p.id === mapProposal);
  const name = (p) => p.compact?.[lang] || p.short[lang] || p.title[lang];
  segButtons("canton-proposal", t.cantons_proposal_label, available.map((p) => [p.id, name(p)]), mapProposal,
    (v) => { mapProposal = v; mapCanton = null; redraw(); });

  const has = (s) => Boolean(cantonValues(mapProposal, s));
  const views = Object.keys(MAP_VIEWS).filter((k) => (MAP_VIEWS[k].source ? has(MAP_VIEWS[k].source) : MAP_VIEWS[k].gap.every(has)));
  if (!views.includes(mapView)) mapView = views[0];
  segButtons("canton-view", t.map_view_label, views.map((k) => [k, t[`map_view_${k}`]]), mapView,
    (v) => { mapView = v; redraw(); });

  const view = MAP_VIEWS[mapView];
  const isGap = Boolean(view.gap);
  const first = cantonValues(mapProposal, isGap ? view.gap[0] : view.source);
  const second = isGap ? cantonValues(mapProposal, view.gap[1]) : null;
  const keys = Object.keys(CANTON_GRID).filter((k) => Number.isFinite(first[k]) && (!second || Number.isFinite(second[k])));
  const value = (k) => (isGap ? first[k] - second[k] : first[k]);
  const signed = (d) => (d > 0 ? "+" : d < 0 ? "−" : "") + fmt.int(Math.abs(d));
  const cantonName = (k) => t.cantons?.[k] ?? k.toUpperCase();

  // what the map adds up to
  const headline = document.getElementById("map-headline");
  if (isGap) {
    const widest = keys.reduce((a, b) => (Math.abs(value(b)) > Math.abs(value(a)) ? b : a));
    const mean = keys.reduce((sum, k) => sum + value(k), 0) / keys.length;
    headline.textContent = fill(t.map_headline_gap, { a: t[`col_${view.gap[0]}`], b: t[`col_${view.gap[1]}`],
      mean: fmt.dec(Math.abs(mean)), direction: mean >= 0 ? t.map_higher : t.map_lower,
      canton: cantonName(widest), gap: fmt.int(Math.abs(value(widest))) });
  } else {
    let votes = 0, total = 0;
    for (const k of Object.keys(CANTON_GRID)) {
      const w = HALF_CANTONS.has(k) ? 0.5 : 1;
      total += w;
      if (first[k] > 50) votes += w;
    }
    const count = { source: t[`legend_${view.source}`], votes: fmt.half(votes), total: fmt.int(total), needed: fmt.int(Math.floor(total / 2) + 1) };
    headline.textContent = fill(proposal.double_majority ? t.map_headline_needed : t.map_headline_not_needed, count);
  }

  // the map: the real borders (data/cantons_map.json, from swisstopo) or, without that file, the tile grid
  const detail = document.getElementById("canton-detail");
  const showCard = (k) => {
    detail.classList.toggle("is-hint", !k);
    if (!k) { detail.replaceChildren(el("p", "", t.map_pick_hint)); return; }
    const head = el("p", "card-title", cantonName(k));
    if (HALF_CANTONS.has(k)) head.append(el("small", "", t.half_canton));
    const rows = SOURCES.filter(has).map((s) => {
      const yes = cantonValues(mapProposal, s)[k];
      const row = el("div", "card-row");
      const top = el("div", "card-top");
      top.append(el("span", "", t[`legend_${s}`]), el("b", yes > 50 ? "is-yes" : "is-no", fmt.pct(yes)));
      const bar = el("div", "minibar");
      bar.setAttribute("aria-hidden", "true");
      const y = el("span", "y");
      y.style.width = `${clamp(yes)}%`;
      bar.append(y, el("span", "n"));
      row.append(top, bar);
      return row;
    });
    if (isGap) { // in a gap view the card also names the gap that colours the canton
      const line = el("div", "card-top card-gap");
      line.append(el("span", "", t[`map_view_${mapView}`]), el("b", "", `${signed(value(k))} ${t.points_word}`));
      rows.push(line);
    }
    detail.replaceChildren(head, ...rows);
  };
  const describe = (k) => {
    const parts = SOURCES.filter(has).map((s) => `${t[`col_${s}`]} ${fmt.pct(cantonValues(mapProposal, s)[k])}`);
    return `${cantonName(k)}${HALF_CANTONS.has(k) ? ` (${t.half_canton})` : ""}: ${parts.join(", ")}`;
  };
  const shapes = cantonShapes?.cantons;
  const size = 40, gap = 3, step = size + gap;
  const map = svg("svg", { viewBox: shapes ? `0 0 ${cantonShapes.width} ${cantonShapes.height}` : `0 0 ${9 * step - gap} ${5 * step - gap}`,
    role: "group", class: shapes ? "is-geo" : "is-tiles" });
  map.setAttribute("aria-label", isGap
    ? fill(t.map_label_gap, { a: t[`legend_${view.gap[0]}`], b: t[`legend_${view.gap[1]}`] })
    : fill(t.canton_map_label, { source: t[`legend_${view.source}`], lo: fmt.pct0(Math.min(...keys.map(value))), hi: fmt.pct0(Math.max(...keys.map(value))) }));
  const nodes = {};
  const pick = (k) => {
    mapCanton = k;
    for (const [key, g] of Object.entries(nodes)) {
      g.classList.toggle("is-picked", key === k);
      g.setAttribute("aria-pressed", String(key === k));
    }
    showCard(k);
  };
  const front = svg("g", {}); // small cantons get a larger touch target on top of the map
  for (const k of keys) {
    const v = value(k);
    const colour = isGap ? gapColour(gapStep(v)) : yesColour(yesStep(v));
    const g = svg("g", { tabindex: "0", role: "button", class: k === mapCanton ? "tile is-picked" : "tile" });
    g.setAttribute("aria-label", describe(k));
    g.setAttribute("aria-pressed", String(k === mapCanton));
    g.append(svg("title", {}, describe(k)));
    if (shapes) {
      g.append(svg("path", { d: shapes[k].d, style: `fill: ${colour.fill}` }));
      if (shapes[k].size < 60) g.append(svg("circle", { cx: shapes[k].x, cy: shapes[k].y, r: 24, class: "touch" }));
    } else {
      const [col, row] = CANTON_GRID[k], x = col * step, y = row * step;
      g.append(
        svg("rect", { x, y, width: size, height: size, rx: 8, style: `fill: ${colour.fill}` }),
        svg("text", { x: x + size / 2, y: y + 11, class: "abbr", style: `fill: ${colour.ink}` }, k.toUpperCase()),
        svg("text", { x: x + size / 2, y: y + 26, class: "v", style: `fill: ${colour.ink}` }, isGap ? signed(v) : fmt.int(v)),
      );
    }
    g.addEventListener("click", () => pick(k));
    g.addEventListener("mouseenter", () => showCard(k));
    g.addEventListener("mouseleave", () => showCard(mapCanton));
    g.addEventListener("focus", () => showCard(k));
    g.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") { event.preventDefault(); pick(k); }
    });
    nodes[k] = g;
    (shapes && shapes[k].size < 60 ? front : map).append(g);
  }
  map.append(front);
  document.getElementById("pixel-map").replaceChildren(map);
  if (!(mapCanton && keys.includes(mapCanton))) mapCanton = null;
  showCard(mapCanton);
  document.getElementById("map-source").textContent = shapes ? t.map_source : "";

  // what the colours mean: one bar of colour steps with marks at a few borders
  const steps = document.getElementById("map-steps");
  const colours = isGap ? GAP_MIX.map((_, i) => gapColour(i)) : YES_MIX.map((_, i) => yesColour(i));
  const borders = isGap ? GAP_STEPS : YES_STEPS;
  const marked = isGap ? GAP_STEPS : [35, 50, 65];
  const bar = el("div", "scale-bar"), ticks = el("div", "scale-ticks");
  for (const colour of colours) {
    const step = el("span");
    step.style.background = colour.fill;
    bar.append(step);
  }
  for (const b of marked) {
    const mark = el("span", "", isGap ? `${fmt.int(b)} ${t.points_word}` : fmt.pct0(b));
    mark.style.left = `${((borders.indexOf(b) + 1) / colours.length) * 100}%`;
    ticks.append(mark);
  }
  steps.replaceChildren(bar, ticks);
  if (isGap) steps.append(el("p", "note", fill(t.map_gap_sign, { a: t[`col_${view.gap[0]}`], b: t[`col_${view.gap[1]}`] })));
}

// What each source says about a proposal: yes share and whether that means accepted
function verdicts(p) {
  const prediction = frozen?.proposals?.[p.id] ?? {};
  const out = {};
  for (const key of ROWS) {
    const entry = prediction[key];
    if (entry && Number.isFinite(entry.yes)) out[key] = { yes: entry.yes, accepted: accepted(entry.yes, entry.cantons, p.double_majority) };
  }
  const official = results?.proposals?.[p.id];
  if (Number.isFinite(official?.yes)) {
    out.result = { yes: official.yes, accepted: typeof official.accepted === "boolean" ? official.accepted
      : accepted(official.yes, official.cantons, p.double_majority) };
  }
  return out;
}

// The predictions and the poll do not all point the same way
function sourcesDisagree(v) {
  const calls = ROWS.filter((k) => v[k]).map((k) => v[k].accepted);
  return calls.includes(true) && calls.includes(false);
}

// The mark for a proposal on which the sources disagree, with the explanation on hover and for screen readers
function disagreeBadge(tag, t) {
  const badge = el(tag, "badge", t.disagree);
  badge.title = t.disagree_hint;
  badge.append(el("span", "sr", `. ${t.disagree_hint}`));
  return badge;
}

function simpleTable(head, rows) {
  const table = el("table", "data");
  const hr = el("tr");
  head.forEach((h, i) => { const th = el("th", i ? "num" : "", h); th.scope = "col"; hr.append(th); });
  const thead = el("thead"), tbody = el("tbody");
  thead.append(hr);
  for (const cells of rows) {
    const tr = el("tr");
    cells.forEach((c, i) => {
      const cell = el(i ? "td" : "th", i ? "num" : "");
      if (!i) cell.scope = "row";
      cell.append(...(Array.isArray(c) ? c : [c]));
      tr.append(cell);
    });
    tbody.append(tr);
  }
  table.append(thead, tbody);
  return table;
}

// All four proposals and all sources in one small table at the top of the page
function drawOverview(lang, t, fmt) {
  const section = document.getElementById("overview-section");
  section.hidden = !frozen;
  if (!frozen) return;
  const keys = [...(results ? ["result"] : []), ...ROWS];
  const rows = meta.proposals.map((p) => {
    const v = verdicts(p);
    const name = [el("a", "", p.compact?.[lang] || p.short[lang] || p.title[lang])];
    name[0].href = `#proposal-${p.id}`;
    if (sourcesDisagree(v)) name.push(disagreeBadge("span", t));
    const cells = keys.map((k) => {
      if (!v[k]) return "–";
      // the share on top, the decision under it: with a canton majority a yes share above 50 can still be rejected
      const mark = el("span", v[k].accepted ? "call is-yes" : "call is-no");
      mark.append(el("b", "", fmt.pct0(v[k].yes)), el("small", "", v[k].accepted ? t.accepted : t.rejected));
      if (k !== "result" && v.result) {
        mark.classList.add(v[k].accepted === v.result.accepted ? "is-right" : "is-wrong");
        mark.append(el("span", "sr", ` ${v[k].accepted === v.result.accepted ? t.matches : t.differs}`));
      }
      return mark;
    });
    return [name, ...cells];
  });
  const box = document.getElementById("overview");
  box.replaceChildren(simpleTable([t.col_proposal, ...keys.map((k) => t[`col_${k}`])], rows));
  if (results) box.append(el("p", "bar-note", t.score_wrong_hint));
}

// After the vote: how far each source was from the result, over all proposals with a result
function drawScore(t, fmt) {
  const section = document.getElementById("score-section");
  const scored = meta.proposals.map((p) => verdicts(p)).filter((v) => v.result);
  section.hidden = !results || scored.length === 0;
  if (section.hidden) return;
  const rows = ROWS.filter((k) => scored.some((v) => v[k])).map((k) => {
    const have = scored.filter((v) => v[k]);
    const miss = have.reduce((sum, v) => sum + Math.abs(v[k].yes - v.result.yes), 0) / have.length;
    const right = have.filter((v) => v[k].accepted === v.result.accepted).length;
    return [sourceLabel(k, t[`col_${k}`]), fmt.dec(miss), fill(t.score_of, { n: fmt.int(right), total: fmt.int(have.length) })];
  });
  document.getElementById("score").replaceChildren(simpleTable([t.score_source, t.score_error, t.score_outcomes], rows));
}

// One bar from 0 to 100 percent that fills up to a value, for the turnout (not a yes or no share)
function levelBar(value, label, fmt, lo, hi) {
  const bar = el("div", "level");
  bar.setAttribute("role", "img");
  bar.setAttribute("aria-label", label);
  const filled = el("span", "fill", fmt.pct(value));
  filled.style.width = `${clamp(value)}%`;
  filled.setAttribute("aria-hidden", "true");
  bar.append(filled);
  if (Number.isFinite(lo) && Number.isFinite(hi)) {
    const band = el("span", "band");
    band.setAttribute("aria-hidden", "true");
    band.style.left = `${clamp(lo)}%`;
    band.style.width = `${clamp(hi) - clamp(lo)}%`;
    bar.append(band);
  }
  return bar;
}

// Turnout: the forecast from frozen.json (optional block "turnout") and, after the vote, the
// official turnout from results.json. Hidden when the frozen file has no turnout forecast.
function drawTurnout(t, fmt, dates) {
  const info = frozen?.turnout;
  const section = document.getElementById("turnout-section");
  section.hidden = !(info && Number.isFinite(info.forecast));
  if (section.hidden) return;
  const real = Number.isFinite(results?.turnout) ? results.turnout : null;
  const list = document.getElementById("turnout-bars");

  const official = el("li", "k-result is-real");
  official.append(barHead("result", t.turnout_official, real === null ? t.open : "", null, null));
  if (real !== null) official.append(levelBar(real, fill(t.turnout_bar_label, { value: fmt.pct(real) }), fmt));
  else {
    const empty = el("div", "level is-empty");
    empty.setAttribute("aria-hidden", "true");
    official.append(empty, el("p", "bar-note", fill(t.result_pending_bar, dates)));
  }

  const group = el("li", "predictions");
  group.append(el("p", "group-title", t.predictions_title));
  const estimates = el("ul", "bars");
  const row = el("li", "k-model");
  const metaBox = el("span", "bar-meta");
  const hasRange = Number.isFinite(info.lo) && Number.isFinite(info.hi);
  const range = { lo: fmt.int(info.lo), hi: fmt.int(info.hi), level: fmt.int(info.interval ?? 80) };
  if (hasRange) {
    const short = el("span", "", fill(t.range_short, range));
    short.setAttribute("aria-hidden", "true");
    metaBox.append(short, el("span", "sr", fill(t.turnout_range_label, range)));
  }
  if (real !== null) metaBox.append(el("span", "", fill(t.off_by, { n: fmt.dec(Math.abs(info.forecast - real)) })));
  row.append(barHead("model", t.turnout_model, "", metaBox, null),
    levelBar(info.forecast, fill(t.turnout_bar_label, { value: fmt.pct(info.forecast) }), fmt,
      hasRange ? info.lo : null, hasRange ? info.hi : null));
  estimates.append(row);
  group.append(estimates);
  list.replaceChildren(official, group);
}

function render(lang, t) {
  const num = (digits) => new Intl.NumberFormat(LOCALE[lang], { minimumFractionDigits: digits, maximumFractionDigits: digits });
  const fmt = { // percent with a non-breaking space in every language, as on the pending scale
    pct: (v) => `${num(1).format(v)} %`,
    pct0: (v) => `${num(0).format(v)} %`,
    dec: (v) => num(1).format(v),
    int: (v) => num(0).format(v),
    half: (v) => (Number.isInteger(v) ? num(0).format(v) : num(1).format(v)), // canton votes: half cantons count half
  };
  const fmtDate = new Intl.DateTimeFormat(LOCALE[lang], {
    weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone: TIME_ZONE,
  });
  const fmtTime = new Intl.DateTimeFormat(LOCALE[lang], {
    hour: "2-digit", minute: "2-digit", hourCycle: "h23", timeZone: TIME_ZONE,
  });
  // once frozen, the page states when the predictions were really fixed, not the deadline
  const freeze = new Date(frozen?.frozen_at ?? meta.freeze_at);
  const close = new Date(meta.polls_close_at);
  const dates = {
    date: fmtDate.format(close),
    freeze_date: fmtDate.format(freeze), freeze_time: fmtTime.format(freeze),
    close_date: fmtDate.format(close), close_time: fmtTime.format(close),
  };

  document.documentElement.lang = lang;
  document.title = t.page_title;
  for (const node of document.querySelectorAll("[data-i18n]")) node.textContent = t[node.dataset.i18n];
  // after the vote the introduction speaks in the past tense
  document.getElementById("lede").textContent = fill(results && t.lede_result ? t.lede_result : t.lede, dates);
  document.getElementById("languages").setAttribute("aria-label", t.language_label);
  for (const button of document.querySelectorAll("#languages button")) {
    const active = button.dataset.lang === lang;
    button.setAttribute("aria-pressed", String(active));
  }

  const stage = results ? "result" : frozen ? "frozen" : "pending";
  document.querySelector(".status").classList.toggle("is-frozen", Boolean(frozen));
  document.getElementById("status-title").textContent = t[`status_${stage}_title`];
  // the result file of the Federal Statistical Office says whether the result is still provisional
  const note = stage === "result" && results.provisional ? ` ${t.result_provisional}` : "";
  document.getElementById("status-detail").textContent = fill(t[`status_${stage}_detail`], dates) + note;
  document.querySelector("[data-i18n='proposals_hint']").hidden = Boolean(frozen); // the bars speak for themselves once they are there

  document.getElementById("explorer-link").hidden = !frozen; // the explorer opens with the freeze
  document.getElementById("nav-personas").hidden = !frozen;
  for (const a of document.querySelectorAll("a[data-keep-lang]")) a.href = `${a.getAttribute("href").split("?")[0]}?lang=${lang}`;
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
    item.id = `proposal-${p.id}`;
    item.append(el("h3", "", short || title));
    if (short && short !== title) item.append(el("p", "full-title", title));

    const form = t[`legal_${p.legal_form}`];
    const shown = `${short || ""} ${title}`.toLowerCase();
    const needs = p.double_majority ? t.needs_voters_cantons : t.needs_voters;
    item.append(el("p", "needs", shown.includes(form.toLowerCase()) ? needs : `${form}. ${needs}`));

    const prediction = frozen?.proposals?.[p.id];
    if (prediction && sourcesDisagree(verdicts(p))) item.append(disagreeBadge("p", t));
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

  drawScore(t, fmt);
  drawOverview(lang, t, fmt);
  drawTurnout(t, fmt, dates);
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
  // ?view=present: larger type and less text, for the projector
  if (new URLSearchParams(location.search).get("view") === "present") document.body.classList.add("present");
  const lang = pickLanguage();
  let frozenText;
  [meta, frozenText, results, cantonShapes] = await Promise.all([
    getJson("data/proposals.json"), getText("data/frozen.json"), getJson("data/results.json"), getJson("data/cantons_map.json"),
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
