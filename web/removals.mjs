// Run the deletion log's own worker only on request. Its evidence and counts
// are independent of the live portal and the daily catalogue's file filters.
const $ = id => document.getElementById(id);
const log = new URL("./opendatagraveyard/", import.meta.url);
const number = new Intl.NumberFormat("en-CA");
let worker, sequence = 0, query;

function link(text, url) {
  const a = document.createElement("a");
  a.textContent = text;
  a.href = url;
  return a;
}

function result([id,title,,org,day,,timestamp]) {
  const card = document.createElement("article");
  card.className = "card";
  const stamp = document.createElement("p");
  stamp.className = "meta";
  stamp.textContent = [org, "Removed " + (timestamp || day)].filter(Boolean).join(" · ");
  const heading = document.createElement("h3");
  const record = new URLSearchParams({q:query, record:id, date:timestamp});
  heading.append(link(title, log + "#" + record));
  const path = "https://open.canada.ca/data/en/dataset/" + encodeURIComponent(id);
  const archive = link("Look for archived copies ↗", "https://web.archive.org/web/*/" + path);
  archive.rel = "noreferrer";
  const terms = title.replace(/\b(?:19|20)\d{2}\b/g, " ").replace(/\s+/g," ").trim();
  const current = document.createElement("button");
  current.type = "button";
  current.dataset.current = (terms || title).slice(0,240);
  current.textContent = "Search for newer releases";
  const actions = document.createElement("div");
  actions.append(current, archive);
  card.append(stamp, heading, actions);
  return card;
}

function unavailable() {
  $("removed-count").textContent = "The deletion log could not be loaded. Try the full log or reload this page.";
  worker?.terminate();
  worker = undefined;
  query = undefined;
}

function receive({data}) {
  if (data.type === "error") return unavailable();
  if (data.type !== "results" || data.id !== sequence) return;
  $("removed-count").textContent = data.total
    ? number.format(data.total) + (data.total === 1 ? " removal" : " removals") + (data.total > 3 ? " · showing the first 3" : "")
    : "No matching removals";
  $("removed-results").replaceChildren(...data.rows.slice(0,3).map(result));
}

export function searchRemovals(q) {
  const url = q ? log + "#" + new URLSearchParams({q}) : log;
  $("log-search").href = $("removed-more").href = url;
  $("removed").hidden = !$("include-removed").checked;
  if ($("removed").hidden || query === q) return;
  query = q;
  $("removed-results").replaceChildren();
  $("removed-count").textContent = "Searching the deletion log…";
  try {
    if (!worker) {
      worker = new Worker(new URL("search-worker.mjs", log), {type:"module"});
      worker.addEventListener("error", unavailable);
      worker.addEventListener("message", receive);
    }
    worker.postMessage({type:"search", id:++sequence, page:1, filters:{q,sort:"relevance"}});
  } catch { unavailable(); }
}
