// Class poll, presenter view for the projector.
// Join screen with QR code and live count, then per proposal three steps: the predicted class vote,
// the live class vote, Switzerland's official result. Reads /api/poll/summary every few seconds,
// ../data/proposals.json and, once it exists, ../data/results.json. Every successful summary is
// kept in localStorage, so the view still works from that snapshot if the network fails.

import {
  $, API, LOCALE, TIME_ZONE, applyTexts, el, fill, getJson, loadTexts, onLanguage, pickLanguage,
  pollProposals, proposalName, rememberLanguage, store,
} from "./common.js";

const MIN_COUNT = 5; // privacy rule in docs/frontend.md, the API enforces the same (MIN_COUNT in api/server.py)
const REFRESH_MS = 3000;
const SNAPSHOT_KEY = "poll-snapshot";
const PHASES = 3; // predicted, class, result

let lang = "en";
let t = null;
let meta = null;
let results = null;
let summary = null;   // last summary from the API, or the stored snapshot
let summaryAt = null; // when that summary was fetched
let online = null;    // null before the first request, then true or false
let step = 0;
let qr = null;        // { size, path } of the QR code for the phone page

const phoneUrl = (() => {
  const url = new URL("./", location.href);
  url.search = "";
  url.hash = "";
  return url;
})();
const shownUrl = `${phoneUrl.host}${phoneUrl.pathname}`;

const steps = () => [
  { kind: "join" },
  ...meta.proposals.flatMap((_, i) => Array.from({ length: PHASES }, (__, phase) => ({ kind: "proposal", i, phase }))),
];

const num = (digits) => new Intl.NumberFormat(LOCALE[lang], { minimumFractionDigits: digits, maximumFractionDigits: digits });
const pct = (v, digits = 0) => `${num(digits).format(v)} %`;
const clamp = (v) => Math.min(100, Math.max(0, v));

function answersWord(n) {
  return new Intl.PluralRules(LOCALE[lang]).select(n) === "one" ? t.answers_one : t.answers_other;
}

function qrSvg(className) {
  const box = el("div", className);
  if (!qr && typeof qrcode === "function") {
    qrcode.stringToBytes = qrcode.stringToBytesFuncs["UTF-8"];
    const code = qrcode(0, "M");
    code.addData(phoneUrl.href);
    code.make();
    const n = code.getModuleCount();
    const quiet = 4;
    let path = "";
    for (let r = 0; r < n; r += 1) {
      for (let c = 0; c < n; c += 1) if (code.isDark(r, c)) path += `M${c + quiet} ${r + quiet}h1v1h-1z`;
    }
    qr = { size: n + 2 * quiet, path };
  }
  if (!qr) return box;
  const NS = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("viewBox", `0 0 ${qr.size} ${qr.size}`);
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", fill(t.qr_label, { url: shownUrl }));
  svg.setAttribute("shape-rendering", "crispEdges");
  const bg = document.createElementNS(NS, "rect");
  bg.setAttribute("width", qr.size);
  bg.setAttribute("height", qr.size);
  bg.setAttribute("fill", "#ffffff"); // dark modules on white in both modes, so every camera reads it
  const dots = document.createElementNS(NS, "path");
  dots.setAttribute("d", qr.path);
  dots.setAttribute("fill", "#000000");
  svg.append(bg, dots);
  box.append(svg);
  return box;
}

function countLine(className) {
  const line = el("p", className);
  const n = summary ? summary.count : null;
  line.append(el("strong", "", n === null ? "–" : num(0).format(n)), el("span", "", answersWord(n ?? 0)));
  return line;
}

// The poll's numbers exist only from MIN_COUNT answers on. Below that the API sends the count alone.
function entryFor(id) {
  if (!summary || summary.count < MIN_COUNT) return null;
  return summary.proposals?.[id] ?? null;
}

function split(yes, digits, decision) {
  const box = el("div", "split big");
  box.setAttribute("role", "img");
  const label = fill(t.split_label, { yes: pct(yes, digits), no: pct(100 - yes, digits) });
  box.setAttribute("aria-label", decision ? `${label}. ${decision}` : label);
  const y = el("span", "y");
  if (yes >= 10) y.append(el("b", "", t.yes), ` ${pct(yes, digits)}`);
  const n = el("span", "n");
  if (100 - yes >= 10) n.append(`${pct(100 - yes, digits)} `, el("b", "", t.no));
  y.style.width = `${clamp(yes)}%`;
  if (yes <= 0) y.hidden = true;
  if (yes >= 100) n.hidden = true;
  if (yes <= 0) n.classList.add("whole");
  if (yes >= 100) y.classList.add("whole");
  box.append(y, n);
  return box;
}

// The class has no cantons, so accepted here means a majority of the people who answered
const majority = (yes) => (yes > 50 ? t.accepted : t.rejected);

// Label on the left, the decision (yes, no, accepted, rejected) centred above the 50 percent line,
// counts on the right
// The same icons as on the dashboard: a chip for the simulated class, a person for real people
const ICONS = {
  ai: "M6 4.5h4a1.5 1.5 0 0 1 1.5 1.5v4a1.5 1.5 0 0 1-1.5 1.5H6A1.5 1.5 0 0 1 4.5 10V6A1.5 1.5 0 0 1 6 4.5zM6.5 1.5v3M9.5 1.5v3M6.5 11.5v3M9.5 11.5v3M1.5 6.5h3M1.5 9.5h3M11.5 6.5h3M11.5 9.5h3",
  human: "M8 7.5a2.75 2.75 0 1 0 0-5.5 2.75 2.75 0 0 0 0 5.5zM2.5 14.5c0-3 2.5-5 5.5-5s5.5 2 5.5 5",
};

function sourceLabel(kind, label) {
  const box = el("span", "source");
  const icon = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  icon.setAttribute("viewBox", "0 0 16 16");
  icon.setAttribute("aria-hidden", "true");
  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  path.setAttribute("d", ICONS[kind === "k-silicon" ? "ai" : "human"]);
  icon.append(path);
  box.append(icon, el("span", "", label));
  return box;
}

function row(kind, label, body, metaText, decision) {
  const item = el("div", `stage-row ${kind}`);
  const head = el("div", "bar-head");
  // Blue when accepted, red when rejected, neutral while open
  const tone = decision === t.accepted ? " is-yes" : decision === t.rejected ? " is-no" : decision === t.open ? " is-open" : "";
  const mid = el("span", `decision${tone}`, decision ?? "");
  mid.setAttribute("aria-hidden", "true"); // the bar's own label says it
  head.append(sourceLabel(kind, label), mid, el("span", "bar-meta", metaText ?? ""));
  item.append(head, body);
  return item;
}

const empty = (text) => el("div", "empty-bar", text);

// The official result before it is known: the same bar, empty, with its 50 percent line
function emptySplit() {
  const bar = el("div", "split big is-empty");
  bar.setAttribute("aria-hidden", "true"); // the row says the result is pending
  const yes = el("span"), no = el("span");
  yes.append(el("b", "", t.yes), " –\u00a0%");
  no.append("–\u00a0% ", el("b", "", t.no));
  bar.append(yes, no);
  return bar;
}

function joinView() {
  const wrap = el("div", "join");
  const text = el("div", "join-text");
  const url = el("p", "join-url");
  url.append(`${t.join_or} `, el("strong", "", shownUrl));
  text.append(
    el("h1", "", t.join_title),
    el("p", "lede", t.join_lede),
    url,
    countLine("count"),
    el("p", "stage-note", fill(t.min_note, { n: MIN_COUNT })),
    el("p", "stage-note", t.question_note),
  );
  wrap.append(text, qrSvg("qr qr-large"));
  return wrap;
}

function proposalView(i, phase) {
  const p = meta.proposals[i];
  const entry = entryFor(p.id);
  const wrap = el("div", "prop");

  const head = el("div", "prop-head");
  const name = proposalName(p, lang);
  const size = name.length > 70 ? "is-longer" : name.length > 34 ? "is-long" : "";
  head.append(el("p", "step-label", fill(t.proposal_of, { i: i + 1, n: meta.proposals.length })), el("h1", size, name));
  if (p.title[lang] !== name) head.append(el("p", "full-title", p.title[lang]));
  const side = el("div", "prop-side");
  side.append(qrSvg("qr qr-small"), countLine("count count-small"));
  wrap.append(head, side);

  const tooFew = fill(t.too_few, { n: MIN_COUNT });
  const bars = el("div", "stage-bars");

  let predicted;
  if (!entry) predicted = empty(tooFew);
  else if (!Number.isFinite(entry.predicted_yes)) predicted = empty(t.prediction_missing);
  const predictedDecision = entry && Number.isFinite(entry.predicted_yes) ? majority(entry.predicted_yes) : null;
  if (predictedDecision) predicted = split(entry.predicted_yes, 0, predictedDecision);
  bars.append(row("k-silicon", t.row_predicted, predicted, "", predictedDecision));

  let live = empty(t.not_revealed);
  let liveMeta = "";
  let liveDecision = null;
  if (phase >= 1 && !entry) live = empty(tooFew);
  else if (phase >= 1) {
    const total = entry.yes + entry.no;
    const share = total > 0 ? (100 * entry.yes) / total : null;
    if (share !== null) liveDecision = majority(share);
    live = share !== null ? split(share, 0, liveDecision) : empty(tooFew);
    liveMeta = fill(t.class_counts, { yes: num(0).format(entry.yes), no: num(0).format(entry.no) });
  }
  bars.append(row("k-poll", t.row_class, live, liveMeta, liveDecision));

  const result = results?.proposals?.[p.id]?.yes;
  const accepted = results?.proposals?.[p.id]?.accepted;
  // The legal outcome needs the cantons too, so it is shown only when results.json states it
  const outcome = typeof accepted === "boolean" ? (accepted ? t.accepted : t.rejected) : null;
  const officialDecision = phase < 2 ? null : Number.isFinite(result) ? outcome ?? majority(result) : t.open;
  let official = empty(t.not_revealed);
  if (phase >= 2) official = Number.isFinite(result) ? split(result, 1, officialDecision) : emptySplit();
  const officialMeta = phase >= 2 && !Number.isFinite(result) ? t.result_pending : "";
  bars.append(row("k-result", t.row_result, official, officialMeta, officialDecision));

  const notes = el("div", "stage-notes");
  notes.append(el("p", "stage-note", `${t.question_note} ${t.prediction_note}`));
  wrap.append(bars, notes);
  return wrap;
}

// Shrinks the big type step by step until the view fits the window, for projectors and browser
// windows smaller than the design size. On narrow screens the page scrolls instead.
function fit() {
  const body = document.body;
  let scale = 1;
  body.style.setProperty("--fit", "1");
  if (window.innerWidth < 700) return;
  while (scale > 0.6 && document.documentElement.scrollHeight > window.innerHeight + 1) {
    scale -= 0.05;
    body.style.setProperty("--fit", scale.toFixed(2));
  }
}

function renderView() {
  const all = steps();
  const s = all[step];
  $("view").replaceChildren(s.kind === "join" ? joinView() : proposalView(s.i, s.phase));
  $("prev").disabled = step === 0;
  $("next").disabled = step === all.length - 1;
  $("step-info").textContent = fill(t.step_info, { i: step + 1, n: all.length });
  fit();
}

function renderLive() {
  const live = $("live");
  live.classList.toggle("is-offline", online === false);
  if (online === null) live.textContent = "";
  else if (online) live.textContent = t.live;
  else if (summary && summaryAt) {
    const time = new Intl.DateTimeFormat(LOCALE[lang], {
      hour: "2-digit", minute: "2-digit", hourCycle: "h23", timeZone: TIME_ZONE,
    }).format(summaryAt);
    live.textContent = fill(t.offline_snapshot, { time });
  } else live.textContent = t.offline_none;
}

function render() {
  applyTexts(lang, t, "present_page_title");
  renderView();
  renderLive();
  fit(); // the live line can change the height of the controls
}

async function refresh() {
  const data = await getJson(`${API}/summary`, 4000);
  if (data && Number.isInteger(data.count)) {
    summary = data;
    summaryAt = new Date();
    online = true;
    store.set(SNAPSHOT_KEY, { at: summaryAt.toISOString(), summary });
  } else {
    online = false;
    if (!summary) {
      const snap = store.get(SNAPSHOT_KEY);
      if (snap && Number.isInteger(snap.summary?.count)) {
        summary = snap.summary;
        summaryAt = new Date(snap.at);
      }
    }
  }
  if (t) render();
}

function loop() {
  if (!document.hidden) refresh();
  setTimeout(loop, REFRESH_MS);
}

function go(next) {
  const last = steps().length - 1;
  step = Math.min(last, Math.max(0, next));
  const url = new URL(location.href);
  url.hash = step ? String(step) : "";
  history.replaceState(null, "", url);
  renderView();
}

async function reset() {
  const msg = $("admin-msg");
  const key = $("key").value;
  if (!key) {
    msg.textContent = t.reset_wrong;
    return;
  }
  if (!window.confirm(t.reset_confirm)) return;
  let res = null;
  try {
    // The key travels in a header, never in the URL
    res = await fetch(`${API}/reset`, { method: "POST", headers: { "X-Presenter-Key": key }, body: "", cache: "no-store" });
  } catch { /* handled below */ }
  if (res?.ok) {
    store.remove(SNAPSHOT_KEY); // the stored snapshot is poll data too
    summary = { count: 0 };
    summaryAt = new Date();
    $("key").value = "";
    msg.textContent = t.reset_done;
    render();
    return;
  }
  msg.textContent = !res ? t.reset_failed : res.status === 403 ? t.reset_wrong : res.status === 503 ? t.reset_off : t.reset_failed;
}

function wire() {
  $("prev").addEventListener("click", () => go(step - 1));
  $("next").addEventListener("click", () => go(step + 1));
  document.addEventListener("keydown", (event) => {
    if (event.altKey || event.ctrlKey || event.metaKey || $("admin").open) return;
    if (event.target.closest?.("input, textarea, select")) return;
    const forward = ["ArrowRight", "ArrowDown", "PageDown"];
    const back = ["ArrowLeft", "ArrowUp", "PageUp"];
    if (forward.includes(event.key)) go(step + 1);
    else if (back.includes(event.key)) go(step - 1);
    else if (event.key === "Home") go(0);
    else if (event.key === "End") go(steps().length - 1);
    else return;
    event.preventDefault();
  });
  $("open-admin").addEventListener("click", () => {
    $("admin-msg").textContent = "";
    $("admin").showModal();
    $("key").focus();
  });
  $("reset").addEventListener("click", reset);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });
  window.addEventListener("resize", fit);
  onLanguage(async (next) => {
    const texts = await loadTexts(next);
    if (!texts) return;
    lang = next;
    t = texts;
    rememberLanguage(lang);
    render();
  });
}

async function main() {
  lang = pickLanguage();
  [meta, t, results] = await Promise.all([
    getJson("../data/proposals.json"), loadTexts(lang), getJson("../data/results.json"),
  ]);
  if (!meta || !t) {
    $("view").replaceChildren(el("h1", "", "The presenter view could not load its data. Reload the page."));
    return;
  }
  meta = await pollProposals(meta);
  const fromHash = Number.parseInt(location.hash.slice(1), 10);
  if (Number.isInteger(fromHash)) step = Math.min(steps().length - 1, Math.max(0, fromHash));
  wire();
  render();
  loop();
}

main();
