// Class poll, phone page. Step 1: three coarse questions. Step 2: yes or no on each proposal.
// Sends one answer to the poll API and remembers on this phone that it answered.
// Proposal names come from ../data/proposals.json, texts from ../i18n/poll.<language>.json.

import {
  $, API, LOCALE, TIME_ZONE, applyTexts, el, fill, getJson, loadTexts, onLanguage, pickLanguage,
  pollProposals, proposalName, rememberLanguage, store,
} from "./common.js";

// The allowed categories. They must match AGES, REGIONS and LEANINGS in api/server.py.
const QUESTIONS = [
  { name: "age", label: "q_age", values: ["18-29", "30-44", "45-64", "65+"] },
  { name: "region", label: "q_region", values: ["german", "french", "italian", "abroad"] },
  { name: "leaning", label: "q_leaning", values: ["left", "centre", "right", "none"] },
];
const ANSWERED_KEY = "poll-answered"; // holds the poll round this phone answered, nothing else

let lang = "en";
let t = null;
let meta = null;
let screen = "step-about";
const answer = { age: null, region: null, leaning: null, votes: {} };

function show(id, focus) {
  screen = id;
  for (const section of document.querySelectorAll(".step")) section.hidden = section.id !== id;
  if (focus) {
    window.scrollTo(0, 0);
    document.querySelector(`#${id} h1`)?.focus({ preventScroll: true });
  }
}

function radio(name, value, label, checked) {
  const wrap = el("label", "choice");
  const input = el("input");
  input.type = "radio";
  input.name = name;
  input.value = value;
  input.checked = checked;
  wrap.append(input, el("span", "", label));
  return wrap;
}

function render() {
  applyTexts(lang, t, "page_title");

  const questions = QUESTIONS.map((q) => {
    const set = el("fieldset", "question");
    set.dataset.question = q.name;
    set.append(el("legend", "", t[q.label]));
    const choices = el("div", "choices");
    for (const value of q.values) choices.append(radio(q.name, value, t.options[q.name][value], answer[q.name] === value));
    set.append(choices);
    return set;
  });
  $("questions").replaceChildren(...questions);

  const date = new Intl.DateTimeFormat(LOCALE[lang], {
    day: "numeric", month: "long", year: "numeric", timeZone: TIME_ZONE,
  }).format(new Date(meta.polls_close_at));
  $("vote-hint").textContent = fill(t.step2_hint, { date });

  const cards = meta.proposals.map((p) => {
    const item = el("li", "card vote-card");
    const set = el("fieldset");
    set.dataset.proposal = p.id;
    const legend = el("legend");
    const name = proposalName(p, lang);
    legend.append(el("span", "vote-name", name));
    if (p.title[lang] !== name) legend.append(el("span", "full-title", p.title[lang]));
    const pair = el("div", "vote k-poll");
    for (const choice of ["yes", "no"]) pair.append(radio(`vote-${p.id}`, choice, t[choice], answer.votes[p.id] === choice));
    set.append(legend, pair);
    item.append(set);
    return item;
  });
  $("votes").replaceChildren(...cards);
  $("send").textContent = t.send;
}

function firstMissingAbout() {
  return QUESTIONS.find((q) => !answer[q.name]);
}

function firstMissingVote() {
  return meta.proposals.find((p) => !answer.votes[p.id]);
}

function focusFirstInput(selector) {
  const input = document.querySelector(`${selector} input`);
  input?.focus();
  input?.closest("fieldset")?.scrollIntoView({ block: "center" });
}

async function send() {
  const button = $("send");
  button.disabled = true;
  button.textContent = t.sending;
  $("vote-msg").textContent = "";
  const payload = {
    age: answer.age,
    region: answer.region,
    leaning: answer.leaning,
    votes: Object.fromEntries(meta.proposals.map((p) => [p.id, answer.votes[p.id]])),
  };
  let res = null;
  try {
    res = await fetch(`${API}/answer`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      cache: "no-store",
    });
  } catch { /* network error, handled below */ }
  if (res?.status === 201) {
    const body = await res.json().catch(() => ({}));
    store.set(ANSWERED_KEY, { round: body.round ?? null });
    show("step-thanks", true);
    return;
  }
  button.disabled = false;
  button.textContent = t.send;
  $("vote-msg").textContent = res && res.status >= 400 && res.status < 500 ? t.send_rejected : t.send_failed;
}

// A phone that answered sees the thank-you screen again, unless the presenter reset the poll since.
async function alreadyAnswered() {
  const stored = store.get(ANSWERED_KEY);
  if (!stored) return false;
  const health = await getJson(`${API}/health`, 4000);
  if (!health || !stored.round || health.round === stored.round) return true;
  store.remove(ANSWERED_KEY);
  return false;
}

function wire() {
  $("poll").addEventListener("change", (event) => {
    const input = event.target;
    if (input.name.startsWith("vote-")) answer.votes[input.name.slice(5)] = input.value;
    else answer[input.name] = input.value;
    if (!firstMissingAbout()) $("about-msg").textContent = "";
    if (!firstMissingVote()) $("vote-msg").textContent = "";
  });
  $("to-vote").addEventListener("click", () => {
    const missing = firstMissingAbout();
    if (missing) {
      $("about-msg").textContent = t.missing_about;
      focusFirstInput(`[data-question="${missing.name}"]`);
      return;
    }
    show("step-vote", true);
  });
  $("back").addEventListener("click", () => show("step-about", true));
  $("poll").addEventListener("submit", (event) => {
    event.preventDefault();
    if (screen !== "step-vote") return $("to-vote").click();
    const missing = firstMissingVote();
    if (missing) {
      $("vote-msg").textContent = t.missing_votes;
      focusFirstInput(`[data-proposal="${missing.id}"]`);
      return;
    }
    send();
  });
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
  [meta, t] = await Promise.all([getJson("../data/proposals.json"), loadTexts(lang)]);
  if (!meta || !t) {
    if (t) applyTexts(lang, t, "page_title");
    show("step-error");
    return;
  }
  meta = await pollProposals(meta);
  const answered = await alreadyAnswered();
  render();
  wire();
  show(answered ? "step-thanks" : "step-about");
}

main();
