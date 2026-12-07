// Helpers shared by the phone page (poll.js) and the presenter page (present.js).
// Language choice works as on the main site: ?lang=, then the stored choice, then the browser.

export const LANGS = ["de", "en"];
export const LOCALE = { de: "de-CH", en: "en-GB" };
export const TIME_ZONE = "Europe/Zurich";
export const API = "/api/poll"; // same host, Traefik sends /api to the poll container

export async function getJson(path, timeoutMs = 8000) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    const res = await fetch(path, { cache: "no-store", signal: ctrl.signal });
    if (!res.ok) return null;
    return await res.json();
  } catch {
    return null;
  } finally {
    clearTimeout(timer);
  }
}

// The proposals the poll asks: all of proposals.json, or the subset named in poll_proposals.json
// ({"proposals": ["fireworks"]}). The API reads the same file, so the three always agree.
export async function pollProposals(meta) {
  const subset = (await getJson("../data/poll_proposals.json"))?.proposals;
  if (!Array.isArray(subset) || !subset.length) return meta;
  return { ...meta, proposals: meta.proposals.filter((p) => subset.includes(p.id)) };
}

// Browser storage can be blocked or empty. Every page works without it.
export const store = {
  get(key) {
    try { return JSON.parse(localStorage.getItem(key)); } catch { return null; }
  },
  set(key, value) {
    try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* ignore */ }
  },
  remove(key) {
    try { localStorage.removeItem(key); } catch { /* ignore */ }
  },
};

export function pickLanguage() {
  const fromUrl = new URLSearchParams(location.search).get("lang");
  if (LANGS.includes(fromUrl)) return fromUrl;
  try {
    const stored = localStorage.getItem("lang");
    if (LANGS.includes(stored)) return stored;
  } catch { /* ignore */ }
  for (const pref of navigator.languages || [navigator.language || ""]) {
    const short = pref.slice(0, 2).toLowerCase();
    if (LANGS.includes(short)) return short;
  }
  return "en";
}

export function rememberLanguage(lang) {
  try { localStorage.setItem("lang", lang); } catch { /* ignore */ }
  const url = new URL(location.href);
  url.searchParams.set("lang", lang);
  history.replaceState(null, "", url);
}

export async function loadTexts(lang) {
  return getJson(`../i18n/poll.${lang}.json`);
}

export function fill(template, values) {
  return template.replace(/\{(\w+)\}/g, (_, key) => values[key] ?? "");
}

export function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

export const $ = (id) => document.getElementById(id);

// Texts marked with data-i18n, the language buttons and the document language
export function applyTexts(lang, t, titleKey) {
  document.documentElement.lang = lang;
  document.title = t[titleKey];
  for (const node of document.querySelectorAll("[data-i18n]")) node.textContent = t[node.dataset.i18n] ?? "";
  for (const node of document.querySelectorAll("[data-i18n-label]")) node.setAttribute("aria-label", t[node.dataset.i18nLabel] ?? "");
  for (const button of document.querySelectorAll("#languages button")) {
    button.setAttribute("aria-pressed", String(button.dataset.lang === lang));
  }
}

export function onLanguage(callback) {
  for (const button of document.querySelectorAll("#languages button")) {
    button.addEventListener("click", () => callback(button.dataset.lang));
  }
}

// Proposal names: official short names exist in German, French and Italian, English shows the title
export function proposalName(p, lang) {
  return lang === "en" ? p.title.en : p.short?.[lang] || p.title[lang];
}
