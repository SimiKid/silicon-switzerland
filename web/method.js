// Method and findings page.
// Text: i18n/method.<language>.json (German and English).
// Numbers: data/method.json and data/frozen.json, written by src/export_web.py from the output
// files. No number of ours is written in this file, in the HTML or in the text files: the text
// holds placeholders like {personas} that are filled here.

const LANGS = ["de", "en"];
const LOCALE = { de: "de-CH", en: "en-GB" };

let proposalNames = {}; // compact proposal names from data/proposals.json

async function getJson(path) {
  try {
    const res = await fetch(path, { cache: "no-store" });
    return res.ok ? await res.json() : null;
  } catch { return null; }
}

function pickLanguage() {
  const fromUrl = new URLSearchParams(location.search).get("lang");
  if (LANGS.includes(fromUrl)) return fromUrl;
  try {
    const stored = localStorage.getItem("lang");
    if (LANGS.includes(stored)) return stored;
  } catch { /* storage can be blocked */ }
  for (const pref of navigator.languages || [navigator.language || ""]) {
    const short = pref.slice(0, 2).toLowerCase();
    if (LANGS.includes(short)) return short;
  }
  return "en";
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

const fill = (template, values) => template.replace(/\{(\w+)\}/g, (_, key) => values[key] ?? "");

function table(head, rows, note) {
  const wrap = el("div", "table-wrap");
  const t = el("table", "data");
  const hr = el("tr");
  head.forEach((h, i) => { const th = el("th", i ? "num" : "", h); th.scope = "col"; hr.append(th); });
  const thead = el("thead"); thead.append(hr);
  const tbody = el("tbody");
  for (const row of rows) {
    const tr = el("tr", row.className || "");
    row.cells.forEach((c, i) => {
      const cell = el(i ? "td" : "th", i ? "num" : "", c);
      if (!i) cell.scope = "row";
      tr.append(cell);
    });
    tbody.append(tr);
  }
  t.append(thead, tbody);
  wrap.append(t);
  if (note) wrap.append(el("p", "bar-note", note));
  return wrap;
}

function render(lang, base, text, data, frozen, results) {
  const num = (digits) => new Intl.NumberFormat(LOCALE[lang], { minimumFractionDigits: digits, maximumFractionDigits: digits });
  const d1 = (v) => num(1).format(v), d2 = (v) => num(2).format(v), d0 = (v) => num(0).format(v);
  const signed = (v) => (v > 0 ? "+" : v < 0 ? "\u2212" : "") + d1(Math.abs(v));
  const L = text.labels;
  const bt = data.backtest, to = data.turnout, m = data.model;
  const effect = Object.fromEntries(to.effect.map((e) => [e.type, e]));
  const when = frozen?.frozen_at ? new Intl.DateTimeFormat(LOCALE[lang], {
    day: "numeric", month: "long", year: "numeric", hour: "2-digit", minute: "2-digit", hourCycle: "h23", timeZone: "Europe/Zurich",
  }).format(new Date(frozen.frozen_at)) : "";
  const ev = data.evaluation, score = Object.fromEntries(ev.forecasts.map((f) => [f.key, f]));
  const periods = Object.fromEntries(data.by_period.map((r) => [r.key, r]));
  const nProps = ev.proposals.length;
  const realTurnout = results?.turnout;
  const values = {
    n_props: d0(nProps), sil_miss: d1(score.silicon.miss), model_miss: d1(score.model.miss), poll_miss: d1(score.poll.miss),
    sil_right: d0(score.silicon.outcomes_right), sil_inside: d0(score.silicon.inside_range), model_inside: d0(score.model.inside_range),
    haiku_miss: d1(score.silicon_haiku_v3.miss), old_sil: d1(periods.old.silicon), old_model: d1(periods.old.model),
    cut_sil: d1(periods.after_cutoff.silicon), floor_spread: d1(data.floor.spread), floor_votes: d0(data.floor.votes),
    floor_corr: d2(data.floor.correlation), pm_n: d0(data.poll_model.proposals), pm_without: d1(data.poll_model.without_poll),
    pm_with: d1(data.poll_model.model_with_poll), pm_corrected: d1(data.poll_model.poll_corrected),
    turnout_real: Number.isFinite(realTurnout) ? d1(realTurnout) : "",
    frozen_at: when, personas: d0(data.facts.personas), ideas_tested: d0(data.facts.ideas_tested), cost: d2(data.facts.persona_api_cost_usd),
    n_all: d0(m.selection.n + m.test.n), model_hit: d0(m.test.outcome_hit), model_error_test: d1(m.test.error),
    poll_bias: d1(bt.poll_bias), smi_corr: d2(data.economy.find((e) => e.series === "smi_r12").with_government),
    turnout_without: d1(to.without_media), turnout_with: d1(to.with_media), turnout_dates: d0(to.dates),
    turnout_forecast: frozen?.turnout ? d1(frozen.turnout.forecast) : "", turnout_lo: frozen?.turnout ? d0(frozen.turnout.lo) : "",
    turnout_hi: frozen?.turnout ? d0(frozen.turnout.hi) : "",
  };
  const change = (v) => (v === null ? L.no_data : `${d2(Math.abs(v))} ${v > 0 ? L.better : v < 0 ? L.worse : ""}`.trim());
  const outOf = (n, total) => fill(L.of, { n: d0(n), total: d0(total) });
  const tables = {
    result_votes: () => table([L.proposal, L.result, text.forecasts.silicon, text.forecasts.model, text.forecasts.poll],
      ev.proposals.map((p) => ({ cells: [proposalNames[p.id] ?? p.id, `${d1(p.result)}, ${p.accepted ? L.accepted_word : L.rejected_word}`,
        d1(p.silicon), d1(p.model), d1(p.poll)] }))),
    result_summary: () => table([L.forecast, L.miss, L.largest, L.outcomes_right],
      [...ev.forecasts.filter((f) => f.frozen).map((f) => ({ cells: [text.forecasts[f.key] ?? f.key, d1(f.miss), d1(f.largest), outOf(f.outcomes_right, f.proposals)],
        className: ["silicon", "model"].includes(f.key) ? "is-official" : "" })),
      { cells: [L.not_frozen_title, "", "", ""], className: "is-divider" },
      ...ev.forecasts.filter((f) => !f.frozen).map((f) => ({ cells: [text.forecasts[f.key] ?? f.key, d1(f.miss), d1(f.largest), outOf(f.outcomes_right, f.proposals)] }))],
      L.table_note_points),
    by_period: () => table([L.period, L.n_votes, text.forecasts.silicon, text.forecasts.model],
      [...data.by_period.map((r) => ({ cells: [L[`period_${r.key}`], d0(r.votes), d1(r.silicon), d1(r.model)] })),
        { cells: [L.period_vote, d0(nProps), d1(score.silicon.miss), d1(score.model.miss)], className: "is-official" }], L.table_note_points),
    patterns: () => table([L.lineup, L.votes, L.mean_yes, L.lowest, L.highest],
      data.floor.patterns.map((r) => ({ cells: [text.patterns[r.key] ?? r.key, d0(r.votes), d0(r.mean), d0(r.lowest), d0(r.highest)] }))),
    versions: () => table([L.version, L.error, L.bias, L.canton_error],
      data.silicon_versions.map((v) => ({ cells: [L[v.key], d1(v.error), signed(v.bias), d1(v.canton_error)], className: v.key === "v4_sonnet" ? "is-official" : "" })),
      L.table_note_points),
    model: () => table([L.forecast, `2005\u20132017 (${d0(m.selection.n)})`, `2018\u20132026 (${d0(m.test.n)})`], [
      { cells: [L.our_model, d1(m.selection.error), d1(m.test.error)], className: "is-official" },
      { cells: [L.baseline_camp, "", d1(m.test.baseline_camp)] },
      { cells: [L.baseline_legal_form, "", d1(m.test.baseline_legal_form)] },
    ], L.table_note_points),
    backtest_votes: () => table([L.vote, L.result, L.poll, L.silicon, L.model],
      bt.votes.map((v) => ({ cells: [`${v.title[lang] ?? v.title.en} (${v.date.slice(0, 7)})`, d1(v.actual), d1(v.poll), d1(v.silicon), d1(v.model)] }))),
    backtest_summary: () => table([L.error, L.poll, L.silicon, L.model],
      [["all_nine", bt.all], ["initiatives", bt.initiatives], ["clean", bt.clean]]
        .map(([k, g]) => ({ cells: [L[k], d1(g.poll), d1(g.silicon), d1(g.model)] })), L.table_note_points),
    ideas: () => table([L.idea, L.gain_sel, L.gain_test],
      data.ideas.map((i) => ({ cells: [text.ideas[i.key] ?? i.key, change(i.gain_2005_2017), change(i.gain_2018_2026)] })), L.table_note_points),
    turnout_effect: () => table([L.type, L.votes, L.per_point],
      ["popular_initiative", "optional_referendum", "mandatory_referendum"]
        .map((k) => ({ cells: [L[k], d0(effect[k].n), `${signed(effect[k].yes_points_per_turnout_point)} ${L.points}`] }))),
  };

  document.documentElement.lang = lang;
  document.title = text.page_title;
  document.getElementById("headline").textContent = text.headline;
  document.getElementById("lede").textContent = text.lede;
  document.getElementById("toc-title").textContent = text.contents;
  document.getElementById("footer").textContent = base.footer || "";
  document.getElementById("languages").setAttribute("aria-label", base.language_label || "Language");
  for (const b of document.querySelectorAll("#languages button")) b.setAttribute("aria-pressed", String(b.dataset.lang === lang));
  for (const a of document.querySelectorAll("[data-i18n]")) a.textContent = base[a.dataset.i18n] ?? "";
  for (const a of document.querySelectorAll("a[data-keep-lang]")) a.href = `${a.getAttribute("href").split("?")[0]}?lang=${lang}`;

  const toc = document.getElementById("toc"), box = document.getElementById("sections");
  toc.replaceChildren();
  box.replaceChildren();
  for (const s of text.sections) {
    const li = el("li"), link = el("a", "", s.title);
    link.href = `#${s.id}`;
    li.append(link);
    toc.append(li);
    const section = el("section");
    section.id = s.id;
    section.setAttribute("aria-labelledby", `${s.id}-h`);
    const h = el("h2", "", s.title);
    h.id = `${s.id}-h`;
    section.append(h);
    for (const b of s.blocks) {
      if (b.p) section.append(el("p", "prose", fill(b.p, values)));
      else if (b.list) {
        const ul = el("ul", "prose");
        for (const item of b.list) ul.append(el("li", "", fill(item, values)));
        section.append(ul);
      } else if (b.refs) {
        const ul = el("ul", "refs");
        for (const [label, url] of b.refs) {
          // APA entry: text between asterisks is set in italics, the DOI is the link
          const li = el("li"), a = el("a", "", url);
          label.split("*").forEach((part, i) => li.append(i % 2 ? el("em", "", part) : part));
          a.href = url;
          a.rel = "noopener";
          li.append(" ", a);
          ul.append(li);
        }
        section.append(ul);
      } else if (b.table && tables[b.table]) section.append(tables[b.table]());
    }
    box.append(section);
  }
}

async function show(lang, remember) {
  const [base, text, data, frozen, results, meta] = await Promise.all([
    getJson(`i18n/${lang}.json`), getJson(`i18n/method.${lang}.json`), getJson("data/method.json"), getJson("data/frozen.json"),
    getJson("data/results.json"), getJson("data/proposals.json"),
  ]);
  proposalNames = Object.fromEntries((meta?.proposals ?? []).map((p) => [p.id, p.compact?.[lang] || p.short?.[lang] || p.title?.[lang]]));
  if (!base || !text || !data) {
    document.getElementById("headline").textContent = base?.error_title || "The page could not load its data";
    return;
  }
  if (remember) {
    try { localStorage.setItem("lang", lang); } catch { /* ignore */ }
    const url = new URL(location.href);
    url.searchParams.set("lang", lang);
    history.replaceState(null, "", url);
  }
  render(lang, base, text, data, frozen, results);
}

for (const button of document.querySelectorAll("#languages button")) {
  button.addEventListener("click", () => show(button.dataset.lang, true));
}
show(pickLanguage(), false);
