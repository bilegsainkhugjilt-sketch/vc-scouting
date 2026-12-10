/* scoured. web app (D64).
   Reads ../data/companies.json (written by `python -m spinout_scout.export`) and shows it: filters, a sortable
   table and a company panel. Nothing here creates claims: every word comes from the data file.
   An analyst's own call ("Overrule the AI", D62) is kept in this browser only (localStorage). */
"use strict";

const $ = (s, el = document) => el.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const safeUrl = (u) => (/^https?:\/\//i.test(u || "") ? u : "");
const link = (url, text, cls = "src") => (safeUrl(url) ? `<a class="${cls}" href="${esc(url)}" target="_blank" rel="noopener">${text}</a>` : "");

const VERDICT_ORDER = ["shortlisted", "unclear", "rejected", "unchecked", "all"];
const RANK = { shortlisted: 0, unclear: 1, unchecked: 2, rejected: 3 };
const DECISIONS = { shortlisted: "Shortlist", rejected: "Not a fit", unclear: "Unclear" };
const REVIEW_KEY = "scoured-reviews";

const state = {
  meta: null, all: [], byId: new Map(), view: [],
  q: "", verdict: "shortlisted", sector: "", country: "",
  sort: { key: "rank", dir: 1 }, selected: null, draft: null,
  reviews: JSON.parse(localStorage.getItem(REVIEW_KEY) || "{}"),
};

// ------------------------------------------------------------------ verdicts (the analyst's call wins)
const verdictOf = (c) => state.reviews[c.id]?.decision || c.verdict;
const word = (v) => state.meta.verdict_words[v] || v;
const saveReviews = () => localStorage.setItem(REVIEW_KEY, JSON.stringify(state.reviews));

// ------------------------------------------------------------------ small helpers for table cells
const sectorName = (c) => c.sectors.map((k) => state.meta.sectors[k] || k).join(" / ");
const shortRound = (c) => c.funding_short;
// sorting "Last round": verified rounds first, then unconfirmed, then none found, then not researched
const roundRank = (c) => ({ "": 0, "None found": 1, "Unconfirmed": 2 }[c.funding_short] ?? 3);

function sortValue(c, key) {
  switch (key) {
    case "name": return c.name.toLowerCase();
    case "sector": return sectorName(c) || "~";
    case "country": return c.place;
    case "founded": return c.founded ? +c.founded : (state.sort.dir > 0 ? 9999 : 0);
    case "round": return roundRank(c);
    case "eu": return c.eu_funding_num;
    default: return RANK[verdictOf(c)] * 10000 + c._i; // the export's order: shortlisted, EIC, newest
  }
}

// ------------------------------------------------------------------ filter + sort -> state.view
function applyFilters() {
  const q = state.q.trim().toLowerCase();
  state.view = state.all.filter((c) =>
    (state.verdict === "all" || verdictOf(c) === state.verdict) &&
    (!state.sector || c.sectors.includes(state.sector)) &&
    (!state.country || c.country === state.country) &&
    (!q || `${c.name} ${c.legal} ${c.teaser} ${c.what.text} ${sectorName(c)} ${c.place}`.toLowerCase().includes(q)));
  const { key, dir } = state.sort;
  state.view.sort((a, b) => {
    const x = sortValue(a, key), y = sortValue(b, key);
    return (x < y ? -1 : x > y ? 1 : a._i - b._i) * dir;
  });
}

// ------------------------------------------------------------------ rendering: headline, filters, table
function renderHead() {
  const m = state.meta, n = state.all.filter((c) => verdictOf(c) === "shortlisted").length;
  $("#headline").innerHTML = `<span class="num">${n}</span> AI startups worth a first call`;
  $("#subline").textContent = `Picked by an AI analyst from ${m.checked} checked research-backed AI companies in Germany, Austria and Switzerland. Every claim sourced.`;
}

function renderVerdicts() {
  const counts = {};
  state.all.forEach((c) => { const v = verdictOf(c); counts[v] = (counts[v] || 0) + 1; });
  counts.all = state.all.length;
  const label = { shortlisted: "Shortlist", unclear: "Unclear", rejected: "Not a fit", unchecked: "Not checked yet", all: "All" };
  const seg = $("#verdicts");
  seg.innerHTML = `<span class="pill"></span>` + VERDICT_ORDER.map((v) =>
    `<button role="tab" data-v="${v}" aria-selected="${v === state.verdict}">${label[v]}<b>${counts[v] || 0}</b></button>`).join("");
  movePill();
}
function movePill() {
  const seg = $("#verdicts"), on = seg.querySelector('[aria-selected="true"]'), pill = seg.querySelector(".pill");
  if (on && pill) { pill.style.left = on.offsetLeft + "px"; pill.style.width = on.offsetWidth + "px"; }
}

function renderTable(animate = true) {
  applyFilters();
  const rows = state.view.map((c) => {
    const you = state.reviews[c.id] ? `<span class="flag you" title="Your call">YOU</span>` : "";
    const eic = c.eic ? `<span class="flag" title="Won the EU's top startup programme">EIC</span>` : "";
    const status = state.verdict === "all" ? `<span class="flag">${esc(word(verdictOf(c)))}</span>` : "";
    return `<tr data-id="${esc(c.id)}" class="${c.id === state.selected ? "sel" : ""}${animate ? " in" : ""}">
      <td><div class="co">${esc(c.name)}${eic}${you}${status}</div>
          <div class="tease">${esc(c.teaser) || '<span class="muted">Not checked by the AI yet</span>'}</div></td>
      <td class="hide-s">${esc(sectorName(c)) || '<span class="muted">–</span>'}</td>
      <td class="hide-s">${esc(c.place)}</td>
      <td class="num-col">${esc(c.founded) || '<span class="muted">–</span>'}</td>
      <td class="hide-s${c.funding_url ? "" : " muted"}">${esc(shortRound(c)) || "–"}</td>
      <td class="num-col hide-m">${esc(c.eu_funding)}</td></tr>`;
  });
  $("#rows").innerHTML = rows.join("");
  $("#empty").hidden = state.view.length > 0;
  $("#count").textContent = `${state.view.length} ${state.view.length === 1 ? "company" : "companies"}`;
  document.querySelectorAll("th[data-sort]").forEach((th) => {
    if (th.dataset.sort === state.sort.key) th.setAttribute("aria-sort", state.sort.dir > 0 ? "ascending" : "descending");
    else th.removeAttribute("aria-sort");
  });
}

// ------------------------------------------------------------------ the company panel
function whyList(c) {
  const mark = { "✓": "ok", "✕": "x", "?": "q" };
  return c.why.items.map((i) => `<li><span class="m ${mark[i.mark] || ""}">${esc(i.mark)}</span><span>${esc(i.text)}` +
    (i.basis === "inferred" ? `<span class="reading" title="${esc(state.meta.ai_reading_note)}">${esc(state.meta.ai_reading)}</span>` : "") +
    link(i.url, "source ↗") + `</span></li>`).join("");
}

function howBlock(c) {
  const parts = [];
  if (c.how) {
    const reasons = (rs) => rs.map((r) => `<li>${r.basis === "inferred" ? `<span class="reading">${esc(state.meta.ai_reading)}</span> ` : ""}${esc(r.text)} ` +
      r.sources.map((s) => link(s.url, `T${s.tier} ${esc(s.label)} ↗`)).join(" ") +
      (r.quote ? `<span class="quote">“${esc(r.quote)}”</span>` : "") + `</li>`).join("") || "<li>No verified reason.</li>";
    parts.push(`<p>An AI analyst (Claude) read this company's records and its own website, then answered two questions. Every reason cites a source; quotes are checked by code, and anything that fails is withheld. <b>T1</b> = official EU records, <b>T2</b> = the company's website or a university register.</p>`,
      `<div class="h">Is it a startup? ${esc(c.how.startup)}</div><ul>${reasons(c.how.startup_reasons)}</ul>`,
      `<div class="h">Is AI at the core? ${esc(c.how.ai)}</div><ul>${reasons(c.how.ai_reasons)}</ul>`,
      `<p class="note">${esc(c.how.note)} A first screen, not a verdict: open the sources before relying on it.</p>`);
  }
  c.facts.forEach((g) => parts.push(`<div class="h">${esc(g.heading)} (${g.items.length})</div><ol>` +
    g.items.map((f) => `<li>${esc(f.text)} ${link(f.url, `${esc(f.source)} ↗`)}</li>`).join("") + `</ol>`));
  return parts.length ? `<details class="how"><summary>How we checked this</summary>${parts.join("")}</details>` : "";
}

function renderPanel() {
  const c = state.byId.get(state.selected), panel = $("#panel");
  if (!c) return;
  const rev = state.reviews[c.id], v = verdictOf(c);
  const site = c.website ? ` · ${link(c.website, `${esc(c.site_label)} ↗`, "")}` : "";
  const sector = sectorName(c) ? ` · ${esc(sectorName(c))}` : "";
  const call = rev ? `<div class="your-call"><b>Your call: ${esc(word(rev.decision))}</b> · the AI said ${esc(word(c.verdict))}${rev.note ? ` · “${esc(rev.note)}”` : ""}</div>` : "";
  const heading = rev && rev.decision !== c.verdict ? `The AI's reasons (it said ${word(c.verdict)})` : c.why.heading;
  const draft = state.draft ?? rev?.decision ?? null;
  panel.innerHTML = `
    <div class="top"><div class="nav"><button data-step="-1" aria-label="Previous company">↑</button><button data-step="1" aria-label="Next company">↓</button></div>
      <button class="close" aria-label="Close">✕</button></div>
    <h2 class="p-name">${esc(c.name)}</h2>
    <p class="p-meta">${esc(c.place)}${site}${sector}</p>
    <span class="badge v-${esc(v)}"><i></i>${esc(word(v))}${rev ? " · your call" : ""}</span>${call}
    ${c.what.text ? `<p class="p-what">${esc(c.what.text)}</p>` : `<p class="p-what muted">The AI analyst hasn't checked this company yet. What we know so far is under “How we checked this”.</p>`}
    ${c.why.items.length ? `<div class="h">${esc(heading)}</div><ul class="why">${whyList(c)}</ul>` : ""}
    <div class="h">Key facts</div>
    <div class="facts">
      <div><div class="k">Founded</div><div class="v">${esc(c.founded) || "–"} ${link(c.founded_url, "↗")}</div></div>
      <div><div class="k">EU research funding</div><div class="v">${esc(c.eu_funding)}</div></div>
      <div><div class="k">Latest funding round</div><div class="v small">${esc(c.funding) || "Not researched"} ${link(c.funding_url, "source ↗")}</div></div>
      <div><div class="k">In EU research since</div><div class="v">${esc(c.eu_since) || "–"}</div></div>
    </div>
    <div class="actions">
      <button class="btn primary" data-act="memo">↓ First-screen memo</button>
      <button class="btn" data-act="overrule">${rev ? "Change your call" : "Overrule the AI"}</button>
    </div>
    <div class="overrule${state.draft !== null || panel.dataset.open === "1" ? " on" : ""}">
      <p>The AI said <b>${esc(word(c.verdict))}</b>. Your call replaces it in the list, the CSV and the memo; the AI's verdict stays visible. Kept in this browser only.</p>
      <div class="opts">${Object.entries(DECISIONS).map(([k, t]) => `<button data-dec="${k}" aria-pressed="${draft === k}">${t}</button>`).join("")}</div>
      <input id="note" maxlength="280" placeholder="Why? About the company, not people" value="${esc(rev?.note || "")}">
      <div class="actions" style="margin-top:0"><button class="btn primary" data-act="save">Save</button>
        ${rev ? `<button class="btn" data-act="undo">Back to the AI's verdict</button>` : ""}</div>
    </div>
    ${howBlock(c)}`;
}

function openPanel(id, scroll = true) {
  if (state.selected !== id) { state.draft = null; $("#panel").dataset.open = ""; }
  state.selected = id;
  renderPanel();
  $("#panel").classList.add("on"); $("#panel").setAttribute("aria-hidden", "false"); $("#scrim").classList.add("on");
  if (scroll) $("#panel").scrollTop = 0;
  document.querySelectorAll("#rows tr").forEach((tr) => tr.classList.toggle("sel", tr.dataset.id === id));
  $(`#rows tr[data-id="${CSS.escape(id)}"]`)?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  history.replaceState(null, "", "#" + encodeURIComponent(id));
}
function closePanel() {
  $("#panel").classList.remove("on"); $("#panel").setAttribute("aria-hidden", "true"); $("#scrim").classList.remove("on");
  state.selected = null;
  document.querySelectorAll("#rows tr.sel").forEach((tr) => tr.classList.remove("sel"));
  history.replaceState(null, "", location.pathname);
}
function step(d) {
  const i = state.view.findIndex((c) => c.id === state.selected);
  const next = state.view[Math.max(0, Math.min(state.view.length - 1, (i < 0 ? 0 : i + d)))];
  if (next) openPanel(next.id);
}

// ------------------------------------------------------------------ downloads
function download(name, text, type) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type }));
  a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
function memoFor(c) {
  const rev = state.reviews[c.id];
  const v = word(verdictOf(c)) + (rev ? ` (analyst's call; the AI said ${word(c.verdict)}${rev.note ? `: ${rev.note}` : ""})` : "");
  return c.memo.replace("{{VERDICT}}", v);
}
function csv() {
  const cell = (x) => `"${String(x ?? "").replace(/"/g, '""')}"`;
  const head = ["Company", "Legal name", "Place", "Verdict", "AI verdict", "Analyst note", "What it does", "Sector",
    "Founded", "Latest funding round (verified)", "Funding source", "EU research funding", "In EU research since", "EIC Accelerator winner", "Website"];
  const lines = state.view.map((c) => [c.name, c.legal, c.place, word(verdictOf(c)), word(c.verdict), state.reviews[c.id]?.note || "",
    c.teaser, sectorName(c), c.founded, c.funding, c.funding_url, c.eu_funding, c.eu_since, c.eic ? "yes" : "no", c.website].map(cell).join(","));
  download("scoured_shortlist.csv", "﻿" + [head.map(cell).join(","), ...lines].join("\r\n"), "text/csv");
  toast(`${state.view.length} companies downloaded as CSV`);
}

let toastTimer;
function toast(text) {
  const t = $("#toast"); t.textContent = text; t.classList.add("on");
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove("on"), 2800);
}

// ------------------------------------------------------------------ events
function wire() {
  let typing;
  $("#q").addEventListener("input", (e) => { clearTimeout(typing); typing = setTimeout(() => { state.q = e.target.value; renderTable(); }, 90); });
  $("#verdicts").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-v]"); if (!b) return;
    state.verdict = b.dataset.v; renderVerdicts(); renderTable();
  });
  $("#sector").addEventListener("change", (e) => { state.sector = e.target.value; renderTable(); });
  $("#countries").addEventListener("click", (e) => {
    const b = e.target.closest("button"); if (!b) return;
    state.country = state.country === b.dataset.cc ? "" : b.dataset.cc;
    document.querySelectorAll("#countries button").forEach((x) => x.setAttribute("aria-pressed", x.dataset.cc === state.country));
    renderTable();
  });
  $("#csv").addEventListener("click", csv);
  document.querySelector("thead").addEventListener("click", (e) => {
    const th = e.target.closest("th[data-sort]"); if (!th) return;
    const key = th.dataset.sort;
    state.sort = { key, dir: state.sort.key === key ? -state.sort.dir : (key === "founded" || key === "eu" || key === "round" ? -1 : 1) };
    renderTable(false);
  });
  $("#rows").addEventListener("click", (e) => { const tr = e.target.closest("tr[data-id]"); if (tr) openPanel(tr.dataset.id); });
  $("#scrim").addEventListener("click", closePanel);
  $("#panel").addEventListener("click", (e) => {
    const c = state.byId.get(state.selected); if (!c) return;
    if (e.target.closest(".close")) return closePanel();
    const s = e.target.closest("[data-step]"); if (s) return step(+s.dataset.step);
    const dec = e.target.closest("[data-dec]");
    if (dec) { state.draft = dec.dataset.dec; $("#panel").dataset.open = "1"; return renderPanel(); }
    const act = e.target.closest("[data-act]")?.dataset.act;
    if (act === "memo") { download(`${c.name.replace(/\W+/g, "_")}_memo.md`, memoFor(c), "text/markdown"); toast("Memo downloaded"); }
    if (act === "overrule") { const box = $(".overrule", $("#panel")); box.classList.toggle("on"); $("#panel").dataset.open = box.classList.contains("on") ? "1" : ""; }
    if (act === "save") {
      const decision = state.draft ?? state.reviews[c.id]?.decision;
      if (!decision) return toast("Pick Shortlist, Not a fit or Unclear first");
      state.reviews[c.id] = { decision, note: $("#note").value.trim().slice(0, 280), ai_verdict: c.verdict };
      saveReviews(); state.draft = null; $("#panel").dataset.open = "";
      toast(`${c.name}: your call is saved. It now shows under “${word(decision)}” (the AI said ${word(c.verdict)}).`);
      refreshAfterReview();
    }
    if (act === "undo") {
      delete state.reviews[c.id]; saveReviews(); state.draft = null; $("#panel").dataset.open = "";
      toast(`${c.name}: back to the AI's verdict (${word(c.verdict)}).`);
      refreshAfterReview();
    }
  });
  document.addEventListener("keydown", (e) => {
    const inField = /INPUT|SELECT|TEXTAREA/.test(document.activeElement.tagName);
    if (e.key === "/" && !inField) { e.preventDefault(); $("#q").focus(); }
    else if (e.key === "Escape") { if (inField) document.activeElement.blur(); else closePanel(); }
    else if (!inField && (e.key === "ArrowDown" || e.key === "j")) { e.preventDefault(); step(1); }
    else if (!inField && (e.key === "ArrowUp" || e.key === "k")) { e.preventDefault(); step(-1); }
  });
  $("#theme").addEventListener("click", () => {
    const t = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = t; localStorage.setItem("scoured-theme", t);
  });
  addEventListener("resize", movePill);
}
function refreshAfterReview() { renderHead(); renderVerdicts(); renderTable(false); renderPanel(); }

// ------------------------------------------------------------------ start
function skeleton() {
  $("#rows").innerHTML = Array.from({ length: 8 }, () =>
    `<tr class="skel"><td><div style="width:40%"></div><div style="width:70%;margin-top:8px"></div></td><td class="hide-s"><div></div></td><td class="hide-s"><div></div></td><td><div></div></td><td class="hide-s"><div></div></td><td class="hide-m"><div></div></td></tr>`).join("");
}

async function start() {
  skeleton();
  wire();
  const data = await (await fetch("../data/companies.json")).json();
  state.meta = data.meta;
  state.all = data.companies.map((c, i) => ({ ...c, _i: i }));
  state.all.forEach((c) => state.byId.set(c.id, c));
  $("#sector").insertAdjacentHTML("beforeend", Object.entries(state.meta.sectors).map(([k, v]) => `<option value="${esc(k)}">${esc(v)}</option>`).join(""));
  $("#countries").innerHTML = Object.entries(state.meta.countries).map(([k, v]) => `<button data-cc="${esc(k)}" aria-pressed="false" title="${esc(v)}">${esc(v)}</button>`).join("");
  $("#foot").innerHTML = `A first screen, not an investment recommendation. Data: CORDIS (© European Union, CC BY 4.0); EPFL, TU Wien and ETH Zurich public spin-off lists. Company-level data only. Snapshot of ${esc(state.meta.built)}. ` +
    `Keys: <kbd>/</kbd> search · <kbd>↑</kbd><kbd>↓</kbd> move · <kbd>Esc</kbd> close.`;
  renderHead(); renderVerdicts(); renderTable();
  const fromLink = decodeURIComponent(location.hash.slice(1));
  if (fromLink && state.byId.has(fromLink)) {
    const v = verdictOf(state.byId.get(fromLink));
    if (v !== state.verdict) { state.verdict = v; renderVerdicts(); renderTable(); }
    openPanel(fromLink);
  }
  document.fonts?.ready.then(movePill);
}
start().catch((e) => { $("#rows").innerHTML = ""; $("#empty").hidden = false; $("#empty").textContent = "Couldn't load the data. Refresh the page."; console.error(e); });
