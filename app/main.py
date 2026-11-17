"""Spin-out Scout: Streamlit web app (futuristic colour-block design, light or dark theme).

Run from the project folder:
    .venv\\Scripts\\python.exe -m streamlit run app/main.py

Layout: a top bar, a big headline with three colour-block stat tiles, a filter row, company
cards on the left, and the selected company's profile on the right. The profile reads like a
short memo whose sentences carry numbered footnotes, each pointing to a stored evidence row.
Fonts: Geist and Geist Mono, self-hosted in app/static/fonts (SIL Open Font License).
"""
import html
import json
import sqlite3
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # lets this file import the spinout_scout package

from spinout_scout.db import DEFAULT_DB  # noqa: E402
from spinout_scout.present import COUNTRY_NAMES, fmt_eur, memo_lede, pretty_fact, pretty_name  # noqa: E402
from ui import apply_theme, esc, topbar  # noqa: E402  (app/ui.py: shared look)

PAGE_SIZE = 20
NOTES_SHOWN = 5  # sources shown per section before "Show more"
CLAIM_ORDER = {"eic_accelerator": 0, "eu_grant": 1, "university_partner": 2}
CLAIM_HEADINGS = {"eic_accelerator": "EIC Accelerator", "eu_grant": "EU research grants",
                  "university_partner": "University partners"}

st.set_page_config(page_title="Spin-out Scout", page_icon="🔭", layout="wide")

# ---------------------------------------------------------------- styling
theme = apply_theme()


# ---------------------------------------------------------------- data
@st.cache_data(ttl=30)  # short cache: new startup-check results show up within half a minute
def load_companies(db_path: str) -> pd.DataFrame:
    with sqlite3.connect(db_path) as conn:
        df = pd.read_sql_query("""
            SELECT o.org_id, o.name, o.city, o.country, o.website,
                   c.university_linked, c.recent, c.ai_tagged, c.eic_accelerator,
                   c.n_projects, c.total_ec_contribution,
                   (SELECT COUNT(*) FROM evidence e WHERE e.org_id = o.org_id
                      AND e.claim_type = 'university_partner') AS n_unis,
                   sc.is_startup, sc.ai_core, sc.one_line, sc.result_json, sc.model AS check_model,
                   sc.checked_at
            FROM candidates c JOIN organisations o USING (org_id)
            LEFT JOIN startup_checks sc ON sc.org_id = o.org_id AND sc.checked_at =
                 (SELECT MAX(checked_at) FROM startup_checks s2 WHERE s2.org_id = o.org_id)
        """, conn)
    df["checked"] = df["is_startup"].notna()
    df["passes"] = (df["is_startup"] == "yes") & (df["ai_core"] == "yes")
    df["display_name"] = df["name"].map(pretty_name)
    df["display_city"] = df["city"].map(pretty_name)
    return df


@st.cache_data
def load_evidence(db_path: str, org_id: str) -> list[dict]:
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        rows = [dict(r) for r in conn.execute(
            "SELECT claim_type, value, source_name, source_url, retrieved_at FROM evidence WHERE org_id = ?",
            (org_id,))]
    rows.sort(key=lambda r: (CLAIM_ORDER.get(r["claim_type"], 9), r["value"]))
    for i, r in enumerate(rows, start=1):
        r["n"] = i  # footnote number
    return rows


VERDICT_WORDS = {"yes": "Yes", "no": "No", "unclear": "Unclear"}


def source_chips(ids: list[str], source_map: dict) -> str:
    """'W1' -> a small link chip to the web page; 'E3' -> a chip to the CORDIS project page."""
    chips = []
    for sid in ids:
        src = source_map.get(sid)
        if not src:
            continue
        # plain labels (the footnote numbers further down use a different numbering) plus the source tier:
        # T1 official records, T2 the company's own site (docs/backtest-and-quality-plan.md §2.2)
        label, tier = {"web_home": ("homepage", 2), "web_about": ("about page", 2)}.get(src.get("kind"), ("CORDIS", 1))
        chips.append(f"<a class='src' href='{esc(src['url'])}' target='_blank' "
                     f"title='Source tier {tier}'><b>T{tier}</b> {label} ↗</a>")
    return " ".join(chips)


BASIS_LABELS = {"stated": ("stated", "basis-stated", "The source says this directly"),
                "inferred": ("inferred", "basis-inferred", "Claude's judgement from the sources"),
                "unrated": ("", "", "")}


def render_reason(r: dict, source_map: dict) -> str:
    quote = f"<div class='quote'>“{esc(r['quote'])}”</div>" if r.get("quote") else ""
    word, cls, tip = BASIS_LABELS.get(r.get("basis", "unrated"), BASIS_LABELS["unrated"])
    basis = f"<span class='basis {cls}' title='{tip}'>{word}</span> " if word else ""
    return f"<li>{basis}{esc(r['text'])} {source_chips(r['sources'], source_map)}{quote}</li>"


def render_check(res: dict, model: str, checked_at: str) -> str:
    """The AI startup check block of the profile: verdicts, what they do, and cited reasons."""
    smap = res.get("source_map", {})
    v_class = {"yes": "v-yes", "no": "v-no", "unclear": "v-unclear"}
    verdicts = (f"<span class='verdict {v_class[res['is_startup']]}'>Startup: {VERDICT_WORDS[res['is_startup']]}</span>"
                f"<span class='verdict {v_class[res['ai_core']]}'>AI at the core: {VERDICT_WORDS[res['ai_core']]}</span>")
    facts = []
    if res.get("founded_year", "unknown") not in ("unknown", ""):
        q = f" <span class='quote-inline'>“{esc(res.get('founded_quote', ''))}”</span>" if res.get("founded_quote") else ""
        facts.append(f"Founded {esc(res['founded_year'])} {source_chips(res['founded_sources'], smap)}{q}")
    if res.get("spinout_of"):
        q = f" <span class='quote-inline'>“{esc(res.get('spinout_quote', ''))}”</span>" if res.get("spinout_quote") else ""
        facts.append(f"Spin-out of {esc(res['spinout_of'])} {source_chips(res['spinout_sources'], smap)}{q}")
    facts_html = "".join(f"<div class='check-fact'>{f}</div>" for f in facts)
    startup = "".join(render_reason(r, smap) for r in res["startup_reasons"])
    ai = "".join(render_reason(r, smap) for r in res["ai_reasons"])
    v = res.get("verification", {})
    shown = v.get("verified", 1 + len(res["startup_reasons"]) + len(res["ai_reasons"]))
    integrity = f"{shown} statements shown, each checked against its source."
    if v.get("quarantined"):
        integrity += (f" {v['quarantined']} more failed verification and were withheld (quarantined)"
                      + (", from an answer made before founding years needed a quote" if v.get("rules", 2) < 2 else "")
                      + ".")
    what = res.get("what_they_do")
    what_html = (f"<div class='check-what'>{esc(what['text'])} {source_chips(what['sources'], smap)}</div>"
                 if what else "<div class='check-what'>Summary withheld: it failed verification.</div>")
    return (f"<div class='check'><div class='notes-h' style='margin-top:0'>// AI startup check</div>"
            f"<div>{verdicts}<span class='basis basis-inferred' title='The verdicts are judgements, not stated "
            f"facts'>AI judgement</span></div>"
            f"{what_html}{facts_html}"
            f"<div class='check-h'>Why startup: {VERDICT_WORDS[res['is_startup']].lower()}</div><ul class='reasons'>{startup}</ul>"
            f"<div class='check-h'>Why AI at the core: {VERDICT_WORDS[res['ai_core']].lower()}</div><ul class='reasons'>{ai}</ul>"
            f"<div class='check-foot'>{integrity} Judged by Claude ({esc(model)}) on {esc(str(checked_at)[:10])}. "
            f"A first screen, not a verdict: open the sources before relying on it.</div></div>")


if not DEFAULT_DB.exists():
    st.error("No database yet. Build it first:\n\n`.venv\\Scripts\\python.exe -m spinout_scout.ingest.cordis`")
    st.stop()

companies = load_companies(str(DEFAULT_DB))

# ---------------------------------------------------------------- top bar + hero
topbar("explore")

st.markdown("""
<div class="eyebrow">// DACH · research-backed AI</div>
<div class="hero">AI startups with real research behind them</div>
<div class="sub">Companies in Germany, Austria and Switzerland building AI in EU-funded research with
universities. Every statement cites its source.</div>
""", unsafe_allow_html=True)

seed = companies[(companies["university_linked"] == 1) & (companies["recent"] == 1) & (companies["ai_tagged"] == 1)]
st.markdown(f"""
<div class="tiles">
  <div class="tile tile-blue"><div class="num">{len(seed)}</div><div class="lab">AI candidates in the seed list</div></div>
  <div class="tile tile-black"><div class="num">{int(seed['eic_accelerator'].sum())}</div>
       <div class="lab">EIC Accelerator winners</div></div>
  <div class="tile tile-grey"><div class="num">{int(seed['checked'].sum())}</div>
       <div class="lab">Checked by AI · {int(seed['passes'].sum())} are startups with AI at the core</div></div>
</div>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------- filters
f1, f3, f4 = st.columns([2.4, 1.6, 1.4], vertical_alignment="center")
with f1:
    search = st.text_input("Search", placeholder="Search company name", label_visibility="collapsed")
with f3:
    sort_by = st.selectbox("Sort", ["Most EU funding", "Most EU projects", "Name A–Z"],
                           label_visibility="collapsed")
with f4:
    eic_only = st.toggle("EIC winners only")
f2, f6, f5 = st.columns([1.6, 1.7, 1.6], vertical_alignment="center")
with f2:
    countries = st.pills("Country", ["DE", "AT", "CH"], selection_mode="multi", default=["DE", "AT", "CH"],
                         format_func=lambda c: COUNTRY_NAMES[c], label_visibility="collapsed")
with f6:
    verdict = st.pills("AI check", ["Checked", "Startup + AI core"], selection_mode="single",
                       label_visibility="collapsed")
with f5, st.expander("Seed-list rules"):
    seed_only = st.toggle("University-linked and active since 2021", value=True)
    ai_only = st.toggle("AI-tagged research topics", value=True,
                        help="At least one EU project whose research topics mention AI or machine learning. "
                             "A rough tag: the startup check (coming next) will confirm AI is core.")

view = companies[companies["country"].isin(countries or [])]
if seed_only:
    view = view[(view["university_linked"] == 1) & (view["recent"] == 1)]
if ai_only:
    view = view[view["ai_tagged"] == 1]
if eic_only:
    view = view[view["eic_accelerator"] == 1]
if verdict == "Checked":
    view = view[view["checked"]]
elif verdict == "Startup + AI core":
    view = view[view["passes"]]
if search:
    view = view[view["display_name"].str.contains(search, case=False, na=False)]
view = {"Most EU funding": view.sort_values("total_ec_contribution", ascending=False),
        "Most EU projects": view.sort_values(["n_projects", "total_ec_contribution"], ascending=False),
        "Name A–Z": view.sort_values("display_name")}[sort_by]

st.markdown(f"<div class='stats'>SHOWING <b>{len(view)}</b> COMPANIES · SORTED BY {sort_by.upper()}</div>",
            unsafe_allow_html=True)

if view.empty:
    st.info("No companies match these filters. Try removing one.")
    st.stop()

# keep a valid selection
if st.session_state.get("selected") not in set(view["org_id"]):
    st.session_state["selected"] = view.iloc[0]["org_id"]
st.session_state.setdefault("limit", PAGE_SIZE)

left, right = st.columns([1, 1.5], gap="large")

# ---------------------------------------------------------------- company cards
with left, st.container(key="cardlist"):
    for _, c in view.head(st.session_state["limit"]).iterrows():
        selected = c["org_id"] == st.session_state["selected"]
        with st.container(key=f"card-{'sel-' if selected else ''}{c['org_id']}"):
            if st.button(c["display_name"], key=f"open-{c['org_id']}"):
                st.session_state["selected"] = c["org_id"]
                st.rerun()
            tag = "<span class='tag tag-eic'>EIC</span>" if c["eic_accelerator"] else ""
            if c["checked"]:
                tag += ("<span class='tag tag-ai'>Startup · AI</span>" if c["passes"] else
                        "<span class='tag tag-no'>Not a match</span>" if "no" in (c["is_startup"], c["ai_core"])
                        else "<span class='tag tag-unclear'>Unclear</span>")
            st.markdown(
                f"<div class='card-meta'>{esc(c['display_city'])}, {esc(c['country'])} · "
                f"{fmt_eur(c['total_ec_contribution'])} EU funding{tag}</div>",
                unsafe_allow_html=True)
    if len(view) > st.session_state["limit"]:
        if st.button(f"Show more ({len(view) - st.session_state['limit']} left)"):
            st.session_state["limit"] += PAGE_SIZE
            st.rerun()

# ---------------------------------------------------------------- profile memo
with right:
    c = view[view["org_id"] == st.session_state["selected"]].iloc[0]
    facts = load_evidence(str(DEFAULT_DB), c["org_id"])
    with st.container(key="profile"):
        place = f"{esc(c['display_city'])}, {COUNTRY_NAMES.get(c['country'], c['country'])}"
        if c["website"]:
            place += f" · <a href='{esc(c['website'])}' target='_blank'>{esc(c['website'])} ↗</a>"
        tags = ("<span class='tag tag-ai'>AI-tagged</span>" if c["ai_tagged"] else "") + \
               ("<span class='tag tag-eic'>EIC Accelerator</span>" if c["eic_accelerator"] else "")
        lede = " ".join(f"{esc(s)}<sup>{n}</sup>" for s, n in memo_lede(c["display_name"], facts))
        check_html = (render_check(json.loads(c["result_json"]), c["check_model"], c["checked_at"])
                      if c["checked"] else
                      "<div class='p-status'><b>AI startup check: not run yet.</b> This profile shows EU-grant facts "
                      "only. Whether it is a venture-style startup with AI at its core has not been judged.</div>")
        st.markdown(
            f"<div class='p-kicker'>Company profile{tags}</div>"
            f"<div class='p-name'>{esc(c['display_name'])}</div>"
            f"<div class='p-place'>{place}</div>"
            f"<div class='p-lede'>{lede}</div>" + check_html,
            unsafe_allow_html=True)

        notes = ""
        for claim_type, heading in CLAIM_HEADINGS.items():
            group = [f for f in facts if f["claim_type"] == claim_type]
            if not group:
                continue
            def item(f):
                return (f"<li><span class='n'>{f['n']:02d}</span>{esc(pretty_fact(f['value']))} "
                        f"<a href='{esc(f['source_url'])}' target='_blank'>{esc(f['source_name'])} ↗</a></li>")
            shown, rest = group[:NOTES_SHOWN], group[NOTES_SHOWN:]
            notes += f"<div class='notes-h'>// {heading} ({len(group)})</div>"
            notes += "<ol class='notes'>" + "".join(item(f) for f in shown) + "</ol>"
            if rest:  # long lists fold away so the profile stays readable
                notes += (f"<details class='more'><summary>+ Show {len(rest)} more</summary>"
                          "<ol class='notes'>" + "".join(item(f) for f in rest) + "</ol></details>")
        if facts:
            st.markdown(notes + f"<div class='footer'>Sources retrieved {esc(facts[0]['retrieved_at'])}</div>",
                        unsafe_allow_html=True)

reports = sorted((ROOT / "reports").glob("data_quality_*.md"))
if reports:
    first = reports[-1].read_text(encoding="utf-8").splitlines()[2] if reports[-1].stat().st_size else ""
    verdict = "PASS" if "Overall: PASS" in first else "FAIL" if "FAIL" in first else "unknown"
    st.markdown(f"<div class='footer'>Data quality: <b>{verdict}</b> · latest automated report "
                f"{esc(reports[-1].stem.removeprefix('data_quality_'))} (reports/{esc(reports[-1].name)})</div>",
                unsafe_allow_html=True)
st.markdown("<div class='footer'>Source: CORDIS, © European Union, CC BY 4.0 (cordis.europa.eu). "
            "Filtered, merged and annotated by Spin-out Scout. Company-level data only. "
            "Type: Geist by Vercel, SIL Open Font License.</div>",
            unsafe_allow_html=True)
