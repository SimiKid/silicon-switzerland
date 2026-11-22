// Silicon Switzerland dashboard.
// Reads data/proposals.json (always) and data/frozen.json (exists only after the freeze).
// No number is written in this file or in the HTML.

const fmtDate = new Intl.DateTimeFormat("en-GB", {
  weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone: "Europe/Zurich",
});
const fmtTime = new Intl.DateTimeFormat("en-GB", {
  hour: "2-digit", minute: "2-digit", timeZone: "Europe/Zurich",
});

async function getJson(path) {
  try {
    const res = await fetch(path, { cache: "no-store" });
    if (!res.ok) return null;
    return await res.json();
  } catch {
    return null;
  }
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function renderStatus(meta, frozen) {
  const title = document.getElementById("status-title");
  const detail = document.getElementById("status-detail");
  const freeze = new Date(meta.freeze_at);
  const close = new Date(meta.polls_close_at);
  if (!frozen) {
    title.textContent = "Predictions pending";
    detail.textContent =
      `We freeze both predictions on ${fmtDate.format(freeze)} at ${fmtTime.format(freeze)}, ` +
      `before the polls close on ${fmtDate.format(close)} at ${fmtTime.format(close)}.`;
    return;
  }
  document.querySelector(".status").classList.add("is-frozen");
  title.textContent = "Predictions frozen, result pending";
  detail.textContent = `Fixed before the polls close on ${fmtDate.format(close)} at ${fmtTime.format(close)}.`;
}

function renderProposals(meta) {
  const list = document.getElementById("proposals");
  list.replaceChildren();
  for (const p of meta.proposals) {
    const item = el("li", "proposal");
    item.append(el("h3", "", p.short));
    if (p.title !== p.short) item.append(el("p", "full-title", p.title));
    const form = p.title.toLowerCase().includes(p.legal_form.toLowerCase()) ? "" : `${p.legal_form}. `;
    item.append(el("p", "needs",
      `${form}Needs a majority of the voters${p.double_majority ? " and of the cantons" : ""}.`));

    const scale = el("div", "scale");
    const track = el("div", "track");
    track.setAttribute("role", "img");
    track.setAttribute("aria-label", "Scale from 0 to 100 percent yes with the 50 percent line. No prediction yet.");
    const ticks = el("div", "ticks");
    ticks.setAttribute("aria-hidden", "true");
    ticks.append(el("span", "", "0 %"), el("span", "", "50 %"), el("span", "", "100 %"));
    scale.append(track, ticks);
    item.append(scale, el("p", "pending-note", "No prediction yet."));
    list.append(item);
  }
}

async function main() {
  const meta = await getJson("data/proposals.json");
  if (!meta) {
    document.getElementById("status-title").textContent = "The page could not load its data";
    document.getElementById("status-detail").textContent = "Reload the page. If this stays, the file data/proposals.json is missing.";
    return;
  }
  document.getElementById("vote-date").textContent = fmtDate.format(new Date(meta.polls_close_at));
  const frozen = await getJson("data/frozen.json");
  renderStatus(meta, frozen);
  renderProposals(meta);
}

main();
