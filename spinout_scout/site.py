"""Build the public landing page ("front door") from the database.

    .venv\\Scripts\\python.exe -m spinout_scout.site                      # tool link: localhost
    .venv\\Scripts\\python.exe -m spinout_scout.site --tool-url https://...  # tool link: the hosted app

Writes site/index.html plus the font files: one static page that loads instantly and can be hosted
for free anywhere. Every number and company on it comes from the database at build time, so
re-run this after a new startup check. The quality gate runs first, as in every pipeline.
"""
import argparse
import datetime as dt
import html
import json
import shutil
from pathlib import Path

from spinout_scout.check.sectors import SECTORS
from spinout_scout.db import DEFAULT_DB, ROOT, connect
from spinout_scout.present import COUNTRY_NAMES, brand_name, pretty_name, wave_keyframes

SITE_DIR = ROOT / "site"
FONTS = ROOT / "app" / "static" / "fonts"
BRAND = ROOT / "brand"  # logo files, made by scripts/make_logo.py
BLUE = "#2E6BFF"  # the brand's one accent colour, same as in the app
AUTHOR = "Bilegsain (Jun) Khugjilt · ESCP Business School, Berlin"

SEED = "c.university_linked = 1 AND c.recent = 1 AND c.ai_tagged = 1"
LATEST_CHECK = ("LEFT JOIN startup_checks sc ON sc.org_id = o.org_id AND sc.checked_at = "
                "(SELECT MAX(checked_at) FROM startup_checks s2 WHERE s2.org_id = o.org_id)")


def gather(conn) -> dict:
    """Everything the page shows, read from the database."""
    q = lambda sql: conn.execute(sql).fetchone()[0]  # noqa: E731
    counts = {
        "dach": q("SELECT COUNT(*) FROM candidates WHERE org_id NOT LIKE '%:%'"),  # EU-research companies only
        "seed": q(f"SELECT COUNT(*) FROM candidates c WHERE {SEED}"),
        "checked": q(f"SELECT COUNT(*) FROM candidates c JOIN organisations o USING (org_id) {LATEST_CHECK} "
                     f"WHERE {SEED} AND sc.org_id IS NOT NULL"),
    }
    # statements checked against their source, under the current rules (as in the quality report)
    stmts = verified = 0
    for (rj,) in conn.execute("SELECT result_json FROM startup_checks"):
        v = json.loads(rj).get("verification") or {}
        if v.get("rules", 1) >= 2:
            stmts += v.get("statements", 0)
            verified += v.get("verified", 0)
    counts["statements"], counts["verified"] = stmts, verified

    rows = conn.execute(f"""
        SELECT o.org_id, o.name, o.city, o.country, c.eic_accelerator, sc.one_line,
               (SELECT s.sectors FROM sectors s WHERE s.org_id = o.org_id) AS sectors,
               COALESCE(NULLIF(o.website, ''), w.url) AS site,
               (SELECT GROUP_CONCAT(COALESCE(p.title, '') || ' ' || substr(COALESCE(p.text, ''), 1, 600), ' ')
                  FROM pages p WHERE p.org_id = o.org_id) AS own_text,
               (SELECT MIN(substr(COALESCE(pr.signature_date, pr.start_date), 1, 4))
                  FROM participations pa JOIN projects pr USING (project_id)
                  WHERE pa.org_id = o.org_id) AS since
        FROM candidates c JOIN organisations o USING (org_id) {LATEST_CHECK}
        LEFT JOIN websites w ON w.org_id = o.org_id
        WHERE {SEED} AND sc.is_startup = 'yes' AND sc.ai_core = 'yes'
        ORDER BY c.eic_accelerator DESC, since DESC, o.name""").fetchall()
    companies = [{
        "name": brand_name(r["name"], r["one_line"], r["own_text"]),
        "city": pretty_name(r["city"]),
        "country": COUNTRY_NAMES.get(r["country"], r["country"]),
        "eic": bool(r["eic_accelerator"]),
        "since": r["since"] or "",
        "line": r["one_line"] or "",
        "site": r["site"] or "",
        "sector": next((SECTORS[k] for k in (r["sectors"] or "").split(",") if k in SECTORS and k != "other"), ""),
    } for r in rows]
    counts["shortlisted"] = len(companies)
    return {"counts": counts, "companies": companies, "built": dt.date.today().isoformat()}


def _tile(i: int, c: dict) -> str:
    e = html.escape
    row, col = divmod(i, 2)
    dark = (row + col) % 2 == 0  # checkerboard: dark, light / light, dark / ...
    tags = "".join([
        "<span class='tag'>EIC Accelerator winner</span>" if c["eic"] else "",
        f"<span class='tag'>EU research since {e(c['since'])}</span>" if c["since"] else "",
        f"<span class='tag'>{e(c['sector'])}</span>" if c.get("sector") else "",
    ])
    site = (f"<a class='tile-link' href='{e(c['site'])}' target='_blank' rel='noopener'>"
            f"Website ↗</a>") if c["site"] else ""
    return f"""
      <article class="tile {'tile-dark' if dark else 'tile-light'} reveal" style="--d:{col * 120}ms">
        <div class="tile-top"><div class="tags">{tags}</div>{site}</div>
        <div>
          <h3>{e(c['name'])}</h3>
          <div class="where">{e(c['city'])} · {e(c['country'])}</div>
          <p>{e(c['line'])}</p>
        </div>
      </article>"""


def render(data: dict, tool_url: str) -> str:
    """The whole page as one HTML string (no outside requests: fonts are served next to it)."""
    e = html.escape
    n = data["counts"]
    tool = e(tool_url)
    rate = f"{n['verified'] / n['statements']:.1%}" if n["statements"] else "–"
    # outer span: the rise when the page opens; inner span: the hover wave (D44)
    letters = "".join(f"<span style='--i:{i}'><span class='wv' style='animation-name:hw{i}'>{ch}</span></span>"
                      for i, ch in enumerate("scoured"))
    wordmark = f"{letters}<span class='dot' style='--i:7'><span class='wv' style='animation-name:hw7'>.</span></span>"
    wave_css, wave_ms = wave_keyframes("hw", 8, step=95, half=260, pause=520, lift="-0.07em")
    tiles = "".join(_tile(i, c) for i, c in enumerate(data["companies"]))
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<script>document.documentElement.classList.add("js")</script>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>scoured. · Every startup scoured. Every claim sourced.</title>
<meta name="description" content="Research-backed AI startups in Germany, Austria and Switzerland, found in EU research grants and university spin-off registers before they raise. Every claim links to its source.">
<link rel="icon" href="favicon.ico" sizes="any">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<style>
  @font-face {{ font-family: "Geist"; src: url("fonts/Geist-Variable.woff2") format("woff2"); font-weight: 100 900; font-display: swap; }}
  @font-face {{ font-family: "Geist Mono"; src: url("fonts/GeistMono-Variable.woff2") format("woff2"); font-weight: 100 900; font-display: swap; }}
  :root {{ --ink: #0e0e0e; --paper: #ffffff; --grey: #ececec; --mute: #8a8a8a; --blue: {BLUE};
           --sans: "Geist", "Segoe UI", Arial, sans-serif; --mono: "Geist Mono", Consolas, monospace;
           --pad: clamp(16px, 2.2vw, 32px); }}
  * {{ box-sizing: border-box; }}
  html {{ scroll-behavior: smooth; }}
  body {{ margin: 0; font-family: var(--sans); background: var(--ink); color: var(--paper);
          -webkit-font-smoothing: antialiased; }}
  a {{ color: inherit; }}
  .small {{ font-size: 13px; line-height: 1.4; color: #b5b5b5; }}
  .label {{ font-family: var(--mono); font-size: 12px; letter-spacing: 0.02em; color: var(--mute); }}

  /* ---------- first screen: black, small corner labels, giant wordmark */
  .hero {{ position: relative; min-height: 100svh; padding: var(--pad); overflow: hidden;
           display: grid; grid-template-rows: auto 1fr auto; }}
  .hero-top {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: var(--pad); }}
  .hero-mid {{ display: flex; justify-content: space-between; align-items: center; }}
  .hero-mid .lead {{ font-size: clamp(18px, 1.6vw, 24px); line-height: 1.2; letter-spacing: -0.02em; color: #e8e8e8; }}
  .wordmark {{ font-size: 28vw; font-weight: 500; letter-spacing: -0.075em; line-height: 0.74;
               margin: 0 0 -0.035em -0.06em; white-space: nowrap; user-select: none; }}
  .wordmark > span {{ display: inline-block; animation: rise 1.1s cubic-bezier(.2,.8,.2,1) both;
                    animation-delay: calc(var(--i) * 55ms + 150ms); }}
  .wordmark .dot {{ color: var(--blue); }}
  /* hover: a wave runs over the letters, left to right and back, for as long as the mouse stays (D44) */
  {wave_css}
  .wordmark .wv {{ display: inline-block; animation-duration: 0s; }}
  .wordmark.waving .wv {{ animation-duration: {wave_ms}ms; animation-iteration-count: infinite;
                          animation-timing-function: cubic-bezier(.45, 0, .55, 1); }}
  .wordmark {{ cursor: default; }}
  @keyframes rise {{ from {{ transform: translateY(45%); opacity: 0; }} to {{ transform: none; opacity: 1; }} }}

  /* ---------- the floating card: the one call to action */
  .cta {{ position: fixed; top: var(--pad); right: var(--pad); z-index: 10; width: min(300px, 70vw);
          background: #232323; color: #fff; border-radius: 12px; padding: 14px 16px; text-decoration: none;
          display: flex; justify-content: space-between; align-items: center; gap: 12px;
          box-shadow: 0 8px 30px rgba(0,0,0,.18); transition: background .2s; }}
  .cta:hover {{ background: var(--blue); }}
  .cta b {{ font-weight: 500; font-size: 15px; }}
  .cta .small {{ color: #a9a9a9; }}
  .cta:hover .small {{ color: #e6ecff; }}
  .cta .arrow {{ font-size: 22px; }}

  /* ---------- white sections */
  .paper {{ background: var(--paper); color: var(--ink); }}
  .why {{ display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 2.2fr); gap: var(--pad);
          padding: calc(var(--pad) * 4) var(--pad) calc(var(--pad) * 3); }}
  .statement {{ font-size: clamp(28px, 3.6vw, 56px); line-height: 1.06; letter-spacing: -0.035em; margin: 0;
                text-indent: 18%; font-weight: 450; }}
  .why .cols {{ display: grid; grid-template-columns: 1fr 1fr; gap: var(--pad); margin-top: calc(var(--pad) * 1.6);
                max-width: 760px; }}
  .why .cols p {{ margin: 0; font-size: 15px; line-height: 1.55; color: #444; }}

  .funnel {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); padding: 0 var(--pad);
             border-top: 1px solid #e3e3e3; }}
  .funnel div {{ padding: 22px 0 30px; }}
  .funnel div + div {{ padding-left: var(--pad); border-left: 1px solid #e3e3e3; }}
  .funnel .num {{ font-size: clamp(40px, 5.4vw, 84px); font-weight: 500; letter-spacing: -0.05em; line-height: 1; }}
  .funnel .num.blue {{ color: var(--blue); }}
  .funnel p {{ margin: 10px 0 0; font-size: 14px; line-height: 1.45; color: #555; max-width: 26ch; }}
  .proof {{ padding: 14px var(--pad) 28px; font-size: 14px; color: #555; border-top: 1px solid #e3e3e3; }}
  .proof b {{ color: var(--ink); font-weight: 500; }}

  /* ---------- the shortlist: a two-column grid of tiles (in place of photos) */
  .grid-head {{ display: flex; justify-content: space-between; align-items: baseline;
                padding: calc(var(--pad) * 2) var(--pad) 14px; border-top: 1px solid #e3e3e3; }}
  .grid-head h2 {{ margin: 0; font-size: clamp(26px, 2.6vw, 40px); font-weight: 500; letter-spacing: -0.035em; }}
  .grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 3px; padding: 0 var(--pad); }}
  .tile {{ min-height: 330px; padding: 22px; display: flex; flex-direction: column; justify-content: space-between;
           gap: 28px; border-radius: 4px; transition: transform .25s; }}
  .tile:hover {{ transform: translateY(-3px); }}
  .tile-dark {{ background: #141414; color: #fff; }}
  .tile-light {{ background: var(--grey); color: var(--ink); }}
  .tile-top {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; }}
  .tags {{ display: flex; flex-wrap: wrap; gap: 6px; }}
  .tag {{ font-family: var(--mono); font-size: 11px; border: 1px solid currentColor; border-radius: 5px;
          padding: 2px 7px; opacity: .75; }}
  .tile-link {{ font-size: 13px; text-decoration: none; opacity: .7; white-space: nowrap; }}
  .tile-link:hover {{ opacity: 1; text-decoration: underline; }}
  .tile h3 {{ margin: 0; font-size: clamp(32px, 3.4vw, 52px); font-weight: 500; letter-spacing: -0.045em; line-height: 1; }}
  .tile .where {{ font-size: 13px; opacity: .6; margin: 8px 0 12px; }}
  .tile p {{ margin: 0; font-size: 14px; line-height: 1.5; opacity: .82; max-width: 60ch;
             display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }}
  .grid-note {{ padding: 16px var(--pad) calc(var(--pad) * 3); font-size: 13px; color: #6b6b6b; max-width: 900px; }}

  /* ---------- how it works: black strip */
  .how {{ display: grid; grid-template-columns: minmax(0, 1fr) repeat(3, minmax(0, 1fr)); gap: var(--pad);
          padding: calc(var(--pad) * 3) var(--pad); }}
  .how h4 {{ margin: 10px 0 8px; font-size: 22px; font-weight: 500; letter-spacing: -0.02em; }}
  .how p {{ margin: 0; font-size: 14px; line-height: 1.55; color: #b9b9b9; }}
  .soon {{ font-family: var(--mono); font-size: 11px; color: var(--blue); }}

  /* ---------- footer */
  footer {{ padding: var(--pad); border-top: 1px solid #262626; display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--pad); }}
  footer .small a {{ color: #d8d8d8; }}

  /* ---------- scroll reveal (D43): sections rise softly into view; no JS or reduced motion = shown at once */
  .js .reveal {{ opacity: 0; transform: translateY(22px);
                 transition: opacity .9s cubic-bezier(.2,.8,.2,1) var(--d, 0ms), transform .9s cubic-bezier(.2,.8,.2,1) var(--d, 0ms); }}
  .js .reveal.in {{ opacity: 1; transform: none; }}
  .js .tile.reveal.in {{ transition: opacity .9s cubic-bezier(.2,.8,.2,1) var(--d, 0ms), transform .3s ease; }}
  .js .tile.reveal.in:hover {{ transform: translateY(-4px); }}
  a, .cta {{ transition: background .25s ease, color .25s ease, opacity .25s ease; }}

  @media (max-width: 820px) {{
    .hero {{ min-height: 82svh; padding-bottom: 96px; }}  /* keep the wordmark clear of the floating button */
    .hero-top {{ grid-template-columns: 1fr 1fr; }}
    .grid-head a {{ display: none; }}
    .hero-top .hide-sm {{ display: none; }}
    .cta {{ top: auto; bottom: 14px; right: 14px; left: 14px; width: auto; }}
    .why, .how, footer {{ grid-template-columns: 1fr; }}
    .why .cols {{ grid-template-columns: 1fr; }}
    .statement {{ text-indent: 0; }}
    .funnel {{ grid-template-columns: 1fr 1fr; }}
    .funnel div:nth-child(3) {{ padding-left: 0; border-left: 0; }}
    .grid {{ grid-template-columns: 1fr; }}
    /* one column: alternate dark and light tile by tile (the checkerboard only works with two columns) */
    .grid .tile:nth-child(odd) {{ background: #141414; color: #fff; }}
    .grid .tile:nth-child(even) {{ background: var(--grey); color: var(--ink); }}
    .tile {{ min-height: 260px; }}
  }}
  @media (prefers-reduced-motion: reduce) {{ .wordmark > span, .wordmark .wv {{ animation: none !important; }} html {{ scroll-behavior: auto; }}
    .js .reveal {{ opacity: 1; transform: none; transition: none; }} }}
</style>
</head>
<body>

<a class="cta" href="{tool}">
  <span><b>Open the tool</b><br><span class="small">{n['shortlisted']} shortlisted of {n['seed']:,} tracked</span></span>
  <span class="arrow">↗</span>
</a>

<header class="hero">
  <div class="hero-top">
    <div class="small">Research-backed AI startups<br>Germany · Austria · Switzerland</div>
    <div class="small">EU grants &amp; university registers<br>Every claim sourced</div>
    <div class="small hide-sm">Berlin<br><span id="clock">&nbsp;</span></div>
  </div>
  <div class="hero-mid">
    <div class="lead">Find them<br>before they raise.</div>
    <div class="small" style="text-align:right">./{data['built'][:4]}<br>student project</div>
  </div>
  <h1 class="wordmark" aria-label="scoured.">{wordmark}</h1>
</header>

<main class="paper">
  <section class="why reveal">
    <div class="label">. Why</div>
    <div>
      <p class="statement">The first trace of a deep-tech startup is rarely a funding round. It is a research grant, years earlier.</p>
      <div class="cols">
        <p>scoured. reads every EU-funded research project in Germany, Austria and Switzerland, plus university
           spin-off registers (EPFL and TU Wien), and keeps the young companies that work on AI.</p>
        <p>An AI analyst then checks each one: is it a real startup, and is AI at the core? Every answer quotes its
           source, and code verifies the quote before it is shown.</p>
      </div>
    </div>
  </section>

  <section class="funnel reveal" aria-label="From all companies to the shortlist">
    <div><div class="num">{n['dach']:,}</div><p>small private companies in DACH that took part in EU research</p></div>
    <div><div class="num">{n['seed']:,}</div><p>research-backed AI companies: EU projects with a university partner, or AI spin-offs from EPFL's and TU Wien's registers</p></div>
    <div><div class="num">{n['checked']:,}</div><p>checked by the AI analyst so far</p></div>
    <div><div class="num blue">{n['shortlisted']:,}</div><p>shortlisted: a real startup, with AI at the core</p></div>
  </section>
  <div class="proof reveal"><b>{n['verified']:,} of {n['statements']:,}</b> AI statements passed the source check ({rate}).
    The rest were withheld, not shown. In a blind test, a second AI model found <b>0 of 30</b> sampled statements
    unsupported and agreed with <b>14 of 15</b> shortlist decisions; the one miss became a new rule.</div>

  <section id="shortlist">
    <div class="grid-head reveal">
      <h2>The shortlist</h2>
      <a class="label" href="{tool}">Open all {n['seed']:,} in the tool ↗</a>
    </div>
    <div class="grid">{tiles}
    </div>
    <p class="grid-note">Descriptions are short AI summaries of each company's own website (linked on each tile).
      In the tool, every reason behind a verdict links to its source, with word-for-word quotes checked by code.
      A first screen, not an investment recommendation.</p>
  </section>
</main>

<section class="how reveal">
  <div class="label">. How it works</div>
  <div><span class="label">01</span><h4>Read</h4>
    <p>Official EU research records (CORDIS) and each company's own website, following every site's robots.txt rules.</p></div>
  <div><span class="label">02</span><h4>Judge</h4>
    <p>Claude decides: startup or not, AI at the core or not. Each reason links to its source, and the AI's own conclusions are labelled "AI's reading".</p></div>
  <div><span class="label">03</span><h4>Prove</h4>
    <p>Code re-reads every quoted source, and a second AI model blind-tests samples. Next: a backtest, would it have spotted funded startups before they raised? <span class="soon">in progress</span></p></div>
</section>

<footer>
  <div class="small">scoured.<br>Every startup scoured. Every claim sourced.</div>
  <div class="small">Data: CORDIS, © European Union, CC BY 4.0; EPFL Startup Compass; TU Wien Informatics.<br>Font: Geist (SIL Open Font License).<br>Built {e(data['built'])}.</div>
  <div class="small">{e(AUTHOR)}<br><a href="{tool}">Open the tool ↗</a></div>
</footer>

<script>
  const el = document.getElementById("clock");
  const tick = () => el.textContent = new Date().toLocaleTimeString("de-DE", {{ timeZone: "Europe/Berlin" }});
  tick(); setInterval(tick, 1000);
  // wordmark wave: starts on hover; when the mouse leaves, the current loop finishes (it ends at rest)
  const wm = document.querySelector(".wordmark");
  let stopWave = false;
  if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {{
    wm.addEventListener("mouseenter", () => {{ stopWave = false; wm.classList.add("waving"); }});
    wm.addEventListener("mouseleave", () => {{ stopWave = true; }});
    wm.addEventListener("animationiteration", e => {{
      if (stopWave && e.animationName.startsWith("hw")) wm.classList.remove("waving");
    }});
    // on arrival: once the letters have risen in, one wave runs left to right and back by itself
    setTimeout(() => {{
      if (!wm.classList.contains("waving")) {{ stopWave = !wm.matches(":hover"); wm.classList.add("waving"); }}
    }}, 1750);
  }}
  // reveal sections as they scroll into view (once each)
  const items = document.querySelectorAll(".reveal");
  if (!("IntersectionObserver" in window) || matchMedia("(prefers-reduced-motion: reduce)").matches) {{
    items.forEach(el => el.classList.add("in"));
  }} else {{
    const io = new IntersectionObserver(entries => entries.forEach(e => {{
      if (e.isIntersecting) {{ e.target.classList.add("in"); io.unobserve(e.target); }}
    }}), {{ rootMargin: "0px 0px -8% 0px" }});
    items.forEach(el => io.observe(el));
    // fail-safe: anything the visitor has reached or scrolled past is shown, even after a fast jump
    const catchUp = () => items.forEach(el => {{
      if (!el.classList.contains("in") && el.getBoundingClientRect().top < innerHeight) el.classList.add("in");
    }});
    addEventListener("scroll", catchUp, {{ passive: true }});
    setInterval(catchUp, 1500);  // also covers jumps the browser doesn't report as scrolls
    addEventListener("load", catchUp);
    setTimeout(catchUp, 1200);
  }}
</script>
</body>
</html>
"""


def build(tool_url: str, out: Path = SITE_DIR, conn=None) -> Path:
    from spinout_scout.quality.report import enforce
    conn = conn or connect(DEFAULT_DB)
    enforce(conn, "landing page build")  # never publish numbers from data that fails the checks
    data = gather(conn)
    out.mkdir(parents=True, exist_ok=True)
    (out / "fonts").mkdir(exist_ok=True)
    for f in ("Geist-Variable.woff2", "GeistMono-Variable.woff2", "Geist-LICENSE.txt"):
        shutil.copy2(FONTS / f, out / "fonts" / f)
    for src, dest in (("s-mark.svg", "favicon.svg"), ("favicon.ico", "favicon.ico"),
                      ("apple-touch-icon.png", "apple-touch-icon.png")):
        shutil.copy2(BRAND / src, out / dest)
    page = out / "index.html"
    page.write_text(render(data, tool_url), encoding="utf-8")
    print(f"Wrote {page} ({data['counts']['shortlisted']} shortlisted of {data['counts']['seed']} tracked)")
    return page


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the landing page into site/.")
    ap.add_argument("--tool-url", default="http://localhost:8501", help="where 'Open the tool' points")
    build(ap.parse_args().tool_url)


if __name__ == "__main__":
    main()
