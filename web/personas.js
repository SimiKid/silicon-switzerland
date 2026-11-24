// Silicon Switzerland persona explorer.
// Reads data/proposals.json (titles, freeze time), data/personas/personas.json and one
// data/personas/<proposal>.json per proposal, and i18n/<language>.json plus
// i18n/personas.<language>.json for the interface text. The persona files are written by
// src/export_web.py only once the predictions are frozen; until then the page says when it opens.
// No number is written in this file or in the HTML. The file formats are in docs/frontend.md.
// Every persona is simulated, and every card says so.

const LANGS = ["de", "fr", "it", "en"];
const LOCALE = { de: "de-CH", fr: "fr-FR", it: "it-IT", en: "en-GB" }; // as on the dashboard
const TIME_ZONE = "Europe/Zurich";
const PAGE = 24; // cards shown at a time
const LEAN_YES_FROM = 50; // same rule as parse_answer in src/silicon.py: yes from 50 upwards
const NARROW = 16; // a bar part narrower than this many percent shows no number
const AGE_ORDER = ["18-29", "30-44", "45-64", "65+"];
const PARTY_ORDER = ["svp", "sps", "fdp", "mitte", "gps", "glp", "evp", "edu", "pda", "lega", "mcg", "lps", "ucsp", "other", "none"];
const DEFAULTS = { proposal: "", canton: "", age: "", party: "", lean: "", sort: "mixed" };

const state = {
  lang: "en",
  t: null,
  meta: null,
  index: null, // personas.json
  rows: [],
  answers: {}, // proposal id -> contents of <proposal>.json
  filters: { ...DEFAULTS },
  shown: PAGE,
  matching: [],
};

async function getJson(path) {
  try {
    const res = await fetch(path, { cache: "no-store" });
    if (!res.ok) return null;
    return await res.json();
  } catch {
    return null;
  }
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
  return String(template ?? "").replace(/\{(\w+)\}/g, (_, key) => values[key] ?? "");
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function formats(lang) {
  const num = (digits) => new Intl.NumberFormat(LOCALE[lang], { minimumFractionDigits: digits, maximumFractionDigits: digits });
  return {
    pct: (v, digits = 0) => `${num(digits).format(v)} %`,
    int: (v) => num(0).format(v),
  };
}

// Stable mixed order, so the first cards are not all from Zurich (the persona file is sorted by canton)
function hash(text) {
  let h = 0x811c9dc5;
  for (let i = 0; i < text.length; i++) h = Math.imul(h ^ text.charCodeAt(i), 0x01000193) >>> 0;
  return h;
}

// Split bar: yes fills from the left in the colour of the simulated voters, no from the right
function split(yes, digits) {
  const { t } = state;
  const fmt = formats(state.lang);
  const no = 100 - yes;
  const bar = el("div", "split small");
  bar.setAttribute("role", "img");
  bar.setAttribute("aria-label", fill(t.bar_label, { yes: fmt.pct(yes, digits), no: fmt.pct(no, digits) }));
  const y = el("span", "y");
  const n = el("span", "n");
  y.style.width = `${Math.min(100, Math.max(0, yes))}%`;
  for (const [part, value] of [[y, yes], [n, no]]) {
    part.setAttribute("aria-hidden", "true");
    if (value >= NARROW) part.textContent = fmt.pct(value, digits);
    else part.classList.add("is-narrow");
    if (value <= 0) part.classList.add("is-empty");
    if (value >= 100) part.classList.add("is-full");
  }
  bar.append(y, n);
  return bar;
}

function partyLabel(row) {
  const { t } = state;
  if (row.party === "none" || row.attachment === "none") return t.party.none;
  const name = t.party[row.party] ?? row.party.toUpperCase();
  return row.attachment === "lean" ? fill(t.party_lean, { party: name }) : name;
}

function card(i, answers) {
  const { t } = state;
  const row = state.rows[i];
  const item = el("li", "person card k-silicon");
  const who = el("div", "who");
  who.append(el("span", "tag", t.card_tag), el("span", "pid", row.persona_id));
  const facts = el("ul", "facts");
  for (const fact of [t.canton[row.canton], t.age[row.age_band], t.sex[row.sex], partyLabel(row),
    t.education[row.education], t.urban[row.urban]]) {
    if (fact) facts.append(el("li", "", fact));
  }
  item.append(who, split(answers.yes_probability[i], 0), facts,
    el("blockquote", "", fill(t.quote, { text: answers.reason[i] })));
  return item;
}

function options(select, entries, value) {
  select.replaceChildren(...entries.map(([v, label]) => {
    const option = el("option", "", label);
    option.value = v;
    return option;
  }));
  select.value = entries.some(([v]) => v === value) ? value : entries[0][0];
  return select.value;
}

function present(field) {
  return new Set(state.rows.map((row) => row[field]));
}

// Fill the selects in the current language and keep the chosen values where they still exist
function buildFilters() {
  const { t, lang, meta, index, filters } = state;
  const collator = new Intl.Collator(LOCALE[lang]);
  const available = new Set(index.proposals.map((p) => p.id));
  const proposals = meta.proposals.filter((p) => available.has(p.id)).map((p) => [p.id, p.short[lang] || p.title[lang]]);
  filters.proposal = options(document.getElementById("f-proposal"), proposals, filters.proposal);

  const cantons = [...present("canton")].map((c) => [c, t.canton[c] ?? c.toUpperCase()])
    .sort((a, b) => collator.compare(a[1], b[1]));
  filters.canton = options(document.getElementById("f-canton"), [["", t.all_cantons], ...cantons], filters.canton);

  const ages = present("age_band");
  filters.age = options(document.getElementById("f-age"),
    [["", t.all_ages], ...AGE_ORDER.filter((a) => ages.has(a)).map((a) => [a, t.age[a]])], filters.age);

  const parties = present("party");
  const order = [...PARTY_ORDER.filter((p) => parties.has(p)), ...[...parties].filter((p) => !PARTY_ORDER.includes(p))];
  filters.party = options(document.getElementById("f-party"),
    [["", t.all_parties], ...order.map((p) => [p, t.party[p] ?? p.toUpperCase()])], filters.party);

  filters.lean = options(document.getElementById("f-lean"),
    [["", t.lean_all], ["yes", t.lean_yes], ["no", t.lean_no]], filters.lean);
  filters.sort = options(document.getElementById("f-sort"),
    [["mixed", t.sort_mixed], ["yes", t.sort_yes], ["no", t.sort_no]], filters.sort);
}

function writeUrl() {
  const url = new URL(location.href);
  for (const [key, value] of Object.entries(state.filters)) {
    if (value && value !== DEFAULTS[key]) url.searchParams.set(key, value);
    else url.searchParams.delete(key);
  }
  history.replaceState(null, "", url);
}

function showStatus(title, detail) {
  document.getElementById("status").hidden = false;
  document.getElementById("status-title").textContent = title;
  document.getElementById("status-detail").textContent = detail ?? "";
}

async function loadAnswers(id) {
  if (!state.answers[id]) {
    const file = state.index.proposals.find((p) => p.id === id)?.file;
    const data = file ? await getJson(`data/personas/${file}`) : null;
    if (!data || !Array.isArray(data.yes_probability) || data.yes_probability.length !== state.rows.length) return null;
    state.answers[id] = data;
  }
  return state.answers[id];
}

function appendCards(answers, from) {
  const list = document.getElementById("people");
  const end = Math.min(state.matching.length, state.shown);
  for (let k = from; k < end; k++) list.append(card(state.matching[k], answers));
  const fmt = formats(state.lang);
  const left = state.matching.length - end;
  const more = document.getElementById("more");
  more.hidden = left <= 0;
  more.textContent = fill(state.t.show_more, { k: fmt.int(Math.min(PAGE, left)) });
  const shown = document.getElementById("shown");
  shown.hidden = state.matching.length === 0;
  shown.textContent = fill(state.t.shown, { shown: fmt.int(end), n: fmt.int(state.matching.length) });
}

async function renderList() {
  const { t, filters, rows } = state;
  const answers = await loadAnswers(filters.proposal);
  if (!answers) {
    document.getElementById("explorer").hidden = true;
    showStatus(t.error_title, t.error_detail);
    return;
  }
  document.getElementById("status").hidden = true;
  document.getElementById("explorer").hidden = false;
  const p = answers.yes_probability;
  const withAnswer = rows.map((_, i) => i).filter((i) => Number.isFinite(p[i]));
  const matching = withAnswer.filter((i) => {
    const row = rows[i];
    if (filters.canton && row.canton !== filters.canton) return false;
    if (filters.age && row.age_band !== filters.age) return false;
    if (filters.party && row.party !== filters.party) return false;
    if (filters.lean === "yes" && p[i] < LEAN_YES_FROM) return false;
    if (filters.lean === "no" && p[i] >= LEAN_YES_FROM) return false;
    return true;
  });
  const key = (i) => hash(rows[i].persona_id);
  const sign = filters.sort === "yes" ? -1 : filters.sort === "no" ? 1 : 0;
  matching.sort((a, b) => sign * (p[a] - p[b]) || key(a) - key(b));
  state.matching = matching;

  const fmt = formats(state.lang);
  const n = matching.length;
  const total = fmt.int(withAnswer.length);
  document.getElementById("summary-line").textContent =
    n === 0 ? t.summary_none : n === 1 ? fill(t.summary_one, { total }) : fill(t.summary, { n: fmt.int(n), total });
  document.getElementById("summary-bar").hidden = n === 0;
  if (n > 0) {
    const mean = matching.reduce((sum, i) => sum + p[i], 0) / n;
    document.getElementById("summary-split").replaceChildren(split(mean, 1));
  }
  document.getElementById("people").replaceChildren();
  appendCards(answers, 0);
}

function renderTexts() {
  const { t, lang, meta, index } = state;
  document.documentElement.lang = lang;
  document.title = t.page_title;
  for (const node of document.querySelectorAll("[data-i18n]")) node.textContent = t[node.dataset.i18n] ?? "";
  const fmt = formats(lang);
  document.getElementById("lede").textContent = index
    ? fill(t.lede, { total: fmt.int(index.personas.length) }) : t.lede_closed;
  document.getElementById("footer").textContent = t.footer ?? "";
  document.getElementById("languages").setAttribute("aria-label", t.language_label ?? "Language");
  document.getElementById("filters").setAttribute("aria-label", t.filters_label);
  const home = document.getElementById("home");
  home.title = t.home_label;
  home.href = `index.html?lang=${lang}`;
  for (const a of document.querySelectorAll("a[data-keep-lang]")) a.href = `${a.getAttribute("href").split("?")[0]}?lang=${lang}`;
  for (const button of document.querySelectorAll("#languages button")) {
    button.setAttribute("aria-pressed", String(button.dataset.lang === lang));
  }
  if (!meta) {
    showStatus(t.error_title, t.error_detail);
    return;
  }
  if (!index) {
    const freeze = new Date(meta.freeze_at);
    const date = new Intl.DateTimeFormat(LOCALE[lang], {
      weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone: TIME_ZONE,
    }).format(freeze);
    const time = new Intl.DateTimeFormat(LOCALE[lang], { hour: "2-digit", minute: "2-digit", hourCycle: "h23", timeZone: TIME_ZONE })
      .format(freeze);
    showStatus(t.closed_title, fill(t.closed_detail, { freeze_date: date, freeze_time: time }));
  }
}

async function setLanguage(lang, remember) {
  const [base, own] = await Promise.all([getJson(`i18n/${lang}.json`), getJson(`i18n/personas.${lang}.json`)]);
  if (!own) return;
  state.lang = lang;
  state.t = { ...(base || {}), ...own, footer: base?.footer, language_label: base?.language_label };
  if (remember) {
    try { localStorage.setItem("lang", lang); } catch { /* ignore */ }
    const url = new URL(location.href);
    url.searchParams.set("lang", lang);
    history.replaceState(null, "", url);
  }
  renderTexts();
  if (state.meta && state.index) {
    buildFilters();
    await renderList();
  }
}

function readUrl() {
  const params = new URLSearchParams(location.search);
  for (const key of Object.keys(DEFAULTS)) {
    const value = params.get(key);
    if (value !== null) state.filters[key] = value;
  }
}

async function main() {
  const lang = pickLanguage();
  [state.meta, state.index] = await Promise.all([getJson("data/proposals.json"), getJson("data/personas/personas.json")]);
  const index = state.index;
  if (index && Array.isArray(index.fields) && Array.isArray(index.personas) && Array.isArray(index.proposals)) {
    state.rows = index.personas.map((r) => Object.fromEntries(index.fields.map((f, k) => [f, r[k]])));
  } else {
    state.index = null; // no data yet (before the freeze) or a broken file: the explorer stays closed
  }
  readUrl();

  for (const button of document.querySelectorAll("#languages button")) {
    button.addEventListener("click", () => setLanguage(button.dataset.lang, true));
  }
  const form = document.getElementById("filters");
  form.addEventListener("submit", (event) => event.preventDefault());
  form.addEventListener("change", (event) => {
    const key = event.target.name;
    if (!(key in DEFAULTS)) return;
    state.filters[key] = event.target.value;
    state.shown = PAGE;
    writeUrl();
    renderList();
  });
  document.getElementById("reset").addEventListener("click", () => {
    state.filters = { ...DEFAULTS, proposal: state.filters.proposal };
    state.shown = PAGE;
    buildFilters();
    writeUrl();
    renderList();
  });
  document.getElementById("more").addEventListener("click", () => {
    const from = Math.min(state.shown, state.matching.length);
    state.shown += PAGE;
    appendCards(state.answers[state.filters.proposal], from);
  });

  await setLanguage(lang, false);
  if (!state.t) showStatus("The explorer could not load its data", "Reload the page.");
}

main();
