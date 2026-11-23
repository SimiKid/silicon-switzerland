// Silicon Switzerland dashboard.
// Reads data/proposals.json (always), data/frozen.json (exists only after the freeze),
// data/results.json (exists only after the vote) and i18n/<language>.json for the interface text.
// No number is written in this file or in the HTML. The file formats are in docs/frontend.md.

const LANGS = ["de", "fr", "it", "en"];
const LOCALE = { de: "de-CH", fr: "fr-FR", it: "it-IT", en: "en-GB" }; // fr-CH and it-CH put a comma after the weekday
const TIME_ZONE = "Europe/Zurich";
const ROWS = ["silicon", "model", "poll"]; // order of the rows in each proposal card

let meta = null;
let frozen = null;
let frozenHash = null;
let results = null;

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

// One row of a proposal card: label and value, then a lane with the marker and its range
function plotRow(key, label, entry, result, t, fmt) {
  const row = el("li", `row row-${key}`);
  const head = el("div", "row-head");
  const name = el("span", "row-label");
  name.append(el("span", `mark mark-${key}`), el("span", "", label));
  const value = el("span", "row-value");
  value.append(el("strong", "", fmt.pct(entry.yes)));
  const hasRange = Number.isFinite(entry.lo) && Number.isFinite(entry.hi);
  if (hasRange) {
    const range = el("span", "row-range", `${fmt.int(entry.lo)}–${fmt.int(entry.hi)}`);
    range.setAttribute("aria-hidden", "true");
    value.append(range, el("span", "sr", fill(t.range_label, { lo: fmt.int(entry.lo), hi: fmt.int(entry.hi) })));
  }
  if (result !== null && key !== "result") {
    value.append(el("span", "row-error", fill(t.off_by, { n: fmt.dec(Math.abs(entry.yes - result)) })));
  }
  head.append(name, value);

  const lane = el("div", "lane");
  lane.setAttribute("aria-hidden", "true");
  if (hasRange) {
    const band = el("span", "band");
    band.style.left = `${clamp(entry.lo)}%`;
    band.style.width = `${clamp(entry.hi) - clamp(entry.lo)}%`;
    lane.append(band);
  }
  if (result !== null) {
    const line = el("span", "result-line");
    line.style.left = `${clamp(result)}%`;
    lane.append(line);
  }
  const marker = el("span", `marker marker-${key}`);
  marker.style.left = `${clamp(entry.yes)}%`;
  lane.append(marker);
  row.append(head, lane);

  if (key === "poll" && Number.isFinite(entry.yes_pct)) {
    row.append(el("p", "row-note", fill(t.poll_raw, {
      yes: fmt.pct0(entry.yes_pct), no: fmt.pct0(entry.no_pct), undecided: fmt.pct0(entry.undecided_pct),
    })));
  }
  return row;
}

function plot(prediction, result, t, fmt) {
  const box = el("div", "plot");
  const rows = el("ul", "rows");
  for (const key of ROWS) {
    const entry = prediction[key];
    if (entry && Number.isFinite(entry.yes)) rows.append(plotRow(key, t[`legend_${key}`], entry, result, t, fmt));
  }
  if (result !== null) rows.append(plotRow("result", t.legend_result, { yes: result }, result, t, fmt));
  const ticks = el("div", "ticks");
  ticks.setAttribute("aria-hidden", "true");
  ticks.append(el("span", "", fmt.pct0(0)), el("span", "", fmt.pct0(50)), el("span", "", fmt.pct0(100)));
  box.append(rows, ticks);
  return box;
}

function render(lang, t) {
  const fmtDate = new Intl.DateTimeFormat(LOCALE[lang], {
    weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone: TIME_ZONE,
  });
  const fmtTime = new Intl.DateTimeFormat(LOCALE[lang], {
    hour: "2-digit", minute: "2-digit", hourCycle: "h23", timeZone: TIME_ZONE,
  });
  const num = (digits) => new Intl.NumberFormat(LOCALE[lang], { minimumFractionDigits: digits, maximumFractionDigits: digits });
  const fmt = { // percent with a non-breaking space in every language, as on the pending scale
    pct: (v) => `${num(1).format(v)} %`,
    pct0: (v) => `${num(0).format(v)} %`,
    dec: (v) => num(1).format(v),
    int: (v) => num(0).format(v),
  };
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
      const result = results?.proposals?.[p.id]?.yes;
      item.append(plot(prediction, Number.isFinite(result) ? result : null, t, fmt));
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
