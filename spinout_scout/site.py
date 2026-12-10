"""Build the public website: the front page plus the fast web app's data (D64, D65).

    .venv\\Scripts\\python.exe -m spinout_scout.site                         # free; writes site/
    .venv\\Scripts\\python.exe -m spinout_scout.site --github https://github.com/...   # once the repo is public

One command: the quality gate, a fresh public copy of the data, the web app's data file
(site/data/companies.json) and the front page (site/index.html). The front page shows few words: one
promise, the product itself (a live preview built from real shortlisted companies), the funnel in four
numbers and three steps. The long explanations live in the reports (README, BACKTEST.md, DECISIONS.md).
Everything is static, so it loads instantly and hosts for free anywhere.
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
AUTHOR = "Bilegsain (Jun) Khugjilt"
PREVIEW_N = 6  # shortlisted companies in the front page's live preview


def preview(companies: list[dict]) -> list[dict]:
    """The first shortlisted companies, trimmed to what the preview shows (all of it already in the data file)."""
    out = []
    for c in [c for c in companies if c["verdict"] == "shortlisted"][:PREVIEW_N]:
        out.append({"id": c["id"], "name": c["name"], "teaser": c["teaser"], "place": c["place"],
                    "founded": c["founded"], "round": c["funding_short"], "eic": c["eic"],
                    "why": [{"text": i["text"], "url": i["url"]} for i in c["why"]["items"][:3]]})
    return out


def render(meta: dict, rows: list[dict], tool_url: str = "app/", github: str = "") -> str:
    """The front page as one HTML string. Text from the data is escaped; the preview data is embedded as JSON
    and written into the page with textContent, never as HTML."""
    e = html.escape
    tool = e(tool_url)
    rate = f"{meta['verified'] / meta['statements']:.1%}" if meta["statements"] else "–"
    gh = (f'<a href="{e(github)}" target="_blank" rel="noopener">GitHub ↗</a>' if github else "")
    gh_foot = (f' · <a href="{e(github)}" target="_blank" rel="noopener">Code and methodology on GitHub ↗</a>'
               if github else "")
    wave_css, wave_ms = wave_keyframes("hw", 8, step=70, half=150, pause=420, lift="-0.2em")
    letters = "".join(f'<span class="wv" style="animation-name:hw{i}">{ch}</span>' for i, ch in enumerate("scoured"))
    wordmark = f'{letters}<span class="wv dot" style="animation-name:hw7">.</span>'
    data = json.dumps(rows, ensure_ascii=False).replace("</", "<\\/")
    first = rows[0] if rows else {"name": "", "teaser": "", "place": "", "founded": "", "round": "", "why": []}
    funnel = [(meta["eu_companies"], "DACH companies in EU research"), (meta["seed"], "research-backed AI"),
              (meta["checked"], "checked by an AI analyst"), (meta["shortlisted"], "worth a first call")]
    funnel_html = "".join(
        f'<div class="f reveal" style="--d:{i * 90}ms"><div class="fn" data-n="{n}">{n:,}</div><div class="fl">{e(label)}</div></div>'
        + ('<div class="arrow reveal" aria-hidden="true">→</div>' if i < len(funnel) - 1 else "")
        for i, (n, label) in enumerate(funnel))
    row_html = "".join(
        f'<li data-i="{i}" class="{"on" if i == 0 else ""}"><b>{e(r["name"])}</b><span>{e(r["teaser"])}</span>'
        f'<em>{e(r["founded"] or "–")}</em></li>' for i, r in enumerate(rows))
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>scoured. · Every startup scoured. Every claim sourced.</title>
<meta name="description" content="Research-backed AI startups in Germany, Austria and Switzerland, pre-screened for VC analysts. Every claim links to its source.">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<link rel="preload" href="fonts/Geist-Variable.woff2" as="font" type="font/woff2" crossorigin>
<link rel="prefetch" href="data/companies.json">
<script>document.documentElement.dataset.theme = localStorage.getItem("scoured-theme") ||
  (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  // entrance animations only for a person looking at the page; link previews and crawlers see everything at once
  if (document.visibilityState === "visible") document.documentElement.classList.add("anim");</script>
<style>
@font-face {{ font-family: "Geist"; src: url("fonts/Geist-Variable.woff2") format("woff2"); font-weight: 100 900; font-display: swap; }}
@font-face {{ font-family: "Geist Mono"; src: url("fonts/GeistMono-Variable.woff2") format("woff2"); font-weight: 100 900; font-display: swap; }}
:root {{ --bg:#fff; --bg-2:#f6f6f4; --line:#e7e7e3; --line-2:#d6d6d1; --text:#0b0b0c; --soft:#3a3a3f; --muted:#75757b;
        --ink:#0b0b0c; --on-ink:#fff; --blue:#2e6bff; --yes:#127a4a; --ease:cubic-bezier(.2,.8,.2,1);
        --sans:"Geist","Segoe UI",Arial,sans-serif; --mono:"Geist Mono",Consolas,monospace;
        --shadow:0 30px 80px rgba(0,0,0,.10),0 6px 18px rgba(0,0,0,.05); }}
[data-theme="dark"] {{ --bg:#050506; --bg-2:#0f0f11; --line:#1f1f23; --line-2:#2e2e33; --text:#f2f2ee; --soft:#c9c9c4;
        --muted:#8b8b92; --ink:#f2f2ee; --on-ink:#050506; --yes:#4cc38a; --shadow:0 30px 80px rgba(0,0,0,.6),0 0 0 1px #1f1f23; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--bg); color:var(--text); font:16px/1.5 var(--sans); -webkit-font-smoothing:antialiased; }}
a {{ color:inherit; }}
.bar {{ position:sticky; top:0; z-index:10; display:flex; justify-content:space-between; align-items:center; padding:16px 32px;
        background:color-mix(in srgb, var(--bg) 82%, transparent); backdrop-filter:blur(12px); -webkit-backdrop-filter:blur(12px); }}
.brand {{ font-weight:600; font-size:20px; letter-spacing:-.04em; text-decoration:none; display:inline-flex; }}
.wv {{ display:inline-block; animation:none 0s linear 0s infinite both; animation-duration:{wave_ms}ms; }}
.brand:hover .wv {{ animation-play-state:running; }} .brand:not(:hover) .wv {{ animation-name:none !important; }}
.dot {{ color:var(--blue); }}
{wave_css}
.bar nav {{ display:flex; align-items:center; gap:22px; font-size:14px; color:var(--soft); }}
.bar nav a {{ text-decoration:none; }} .bar nav a:hover {{ color:var(--text); }}
.btn {{ display:inline-flex; align-items:center; gap:8px; height:42px; padding:0 18px; border-radius:10px; text-decoration:none;
        font-size:15px; border:1px solid var(--line-2); transition:transform .15s, background .2s, border-color .2s; }}
.btn:hover {{ border-color:var(--ink); }} .btn:active {{ transform:scale(.98); }}
.btn.primary {{ background:var(--ink); color:var(--on-ink); border-color:var(--ink); }}
.btn.small {{ height:34px; padding:0 13px; font-size:14px; }}
.btn .ar {{ transition:transform .2s var(--ease); }} .btn:hover .ar {{ transform:translateX(3px); }}
.icon {{ width:34px; height:34px; border-radius:50%; border:1px solid var(--line); background:transparent; cursor:pointer; color:inherit; }}
[data-theme="dark"] .sun, [data-theme="light"] .moon {{ display:none; }}
main {{ max-width:1180px; margin:0 auto; padding:0 32px; }}
.hero {{ text-align:center; padding:96px 0 56px; }}
.kicker {{ display:inline-flex; gap:8px; align-items:center; font:500 12.5px var(--mono); color:var(--muted); border:1px solid var(--line);
           border-radius:999px; padding:5px 12px; margin-bottom:26px; }}
.kicker i {{ width:7px; height:7px; border-radius:50%; background:var(--yes); box-shadow:0 0 0 0 var(--yes); animation:pulse 2s infinite; }}
h1 {{ font-size:clamp(40px, 7vw, 92px); line-height:.98; letter-spacing:-.055em; font-weight:600; margin:0; }}
h1 .l2 {{ color:var(--muted); }}
.lede {{ font-size:clamp(17px, 1.6vw, 20px); color:var(--soft); max-width:620px; margin:24px auto 34px; }}
.ctas {{ display:flex; gap:10px; justify-content:center; flex-wrap:wrap; }}
.demo {{ margin:64px auto 0; max-width:1060px; border:1px solid var(--line); border-radius:16px; background:var(--bg); box-shadow:var(--shadow);
         overflow:hidden; text-align:left; }}
.chrome {{ display:flex; align-items:center; gap:7px; padding:12px 16px; border-bottom:1px solid var(--line); background:var(--bg-2); }}
.chrome i {{ width:10px; height:10px; border-radius:50%; background:var(--line-2); }}
.chrome span {{ margin-left:12px; font:12.5px var(--mono); color:var(--muted); }}
.demo-body {{ display:grid; grid-template-columns:1.1fr 1fr; min-height:360px; }}
#demo-rows {{ list-style:none; margin:0; padding:8px; border-right:1px solid var(--line); }}
#demo-rows li {{ display:grid; grid-template-columns:140px 1fr 44px; gap:12px; align-items:baseline; padding:12px 12px; border-radius:10px;
            cursor:pointer; transition:background .25s; font-size:14px; }}
#demo-rows li b {{ font-weight:600; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }}
#demo-rows li span {{ color:var(--muted); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }}
#demo-rows li em {{ font:13px var(--mono); font-style:normal; color:var(--soft); text-align:right; }}
#demo-rows li:hover {{ background:var(--bg-2); }} #demo-rows li.on {{ background:var(--ink); color:var(--on-ink); }}
#demo-rows li.on span, #demo-rows li.on em {{ color:var(--on-ink); opacity:.75; }}
.card {{ padding:26px 28px; }}
.card .n {{ font-size:30px; font-weight:600; letter-spacing:-.04em; }}
.card .p {{ color:var(--muted); font-size:13.5px; margin-top:2px; }}
.card .t {{ font-size:16px; margin:16px 0 18px; color:var(--soft); }}
.card .h {{ font:500 11px var(--mono); letter-spacing:.08em; text-transform:uppercase; color:var(--muted); margin-bottom:8px; }}
.card ol {{ list-style:none; margin:0; padding:0; }}
.card ol li {{ display:grid; grid-template-columns:20px 1fr; padding:6px 0; font-size:14.5px; cursor:default; border-radius:0; }}
.card ol li::before {{ content:"✓"; color:var(--yes); font-weight:600; }}
.card .src {{ font:500 11px var(--mono); color:var(--muted); border:1px solid var(--line); border-radius:4px; padding:1px 5px; margin-left:6px;
              text-decoration:none; white-space:nowrap; }}
.card .facts {{ display:flex; gap:24px; margin-top:18px; padding-top:16px; border-top:1px solid var(--line); font:13px var(--mono); color:var(--soft); }}
.card .facts b {{ display:block; font:12px var(--sans); color:var(--muted); }}
.fadein {{ animation:fade .45s var(--ease) both; }}
section {{ padding:110px 0 0; }}
.sec-h {{ font-size:clamp(28px, 3.6vw, 44px); letter-spacing:-.045em; font-weight:600; line-height:1.05; margin:0 0 40px; text-align:center; }}
.funnel {{ display:flex; align-items:center; justify-content:center; gap:18px; flex-wrap:wrap; }}
.f {{ text-align:center; min-width:150px; }}
.fn {{ font:500 clamp(36px, 5vw, 60px) var(--mono); letter-spacing:-.06em; }}
.f:last-of-type .fn {{ color:var(--blue); }}
.fl {{ color:var(--muted); font-size:14px; }}
.arrow {{ color:var(--line-2); font-size:28px; }}
.steps {{ display:grid; grid-template-columns:repeat(3, minmax(0, 1fr)); gap:14px; }}
.step {{ border:1px solid var(--line); border-radius:16px; padding:28px; background:var(--bg); transition:border-color .25s, transform .25s var(--ease); }}
.step:hover {{ border-color:var(--line-2); transform:translateY(-3px); }}
.step .k {{ font:500 13px var(--mono); color:var(--muted); }}
.step h3 {{ font-size:22px; letter-spacing:-.03em; margin:46px 0 6px; font-weight:600; }}
.step p {{ margin:0; color:var(--muted); font-size:15px; }}
.proof {{ display:grid; grid-template-columns:1fr 1fr; gap:14px; }}
.proof > div {{ border:1px solid var(--line); border-radius:16px; padding:32px; }}
.proof .big {{ font:500 56px var(--mono); letter-spacing:-.06em; }}
.proof p {{ margin:6px 0 0; color:var(--muted); }}
.end {{ text-align:center; padding:120px 0 90px; }}
.end h2 {{ font-size:clamp(30px, 4vw, 52px); letter-spacing:-.05em; margin:0 0 26px; font-weight:600; }}
footer {{ border-top:1px solid var(--line); padding:26px 32px 40px; font-size:13px; color:var(--muted); display:flex;
          justify-content:space-between; gap:20px; flex-wrap:wrap; max-width:1180px; margin:0 auto; }}
.anim .reveal {{ opacity:0; transform:translateY(14px); transition:opacity .7s var(--ease), transform .7s var(--ease); transition-delay:var(--d, 0ms); }}
.anim .reveal.in {{ opacity:1; transform:none; }}
.anim .rise {{ animation:rise .8s var(--ease) both; animation-delay:var(--d, 0ms); }}
@keyframes rise {{ from {{ opacity:0; transform:translateY(16px); }} to {{ opacity:1; transform:none; }} }}
@keyframes fade {{ from {{ opacity:0; transform:translateY(4px); }} to {{ opacity:1; transform:none; }} }}
@keyframes pulse {{ 0% {{ box-shadow:0 0 0 0 color-mix(in srgb, var(--yes) 60%, transparent); }} 70%, 100% {{ box-shadow:0 0 0 8px transparent; }} }}
@media (prefers-reduced-motion: reduce) {{ *, *::before, *::after {{ animation:none !important; transition:none !important; }} .reveal {{ opacity:1; transform:none; }} }}
@media (max-width: 860px) {{ .demo-body, .proof {{ grid-template-columns:1fr; }} #demo-rows {{ border-right:0; border-bottom:1px solid var(--line); }}
  .steps {{ grid-template-columns:1fr; }} .arrow {{ display:none; }} .bar {{ padding:14px 18px; }} main {{ padding:0 18px; }}
  .bar nav .hide {{ display:none; }} #demo-rows li {{ grid-template-columns:110px 1fr 40px; }} }}
</style>
</head>
<body>
<header class="bar">
  <a class="brand" href="./" aria-label="scoured. home">{wordmark}</a>
  <nav><a class="hide" href="#how">How it works</a>{gh}
    <button class="icon" id="theme" aria-label="Switch light or dark"><span class="sun">☀</span><span class="moon">☾</span></button>
    <a class="btn primary small" href="{tool}">Open the shortlist</a></nav>
</header>

<main>
  <div class="hero">
    <div class="kicker rise"><i></i>{meta['shortlisted']} startups shortlisted · snapshot {e(meta['built'])}</div>
    <h1 class="rise" style="--d:60ms">Every startup scoured.<br><span class="l2">Every claim sourced.</span></h1>
    <p class="lede rise" style="--d:140ms">The research-backed AI startups of Germany, Austria and Switzerland, pre-screened for VC analysts.</p>
    <div class="ctas rise" style="--d:200ms"><a class="btn primary" href="{tool}">Open the shortlist <span class="ar">→</span></a>
      <a class="btn" href="#how">How it works</a></div>

    <div class="demo rise" style="--d:300ms" aria-label="Live preview of the shortlist">
      <div class="chrome"><i></i><i></i><i></i><span>scoured. / shortlist</span></div>
      <div class="demo-body">
        <ul id="demo-rows">{row_html}</ul>
        <div class="card" id="demo-card">
          <div class="n">{e(first['name'])}</div><div class="p">{e(first['place'])}</div>
          <div class="t">{e(first['teaser'])}</div>
        </div>
      </div>
    </div>
  </div>

  <section>
    <h2 class="sec-h reveal">From {meta['eu_companies']:,} companies to {meta['shortlisted']} worth a call.</h2>
    <div class="funnel">{funnel_html}</div>
  </section>

  <section id="how">
    <h2 class="sec-h reveal">How it works</h2>
    <div class="steps">
      <div class="step reveal"><div class="k">01</div><h3>Find</h3><p>EU research grants and university spin-off lists, where lab startups appear first.</p></div>
      <div class="step reveal" style="--d:90ms"><div class="k">02</div><h3>Check</h3><p>An AI analyst reads each company. Code verifies every quote against its source.</p></div>
      <div class="step reveal" style="--d:180ms"><div class="k">03</div><h3>Shortlist</h3><p>One line, why it fits, the latest round, a memo. Every claim one click from its source.</p></div>
    </div>
  </section>

  <section>
    <div class="proof">
      <div class="reveal"><div class="big">{rate}</div><p>of the AI's statements passed our source check. The rest were withheld, never shown.</p></div>
      <div class="reveal" style="--d:90ms"><div class="big">Company</div><p>level data only (GDPR). No founder profiles, no LinkedIn scraping; names in quotes are redacted.</p></div>
    </div>
  </section>

  <div class="end"><h2 class="reveal">See who's on the list.</h2>
    <a class="btn primary reveal" href="{tool}">Open the shortlist <span class="ar">→</span></a></div>
</main>

<footer>
  <span>Built solo by {e(AUTHOR)}, a business student, with Claude Code. Berlin, 2026{gh_foot}.</span>
  <span>A first screen, not investment advice. Data: CORDIS (© EU, CC BY 4.0), EPFL, TU Wien and ETH Zurich spin-off lists.</span>
</footer>

<script id="preview-data" type="application/json">{data}</script>
<script>
(() => {{
  const rows = JSON.parse(document.getElementById("preview-data").textContent);
  const list = document.getElementById("demo-rows"), card = document.getElementById("demo-card");
  const el = (tag, cls, text) => {{ const n = document.createElement(tag); if (cls) n.className = cls; if (text) n.textContent = text; return n; }};
  const safe = (u) => /^https?:\\/\\//i.test(u || "") ? u : "";
  let i = 0, timer;
  function show(k) {{
    i = k; const r = rows[k];
    list.querySelectorAll("li").forEach((li, j) => li.classList.toggle("on", j === k));
    card.replaceChildren();
    const wrap = el("div", "fadein");
    wrap.append(el("div", "n", r.name), el("div", "p", r.place), el("div", "t", r.teaser), el("div", "h", "Why it's on the list"));
    const ol = el("ol");
    r.why.forEach((w) => {{ const li = el("li"); const s = el("span", "", w.text);
      if (safe(w.url)) {{ const a = el("a", "src", "source ↗"); a.href = w.url; a.target = "_blank"; a.rel = "noopener"; s.append(a); }}
      li.append(s); ol.append(li); }});
    const facts = el("div", "facts");
    [["Founded", r.founded || "–"], ["Last round", r.round || "–"], ["EIC winner", r.eic ? "yes" : "no"]].forEach(([k, v]) => {{
      const d = el("div", "", v); d.prepend(el("b", "", k)); facts.append(d); }});
    wrap.append(ol, facts); card.append(wrap);
  }}
  const cycle = () => {{ clearInterval(timer); timer = setInterval(() => show((i + 1) % rows.length), 3600); }};
  list.addEventListener("click", (e) => {{ const li = e.target.closest("li[data-i]"); if (li) {{ show(+li.dataset.i); cycle(); }} }});
  if (rows.length) {{ show(0); cycle(); }}

  // numbers count up and sections fade in as they scroll into view
  const io = new IntersectionObserver((es) => es.forEach((en) => {{
    if (!en.isIntersecting) return;
    en.target.classList.add("in"); io.unobserve(en.target);
    const n = en.target.querySelector(".fn[data-n]");
    if (n) {{ const end = +n.dataset.n, t0 = performance.now();
      const tick = (t) => {{ const p = Math.min(1, (t - t0) / 1100), v = Math.round(end * (1 - Math.pow(1 - p, 3)));
        n.textContent = v.toLocaleString("en-US"); if (p < 1) requestAnimationFrame(tick); }};
      requestAnimationFrame(tick); }}
  }}), {{ threshold: 0.2 }});
  document.querySelectorAll(".reveal").forEach((x) => io.observe(x));
  setTimeout(() => document.querySelectorAll(".reveal").forEach((x) => x.classList.add("in")), 2500);  // never stay hidden

  document.getElementById("theme").addEventListener("click", () => {{
    const t = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = t; localStorage.setItem("scoured-theme", t);
  }});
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
    page.write_text(render(meta, preview(data["companies"]), github=github), encoding="utf-8")
    print(f"Wrote {page.relative_to(ROOT)} and site/data/companies.json: {meta['shortlisted']} shortlisted of "
          f"{meta['seed']} tracked. Open site/index.html through a local server (see README).")
    return page


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the public website into site/.")
    ap.add_argument("--github", default="", help="public repository link for the header and footer (once public)")
    build(ap.parse_args().github)


if __name__ == "__main__":
    main()
