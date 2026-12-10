"""Build the public website: the front page plus the fast web app's data (D64, D65, D66).

    .venv\\Scripts\\python.exe -m spinout_scout.site            # free; writes site/
    .venv\\Scripts\\python.exe -m spinout_scout.site --github   # adds the GitHub link (after the privacy sweep)

One command: the quality gate, a fresh public copy of the data, the web app's data file
(site/data/companies.json) and the front page (site/index.html).

The front page keeps the brand's look (D38, D43, D44): a black first screen with the giant "scoured." wordmark
whose letters rise in and wave on hover, a floating "Open the tool" card, white sections, big funnel numbers,
dark and light tiles, a black "How it works" strip. D66 keeps the words few (one statement, short labels) and
adds the product itself: a live preview built from real shortlisted companies. Blue, the brand's one colour,
marks what you can act on and the final number. Everything is static: it loads instantly and hosts for free.
"""
import argparse
import html
import json
import shutil
from pathlib import Path

from spinout_scout.db import DEFAULT_DB, ROOT, connect
from spinout_scout.present import wave_keyframes

SITE_DIR = ROOT / "site"
FONTS = ROOT / "app" / "static" / "fonts"
BRAND = ROOT / "brand"  # logo files, made by scripts/make_logo.py
BLUE = "#2E6BFF"  # the brand's one accent colour, same as in the app
AUTHOR = "Bilegsain (Jun) Khugjilt"
GITHUB = "https://github.com/bilegsainkhugjilt-sketch/vc-scouting"  # public repository (checked 2026-12-10)
PREVIEW_N = 6  # shortlisted companies in the live preview
TILES_N = 4    # of those, shown again as tiles


def preview(companies: list[dict], sectors: dict | None = None) -> list[dict]:
    """The first shortlisted companies, trimmed to what the page shows (all of it already in the data file)."""
    out = []
    for c in [c for c in companies if c["verdict"] == "shortlisted"][:PREVIEW_N]:
        out.append({"id": c["id"], "name": c["name"], "teaser": c["teaser"], "place": c["place"],
                    "founded": c["founded"], "round": c["funding_short"], "eic": c["eic"],
                    "sector": next(((sectors or {}).get(k, "") for k in c.get("sectors", [])), ""),
                    "why": [{"text": i["text"], "url": i["url"]} for i in c["why"]["items"][:3]]})
    return out


def _tile(i: int, r: dict, tool: str) -> str:
    e = html.escape
    row, col = divmod(i, 2)
    dark = (row + col) % 2 == 0  # checkerboard: dark, light / light, dark
    tags = "".join(f"<span class='tag'>{e(t)}</span>" for t in
                   (["EIC winner"] if r["eic"] else []) + ([r["sector"]] if r.get("sector") else []) +
                   ([f"Founded {r['founded']}"] if r["founded"] else []))
    return (f'<a class="tile {"tile-dark" if dark else "tile-light"} reveal" style="--d:{col * 120}ms" '
            f'href="{tool}#{e(r["id"])}"><div class="tags">{tags}</div>'
            f'<div><h3>{e(r["name"])}</h3><div class="where">{e(r["place"])}</div><p>{e(r["teaser"])}</p></div></a>')


def render(meta: dict, rows: list[dict], tool_url: str = "app/", github: str = "") -> str:
    """The front page as one HTML string. Text from the data is escaped; the preview data is embedded as JSON
    and written into the page with textContent, never as HTML."""
    e = html.escape
    tool = e(tool_url)
    rate = f"{meta['verified'] / meta['statements']:.1%}" if meta["statements"] else "–"
    gh = (f'<a href="{e(github)}" target="_blank" rel="noopener">GitHub ↗</a>' if github else "")
    # outer span: the rise when the page opens; inner span: the hover wave (D44)
    letters = "".join(f"<span style='--i:{i}'><span class='wv' style='animation-name:hw{i}'>{ch}</span></span>"
                      for i, ch in enumerate("scoured"))
    wordmark = f"{letters}<span class='dot' style='--i:7'><span class='wv' style='animation-name:hw7'>.</span></span>"
    wave_css, wave_ms = wave_keyframes("hw", 8, step=95, half=260, pause=520, lift="-0.07em")
    data = json.dumps(rows, ensure_ascii=False).replace("</", "<\\/")
    funnel = [(meta["eu_companies"], "DACH companies in EU research"), (meta["seed"], "research-backed AI"),
              (meta["checked"], "checked by the AI analyst"), (meta["shortlisted"], "worth a first call")]
    funnel_html = "".join(f'<div><div class="num{" blue" if i == 3 else ""}" data-n="{n}">{n:,}</div><p>{e(label)}</p></div>'
                          for i, (n, label) in enumerate(funnel))
    row_html = "".join(f'<li data-i="{i}"><b>{e(r["name"])}</b><span>{e(r["teaser"])}</span><em>{e(r["founded"] or "–")}</em></li>'
                       for i, r in enumerate(rows))
    tiles = "".join(_tile(i, r, tool) for i, r in enumerate(rows[:TILES_N]))
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<script>if (document.visibilityState === "visible") document.documentElement.classList.add("js")</script>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>scoured. · Every startup scoured. Every claim sourced.</title>
<meta name="description" content="Research-backed AI startups in Germany, Austria and Switzerland, pre-screened for VC analysts. Every claim links to its source.">
<link rel="icon" href="favicon.ico" sizes="any">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<link rel="preload" href="fonts/Geist-Variable.woff2" as="font" type="font/woff2" crossorigin>
<link rel="prefetch" href="data/companies.json">
<style>
  @font-face {{ font-family: "Geist"; src: url("fonts/Geist-Variable.woff2") format("woff2"); font-weight: 100 900; font-display: swap; }}
  @font-face {{ font-family: "Geist Mono"; src: url("fonts/GeistMono-Variable.woff2") format("woff2"); font-weight: 100 900; font-display: swap; }}
  :root {{ --ink: #0e0e0e; --paper: #ffffff; --grey: #ececec; --mute: #8a8a8a; --blue: {BLUE}; --blue-soft: #e8efff;
           --sans: "Geist", "Segoe UI", Arial, sans-serif; --mono: "Geist Mono", Consolas, monospace;
           --pad: clamp(16px, 2.2vw, 32px); --ease: cubic-bezier(.2,.8,.2,1); }}
  * {{ box-sizing: border-box; }}
  html {{ scroll-behavior: smooth; }}
  body {{ margin: 0; font-family: var(--sans); background: var(--ink); color: var(--paper); -webkit-font-smoothing: antialiased; }}
  a {{ color: inherit; }}
  .small {{ font-size: 13px; line-height: 1.4; color: #b5b5b5; }}
  .label {{ font-family: var(--mono); font-size: 12px; letter-spacing: 0.02em; color: var(--mute); }}
  .label .b, .blue {{ color: var(--blue); }}

  /* ---------- first screen: black, two small labels, giant wordmark */
  .hero {{ position: relative; padding: var(--pad); overflow: hidden;  /* as tall as its content: no empty black band (D66) */
           display: grid; grid-template-rows: auto 1fr auto; }}
  .hero-top {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: var(--pad); }}
  .hero-mid {{ display: flex; justify-content: space-between; align-items: center;
               padding: clamp(36px, 7vh, 88px) 0 clamp(20px, 3.5vh, 40px); }}
  .hero-mid .lead {{ font-size: clamp(22px, 2.4vw, 36px); line-height: 1.1; letter-spacing: -0.03em; color: #f2f2f2; }}
  .hero-mid .lead span {{ color: var(--mute); }}
  .wordmark {{ font-size: 28vw; font-weight: 500; letter-spacing: -0.075em; line-height: 0.74;
               margin: 0 0 -0.035em -0.06em; white-space: nowrap; user-select: none; cursor: default; }}
  .wordmark > span {{ display: inline-block; }}
  .js .wordmark > span {{ animation: rise 1.1s var(--ease) both; animation-delay: calc(var(--i) * 55ms + 150ms); }}
  .wordmark .dot {{ color: var(--blue); }}
  {wave_css}
  .wordmark .wv {{ display: inline-block; animation-duration: 0s; }}
  .wordmark.waving .wv {{ animation-duration: {wave_ms}ms; animation-iteration-count: infinite;
                          animation-timing-function: cubic-bezier(.45, 0, .55, 1); }}
  @keyframes rise {{ from {{ transform: translateY(45%); opacity: 0; }} to {{ transform: none; opacity: 1; }} }}
  .scroll {{ position: absolute; left: 50%; bottom: 18px; transform: translateX(-50%); font: 12px var(--mono); color: var(--mute);
             text-decoration: none; }}

  /* ---------- the floating card: the one call to action, in the brand's blue */
  .cta {{ position: fixed; top: var(--pad); right: var(--pad); z-index: 10; width: min(300px, 70vw);
          background: var(--blue); color: #fff; border-radius: 12px; padding: 14px 16px; text-decoration: none;
          display: flex; justify-content: space-between; align-items: center; gap: 12px;
          box-shadow: 0 10px 34px rgba(46,107,255,.35); transition: transform .25s var(--ease), box-shadow .25s; }}
  .cta:hover {{ transform: translateY(-2px); box-shadow: 0 14px 40px rgba(46,107,255,.5); }}
  .cta b {{ font-weight: 500; font-size: 15px; }}
  .cta .small {{ color: #dfe7ff; }}
  .cta .arrow {{ font-size: 22px; transition: transform .25s var(--ease); }}
  .cta:hover .arrow {{ transform: translate(2px, -2px); }}

  /* ---------- white sections */
  .paper {{ background: var(--paper); color: var(--ink); }}
  .why {{ display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 2.2fr); gap: var(--pad);
          padding: calc(var(--pad) * 4) var(--pad) calc(var(--pad) * 2.5); }}
  .statement {{ font-size: clamp(28px, 3.6vw, 56px); line-height: 1.06; letter-spacing: -0.035em; margin: 0;
                text-indent: 18%; font-weight: 450; }}
  .statement span {{ color: var(--blue); }}

  /* ---------- the live preview: the product, playing itself */
  .demo-wrap {{ padding: 0 var(--pad) calc(var(--pad) * 3); }}
  .demo {{ background: #111; color: #fff; border-radius: 14px; overflow: hidden; box-shadow: 0 30px 80px rgba(0,0,0,.18); }}
  .chrome {{ display: flex; align-items: center; gap: 7px; padding: 12px 16px; border-bottom: 1px solid #222; }}
  .chrome i {{ width: 10px; height: 10px; border-radius: 50%; background: #333; }}
  .chrome span {{ margin-left: 10px; font: 12px var(--mono); color: var(--mute); }}
  .chrome a {{ margin-left: auto; font: 12px var(--mono); color: var(--blue); text-decoration: none; }}
  .demo-body {{ display: grid; grid-template-columns: 1.1fr 1fr; min-height: 380px; }}
  #demo-rows {{ list-style: none; margin: 0; padding: 10px; border-right: 1px solid #222; }}
  #demo-rows li {{ display: grid; grid-template-columns: 150px 1fr 44px; gap: 12px; align-items: baseline; padding: 13px 12px;
                   border-radius: 8px; cursor: pointer; font-size: 14px; transition: background .3s var(--ease); }}
  #demo-rows li b {{ font-weight: 500; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  #demo-rows li span {{ color: #9a9a9a; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  #demo-rows li em {{ font: 13px var(--mono); font-style: normal; color: #bbb; text-align: right; }}
  #demo-rows li:hover {{ background: #1c1c1c; }}
  #demo-rows li.on {{ background: var(--blue); }} #demo-rows li.on span, #demo-rows li.on em {{ color: #e6ecff; }}
  .card {{ padding: 28px 30px; }}
  .card .n {{ font-size: clamp(30px, 3vw, 44px); font-weight: 500; letter-spacing: -0.045em; line-height: 1; }}
  .card .p {{ color: var(--mute); font-size: 13px; margin-top: 8px; }}
  .card .t {{ font-size: 16px; margin: 16px 0 20px; color: #d8d8d8; line-height: 1.45; }}
  .card ol {{ list-style: none; margin: 0; padding: 0; }}
  .card ol li {{ display: grid; grid-template-columns: 20px 1fr; padding: 6px 0; font-size: 14px; line-height: 1.45; color: #e8e8e8; }}
  .card ol li::before {{ content: "✓"; color: var(--blue); font-weight: 600; }}
  .card .src {{ font: 11px var(--mono); color: var(--blue); text-decoration: none; margin-left: 6px; white-space: nowrap; }}
  .card .facts {{ display: flex; gap: 28px; margin-top: 20px; padding-top: 16px; border-top: 1px solid #222; font: 13px var(--mono); }}
  .card .facts b {{ display: block; font: 11px var(--mono); color: var(--mute); font-weight: 400; margin-bottom: 2px; }}
  .fadein {{ animation: fade .45s var(--ease) both; }}
  @keyframes fade {{ from {{ opacity: 0; transform: translateY(4px); }} to {{ opacity: 1; transform: none; }} }}

  /* ---------- the funnel: four numbers */
  .funnel {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); padding: 0 var(--pad); border-top: 1px solid #e3e3e3; }}
  .funnel > div {{ padding: 22px 0 30px; }}
  .funnel > div + div {{ padding-left: var(--pad); border-left: 1px solid #e3e3e3; }}
  .funnel .num {{ font-size: clamp(40px, 5.4vw, 84px); font-weight: 500; letter-spacing: -0.05em; line-height: 1; }}
  .funnel .num.blue {{ color: var(--blue); }}
  .funnel p {{ margin: 10px 0 0; font-size: 14px; color: #555; }}
  .proof {{ padding: 14px var(--pad) 28px; font-size: 14px; color: #555; border-top: 1px solid #e3e3e3; }}
  .proof b {{ color: var(--ink); font-weight: 500; }}

  /* ---------- a few companies as tiles */
  .grid-head {{ display: flex; justify-content: space-between; align-items: baseline;
                padding: calc(var(--pad) * 2) var(--pad) 14px; border-top: 1px solid #e3e3e3; }}
  .grid-head h2 {{ margin: 0; font-size: clamp(26px, 2.6vw, 40px); font-weight: 500; letter-spacing: -0.035em; }}
  .grid-head a {{ color: var(--blue); text-decoration: none; }}
  .grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 3px; padding: 0 var(--pad) calc(var(--pad) * 3); }}
  .tile {{ min-height: 300px; padding: 22px; display: flex; flex-direction: column; justify-content: space-between;
           gap: 28px; border-radius: 4px; text-decoration: none; transition: transform .3s var(--ease), background .3s; }}
  .tile-dark {{ background: #141414; color: #fff; }}
  .tile-light {{ background: var(--grey); color: var(--ink); }}
  .tile:hover {{ background: var(--blue); color: #fff; }}
  .tags {{ display: flex; flex-wrap: wrap; gap: 6px; }}
  .tag {{ font-family: var(--mono); font-size: 11px; border: 1px solid currentColor; border-radius: 5px; padding: 2px 7px; opacity: .75; }}
  .tile h3 {{ margin: 0; font-size: clamp(32px, 3.4vw, 52px); font-weight: 500; letter-spacing: -0.045em; line-height: 1; }}
  .tile .where {{ font-size: 13px; opacity: .6; margin: 8px 0 12px; }}
  .tile p {{ margin: 0; font-size: 15px; line-height: 1.45; opacity: .85; max-width: 46ch; }}

  /* ---------- how it works: black strip */
  .how {{ display: grid; grid-template-columns: minmax(0, 1fr) repeat(3, minmax(0, 1fr)); gap: var(--pad);
          padding: calc(var(--pad) * 3) var(--pad); }}
  .how .label.b {{ color: var(--blue); }}
  .how {{ grid-template-columns: repeat(4, minmax(0, 1fr)); row-gap: calc(var(--pad) * 1.6); }}
  .how-head {{ grid-column: 1 / -1; display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 3fr); gap: var(--pad); }}
  .how-lead {{ margin: 0; font-size: clamp(24px, 2.6vw, 40px); line-height: 1.1; letter-spacing: -0.03em; color: #f2f2f2; }}
  .how > div:not(.how-head) {{ border-top: 1px solid #2a2a2a; padding-top: 16px; }}
  .how h4 {{ margin: 10px 0 8px; font-size: 26px; font-weight: 500; letter-spacing: -0.03em; }}
  .how > div:not(.how-head) > p {{ margin: 0; font-size: 15px; line-height: 1.6; color: #c4c4c4; }}

  /* ---------- footer */
  footer {{ padding: var(--pad); border-top: 1px solid #262626; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--pad); }}
  footer .small a {{ color: #d8d8d8; text-decoration: none; border-bottom: 1px solid #444; }}
  footer .small a:hover {{ color: var(--blue); border-color: var(--blue); }}

  /* ---------- scroll reveal (D43); shown at once without JS, for crawlers and link previews, or with reduced motion */
  .js .reveal {{ opacity: 0; transform: translateY(22px); transition: opacity .9s var(--ease) var(--d, 0ms), transform .9s var(--ease) var(--d, 0ms); }}
  .js .reveal.in {{ opacity: 1; transform: none; }}
  .js .tile.reveal.in {{ transition: opacity .9s var(--ease) var(--d, 0ms), transform .3s var(--ease), background .3s; }}
  .js .tile.reveal.in:hover {{ transform: translateY(-4px); }}

  @media (max-width: 820px) {{
    .hero {{ padding-bottom: 96px; }}
    .hero-top {{ grid-template-columns: 1fr 1fr; }} .hide-sm {{ display: none; }}
    .cta {{ top: auto; bottom: 14px; right: 14px; left: 14px; width: auto; }}
    .why, .how, .how-head, footer, .demo-body {{ grid-template-columns: 1fr; }}
    .statement {{ text-indent: 0; }}
    #demo-rows {{ border-right: 0; border-bottom: 1px solid #222; }} #demo-rows li {{ grid-template-columns: 110px 1fr 40px; }}
    .funnel {{ grid-template-columns: 1fr 1fr; }} .funnel > div:nth-child(3) {{ padding-left: 0; border-left: 0; }}
    .grid {{ grid-template-columns: 1fr; }}
    .grid .tile:nth-child(odd) {{ background: #141414; color: #fff; }} .grid .tile:nth-child(even) {{ background: var(--grey); color: var(--ink); }}
    .tile {{ min-height: 240px; }}
  }}
  @media (prefers-reduced-motion: reduce) {{ .wordmark > span, .wordmark .wv {{ animation: none !important; }} html {{ scroll-behavior: auto; }}
    .js .reveal {{ opacity: 1; transform: none; transition: none; }} }}
</style>
</head>
<body>

<a class="cta" href="{tool}">
  <span><b>Open the tool</b><br><span class="small">{meta['shortlisted']} shortlisted of {meta['seed']:,} tracked</span></span>
  <span class="arrow">↗</span>
</a>

<header class="hero">
  <div class="hero-top">
    <div class="small">Research-backed AI startups<br>Germany · Austria · Switzerland</div>
    <div class="small hide-sm">Berlin<br><span id="clock">&nbsp;</span></div>
  </div>
  <div class="hero-mid">
    <div class="lead">Every startup scoured.<br><span>Every claim sourced.</span></div>
    <div class="small" style="text-align:right">./{e(meta['built'][:4])}<br>student project</div>
  </div>
  <h1 class="wordmark" aria-label="scoured.">{wordmark}</h1>
</header>

<main class="paper">
  <section class="why reveal">
    <div class="label"><span class="b">.</span> Why</div>
    <p class="statement">The first trace of a deep-tech startup is rarely a funding round. It's a research grant, <span>years earlier.</span></p>
  </section>

  <div class="demo-wrap reveal">
    <div class="demo" aria-label="Live preview of the shortlist">
      <div class="chrome"><i></i><i></i><i></i><span>scoured. / shortlist</span><a href="{tool}">open the full tool ↗</a></div>
      <div class="demo-body">
        <ul id="demo-rows">{row_html}</ul>
        <div class="card" id="demo-card"></div>
      </div>
    </div>
  </div>

  <section class="funnel reveal" aria-label="From all companies to the shortlist">{funnel_html}</section>
  <div class="proof reveal"><b>{meta['verified']:,} of {meta['statements']:,}</b> AI statements passed the source check ({rate}). The rest were withheld.</div>

  <section>
    <div class="grid-head reveal"><h2>On the list</h2><a class="label" href="{tool}">All {meta['shortlisted']} in the tool ↗</a></div>
    <div class="grid">{tiles}</div>
  </section>
</main>

<section class="how reveal" id="how">
  <div class="how-head"><div class="label"><span class="b">.</span> How it works</div>
    <p class="how-lead">Four steps, from public records to a shortlist you can check line by line.</p></div>
  <div><span class="label b">01</span><h4>Find</h4>
    <p>Deep-tech startups leave a trace long before a funding round: an EU research grant, or a place on a university's
       spin-off list. scoured. reads every EU-funded project with a partner in Germany, Austria or Switzerland (CORDIS),
       plus the spin-off registers of ETH Zurich, EPFL and TU Wien, and keeps the companies doing AI research with a university.</p></div>
  <div><span class="label b">02</span><h4>Read</h4>
    <p>For each company it fetches the company's own website, following each site's robots.txt rules, and makes sure the
       site really belongs to that company. No LinkedIn, no scraped profiles: company-level public data only.</p></div>
  <div><span class="label b">03</span><h4>Check</h4>
    <p>An AI analyst (Claude) answers two questions an analyst would ask first: is this a real startup, and is AI the
       product? Every answer must quote its source. Then code, not the AI, re-reads the source and withholds any quote
       it can't find, so nothing is shown that the source doesn't say.</p></div>
  <div><span class="label b">04</span><h4>Shortlist</h4>
    <p>Companies that pass both questions make the list, each with a one-line summary, the reasons it fits, its latest
       verified funding round and a one-page memo. Every claim links to its source, and you can overrule the AI's verdict.</p></div>
</section>

<footer>
  <div class="small">scoured<span class="blue">.</span><br>Every startup scoured. Every claim sourced.</div>
  <div class="small">Data: CORDIS (© European Union, CC BY 4.0); EPFL, TU Wien and ETH Zurich spin-off lists.<br>A first screen, not investment advice. Snapshot {e(meta['built'])}.</div>
  <div class="small">Built solo by {e(AUTHOR)} with Claude Code.<br><a href="{tool}">Open the tool ↗</a>{" · " + gh if gh else ""}</div>
</footer>

<script id="preview-data" type="application/json">{data}</script>
<script>
(() => {{
  const clock = document.getElementById("clock");
  const tick = () => clock.textContent = new Date().toLocaleTimeString("de-DE", {{ timeZone: "Europe/Berlin" }});
  tick(); setInterval(tick, 1000);

  // wordmark wave: starts on hover; when the mouse leaves, the current loop finishes (it ends at rest) (D44)
  const wm = document.querySelector(".wordmark");
  let stopWave = false;
  if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {{
    wm.addEventListener("mouseenter", () => {{ stopWave = false; wm.classList.add("waving"); }});
    wm.addEventListener("mouseleave", () => {{ stopWave = true; }});
    wm.addEventListener("animationiteration", (ev) => {{ if (stopWave && ev.animationName.startsWith("hw")) wm.classList.remove("waving"); }});
    setTimeout(() => {{ if (!wm.classList.contains("waving")) {{ stopWave = !wm.matches(":hover"); wm.classList.add("waving"); }} }}, 1750);
  }}

  // the live preview: steps through real shortlisted companies; a click picks one (text only, never HTML)
  const rows = JSON.parse(document.getElementById("preview-data").textContent);
  const list = document.getElementById("demo-rows"), card = document.getElementById("demo-card");
  const el = (tag, cls, text) => {{ const n = document.createElement(tag); if (cls) n.className = cls; if (text) n.textContent = text; return n; }};
  const safe = (u) => /^https?:\\/\\//i.test(u || "");
  let i = 0, timer;
  function show(k) {{
    i = k; const r = rows[k];
    list.querySelectorAll("li").forEach((li, j) => li.classList.toggle("on", j === k));
    const wrap = el("div", "fadein");
    wrap.append(el("div", "n", r.name), el("div", "p", r.place), el("div", "t", r.teaser), el("div", "label", "Why it's on the list"));
    const ol = el("ol");
    r.why.forEach((w) => {{ const li = el("li"), s = el("span", "", w.text);
      if (safe(w.url)) {{ const a = el("a", "src", "source ↗"); a.href = w.url; a.target = "_blank"; a.rel = "noopener"; s.append(a); }}
      li.append(s); ol.append(li); }});
    const facts = el("div", "facts");
    [["Founded", r.founded || "–"], ["Last round", r.round || "–"], ["EIC winner", r.eic ? "yes" : "no"]].forEach(([k, v]) => {{
      const d = el("div", "", v); d.prepend(el("b", "", k)); facts.append(d); }});
    wrap.append(ol, facts); card.replaceChildren(wrap);
  }}
  const cycle = () => {{ clearInterval(timer); timer = setInterval(() => show((i + 1) % rows.length), 3800); }};
  list.addEventListener("click", (ev) => {{ const li = ev.target.closest("li[data-i]"); if (li) {{ show(+li.dataset.i); cycle(); }} }});
  if (rows.length) {{ show(0); cycle(); }}

  // sections rise into view once; the funnel numbers count up
  const items = document.querySelectorAll(".reveal");
  const countUp = (n) => {{ const end = +n.dataset.n, t0 = performance.now();
    const step = (t) => {{ const p = Math.min(1, (t - t0) / 1200); n.textContent = Math.round(end * (1 - Math.pow(1 - p, 3))).toLocaleString("en-US");
      if (p < 1) requestAnimationFrame(step); }}; requestAnimationFrame(step); }};
  const reveal = (x) => {{ if (x.classList.contains("in")) return; x.classList.add("in");
    if (document.documentElement.classList.contains("js")) x.querySelectorAll(".num[data-n]").forEach(countUp); }};
  if (!("IntersectionObserver" in window) || matchMedia("(prefers-reduced-motion: reduce)").matches) items.forEach(reveal);
  else {{
    const io = new IntersectionObserver((es) => es.forEach((en) => {{ if (en.isIntersecting) {{ reveal(en.target); io.unobserve(en.target); }} }}),
                                        {{ rootMargin: "0px 0px -8% 0px" }});
    items.forEach((x) => io.observe(x));
    const catchUp = () => items.forEach((x) => {{ if (x.getBoundingClientRect().top < innerHeight) reveal(x); }});
    addEventListener("scroll", catchUp, {{ passive: true }}); setInterval(catchUp, 1500);
  }}
}})();
</script>
</body>
</html>
"""


def build(github: str = "", out: Path = SITE_DIR, conn=None) -> Path:
    from spinout_scout import export
    from spinout_scout.quality.report import enforce
    if DEFAULT_DB.exists():
        enforce(conn or connect(DEFAULT_DB), "website build")  # never publish numbers from data that fails the checks
        from spinout_scout import demo
        demo.main()
    meta = export.build(out=out / "data" / "companies.json")
    data = json.loads((out / "data" / "companies.json").read_text(encoding="utf-8"))
    (out / "fonts").mkdir(parents=True, exist_ok=True)
    for f in ("Geist-Variable.woff2", "GeistMono-Variable.woff2", "Geist-LICENSE.txt"):
        shutil.copy2(FONTS / f, out / "fonts" / f)
    for src, dest in (("s-mark.svg", "favicon.svg"), ("favicon.ico", "favicon.ico"),
                      ("apple-touch-icon.png", "apple-touch-icon.png")):
        shutil.copy2(BRAND / src, out / dest)
    page = out / "index.html"
    page.write_text(render(meta, preview(data["companies"], meta["sectors"]), github=github), encoding="utf-8")
    print(f"Wrote {page.relative_to(ROOT)} and site/data/companies.json: {meta['shortlisted']} shortlisted of "
          f"{meta['seed']} tracked. Preview: python -m http.server 8600 --directory site")
    return page


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the public website into site/.")
    ap.add_argument("--github", nargs="?", const=GITHUB, default="",
                    help="add the GitHub link to the footer (default: the public repository); off until the privacy sweep")
    build(ap.parse_args().github)


if __name__ == "__main__":
    main()
