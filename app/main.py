"""Spin-out Scout: Streamlit web app (futuristic light, colour-block design).

Run from the project folder:
    .venv\\Scripts\\python.exe -m streamlit run app/main.py

Layout: a top bar, a big headline with three colour-block stat tiles, a filter row, company
cards on the left, and the selected company's profile on the right. The profile reads like a
short memo whose sentences carry numbered footnotes, each pointing to a stored evidence row.
Fonts: Geist and Geist Mono, self-hosted in app/static/fonts (SIL Open Font License).
"""
import html
import sqlite3
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # lets this file import the spinout_scout package

from spinout_scout.db import DEFAULT_DB  # noqa: E402
from spinout_scout.present import COUNTRY_NAMES, fmt_eur, memo_lede, pretty_fact, pretty_name  # noqa: E402

PAGE_SIZE = 20
NOTES_SHOWN = 5  # sources shown per section before "Show more"
CLAIM_ORDER = {"eic_accelerator": 0, "eu_grant": 1, "university_partner": 2}
CLAIM_HEADINGS = {"eic_accelerator": "EIC Accelerator", "eu_grant": "EU research grants",
                  "university_partner": "University partners"}

st.set_page_config(page_title="Spin-out Scout", page_icon="🔭", layout="wide")

# ---------------------------------------------------------------- styling
BLUE, INK, PANEL, LINE, MUTED, SOFT = "#2E6BFF", "#0B0B0C", "#F4F4F2", "#E4E4E0", "#6E6E74", "#3A3A3F"
SANS = "'Geist', 'Segoe UI', Arial, sans-serif"
MONO = "'Geist Mono', Consolas, monospace"
st.markdown(f"""
<style>
  @font-face {{ font-family: 'Geist'; src: url('/app/static/fonts/Geist-Variable.woff2') format('woff2');
               font-weight: 100 900; font-display: swap; }}
  @font-face {{ font-family: 'Geist Mono'; src: url('/app/static/fonts/GeistMono-Variable.woff2') format('woff2');
               font-weight: 100 900; font-display: swap; }}
  html, body, [class*="css"], .stApp, button, input, textarea {{ font-family: {SANS}; }}
  .stApp {{ background-color: #fff;
            background-image: radial-gradient(#ECECE8 1px, transparent 1px); background-size: 28px 28px; }}
  header[data-testid="stHeader"] {{ background: transparent; }}
  .block-container {{ padding-top: 1.6rem; padding-bottom: 4rem; max-width: 1200px; }}

  /* top bar: a solid black block */
  .topbar {{ display: flex; justify-content: space-between; align-items: center; background: {INK};
             border-radius: 14px; padding: 0.8rem 0.8rem 0.8rem 1.2rem; }}
  .brand {{ display: flex; align-items: center; gap: 0.65rem; font-size: 1.25rem; font-weight: 500;
            letter-spacing: -0.03em; color: #fff; }}
  .brand-mark {{ width: 22px; height: 22px; border-radius: 6px; background: {BLUE};
                 box-shadow: inset -7px -7px 0 0 {INK}; }}
  .topbar-tag {{ font-family: {MONO}; font-size: 0.74rem; color: #9A9AA0; letter-spacing: 0.05em; }}
  .topbar-cta {{ background: {BLUE}; color: #fff; border-radius: 9px; padding: 0.5rem 1rem;
                 font-weight: 500; font-size: 0.9rem; margin-left: 1rem; }}

  /* hero */
  .eyebrow {{ font-family: {MONO}; font-size: 0.78rem; letter-spacing: 0.12em; text-transform: uppercase;
              color: {BLUE}; margin: 4rem 0 1rem 0; }}
  .hero {{ font-size: clamp(2.6rem, 5.2vw, 4.6rem); line-height: 1; font-weight: 500;
           letter-spacing: -0.045em; color: {INK}; margin: 0; max-width: 15ch; }}
  .sub {{ font-size: 1.2rem; line-height: 1.55; color: {SOFT}; letter-spacing: -0.015em; max-width: 38rem;
          margin: 1.4rem 0 2.6rem 0; }}
  .tiles {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; margin-bottom: 3.2rem; }}
  .tile {{ border-radius: 16px; padding: 1.4rem 1.5rem 1.3rem 1.5rem; min-height: 150px; display: flex;
           flex-direction: column; justify-content: space-between; }}
  .tile .num {{ font-family: {MONO}; font-size: clamp(2.2rem, 4vw, 3.3rem); line-height: 1; letter-spacing: -0.04em; }}
  .tile .lab {{ font-size: 0.95rem; letter-spacing: -0.01em; line-height: 1.4; }}
  .tile-blue {{ background: {BLUE}; color: #fff; }}
  .tile-black {{ background: {INK}; color: #fff; }}
  .tile-grey {{ background: {PANEL}; color: {INK}; }}
  .tile-grey .lab {{ color: {MUTED}; }}

  /* filters */
  [data-testid="stTextInput"] input {{ background: #fff; border-radius: 10px; }}
  [data-testid="stExpander"] details {{ background: #fff; border: 1px solid {LINE}; border-radius: 12px; }}
  .stats {{ font-family: {MONO}; font-size: 0.78rem; color: {MUTED}; letter-spacing: 0.03em;
            margin: 1.2rem 0 1.6rem 0; padding-bottom: 1rem; border-bottom: 1px solid {LINE}; }}
  .stats b {{ color: {INK}; font-weight: 500; }}

  /* company cards (left column) */
  [class*="st-key-cardlist"] {{ gap: 12px; }}
  [class*="st-key-card-"] {{ background: #fff; border: 1px solid {LINE}; border-radius: 14px;
      padding: 1rem 1.2rem 1.05rem 1.2rem; gap: 0.35rem;
      height: auto !important; min-height: 0 !important; flex: 0 0 auto !important; }}
  [class*="st-key-card-"]:hover {{ border-color: #C9C9C4; }}
  [class*="st-key-card-sel-"] {{ background: {BLUE}; border-color: {BLUE}; }}
  [class*="st-key-card-"] [data-testid="stElementContainer"],
  [class*="st-key-card-"] [data-testid="stMarkdown"],
  [class*="st-key-card-"] [data-testid="stMarkdown"] > div {{ height: auto !important; margin: 0 !important; }}
  [class*="st-key-card-"] [data-testid="stMarkdownContainer"],
  [class*="st-key-profile"] [data-testid="stMarkdown"] {{ margin-bottom: 0 !important; }}
  [class*="st-key-card-"] button {{ border: none; background: transparent; padding: 0; min-height: 0;
      color: {INK}; justify-content: flex-start; }}
  [class*="st-key-card-"] button, [class*="st-key-card-"] button div,
  [class*="st-key-card-"] button p {{ white-space: normal; text-align: left; width: 100%;
      font-size: 1.1rem; font-weight: 500; letter-spacing: -0.02em; line-height: 1.3; }}
  [class*="st-key-card-"] button:hover, [class*="st-key-card-"] button:focus {{ background: transparent; color: {BLUE}; }}
  [class*="st-key-card-sel-"] button, [class*="st-key-card-sel-"] button p,
  [class*="st-key-card-sel-"] button:hover {{ color: #fff; }}
  .card-meta {{ font-family: {MONO}; font-size: 0.76rem; color: {MUTED}; letter-spacing: 0.01em; line-height: 1.7; }}
  [class*="st-key-card-sel-"] .card-meta {{ color: #DCE6FF; }}
  .tag {{ display: inline-block; font-family: {MONO}; font-size: 0.66rem; letter-spacing: 0.06em;
          text-transform: uppercase; padding: 0 0.45rem; border-radius: 5px; margin-left: 0.45rem; line-height: 1.7; }}
  .tag-eic {{ background: {INK}; color: #fff; }}
  .tag-ai {{ background: {BLUE}; color: #fff; }}
  [class*="st-key-card-sel-"] .tag-eic {{ background: #fff; color: {INK}; }}

  /* profile (right column): a light grey block */
  [class*="st-key-profile"] {{ background: {PANEL}; border-radius: 18px;
      padding: 2.2rem 2.4rem 1.8rem 2.4rem; position: sticky; top: 1rem; }}
  .p-kicker {{ font-family: {MONO}; font-size: 0.72rem; letter-spacing: 0.12em; text-transform: uppercase;
               color: {MUTED}; }}
  .p-name {{ font-size: 2.4rem; line-height: 1.04; font-weight: 500; letter-spacing: -0.045em; color: {INK};
             margin: 0.7rem 0 0.5rem 0; }}
  .p-place {{ font-family: {MONO}; font-size: 0.78rem; color: {MUTED}; margin-bottom: 1.6rem; }}
  .p-place a {{ color: {BLUE}; text-decoration: none; }}
  .p-lede {{ font-size: 1.14rem; line-height: 1.7; color: {INK}; letter-spacing: -0.015em; }}
  .p-lede sup, .notes sup {{ font-family: {MONO}; color: {BLUE}; font-size: 0.62em; margin-left: 2px;
                             white-space: nowrap; }}
  .p-status {{ font-size: 0.86rem; line-height: 1.5; color: {SOFT}; background: #fff; border-radius: 12px;
               padding: 0.8rem 1rem; margin: 1.6rem 0 0.6rem 0; }}
  .p-status b {{ color: {INK}; font-weight: 500; }}
  .notes-h {{ font-family: {MONO}; font-size: 0.7rem; letter-spacing: 0.12em; text-transform: uppercase;
              color: {BLUE}; margin: 2rem 0 0.6rem 0; }}
  .notes {{ list-style: none; padding: 0; margin: 0; font-size: 0.88rem; line-height: 1.5; color: {SOFT}; }}
  .notes li {{ padding: 0.6rem 0; border-bottom: 1px solid {LINE}; }}
  .notes .n {{ display: inline-block; min-width: 2.2rem; font-family: {MONO}; color: {MUTED}; }}
  .notes a {{ font-family: {MONO}; font-size: 0.74rem; color: {BLUE}; text-decoration: none; white-space: nowrap; }}
  .notes a:hover {{ text-decoration: underline; }}
  details.more summary {{ font-family: {MONO}; font-size: 0.74rem; color: {MUTED}; cursor: pointer;
                          padding: 0.6rem 0; list-style: none; }}
  details.more summary:hover {{ color: {BLUE}; }}
  .footer {{ font-family: {MONO}; font-size: 0.72rem; color: #9A9AA0; margin-top: 2.4rem; }}
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------- data
@st.cache_data
def load_companies(db_path: str) -> pd.DataFrame:
    with sqlite3.connect(db_path) as conn:
        df = pd.read_sql_query("""
            SELECT o.org_id, o.name, o.city, o.country, o.website,
                   c.university_linked, c.recent, c.ai_tagged, c.eic_accelerator,
                   c.n_projects, c.total_ec_contribution,
                   (SELECT COUNT(*) FROM evidence e WHERE e.org_id = o.org_id
                      AND e.claim_type = 'university_partner') AS n_unis
            FROM candidates c JOIN organisations o USING (org_id)
        """, conn)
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


def esc(text) -> str:
    """Escape text from the data before putting it into HTML (the data comes from outside)."""
    return html.escape(str(text or ""))


if not DEFAULT_DB.exists():
    st.error("No database yet. Build it first:\n\n`.venv\\Scripts\\python.exe -m spinout_scout.ingest.cordis`")
    st.stop()

companies = load_companies(str(DEFAULT_DB))

# ---------------------------------------------------------------- top bar + hero
st.markdown("""
<div class="topbar">
  <div class="brand"><div class="brand-mark"></div>Spin-out Scout</div>
  <div><span class="topbar-tag">DATA · CORDIS · EU OPEN DATA</span><span class="topbar-cta">Thesis search · soon</span></div>
</div>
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
  <div class="tile tile-grey"><div class="num">0</div><div class="lab">Checked by the AI startup check · next</div></div>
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
f2, f5 = st.columns([1.6, 2], vertical_alignment="center")
with f2:
    countries = st.pills("Country", ["DE", "AT", "CH"], selection_mode="multi", default=["DE", "AT", "CH"],
                         format_func=lambda c: COUNTRY_NAMES[c], label_visibility="collapsed")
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
        st.markdown(
            f"<div class='p-kicker'>Company profile{tags}</div>"
            f"<div class='p-name'>{esc(c['display_name'])}</div>"
            f"<div class='p-place'>{place}</div>"
            f"<div class='p-lede'>{lede}</div>"
            f"<div class='p-status'><b>Startup check: not run yet.</b> This profile shows EU-grant facts only. "
            f"Whether it is a venture-style startup with AI at its core will be judged next.</div>",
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

st.markdown("<div class='footer'>Source: CORDIS, © European Union, CC BY 4.0 (cordis.europa.eu). "
            "Filtered, merged and annotated by Spin-out Scout. Company-level data only. "
            "Type: Geist by Vercel, SIL Open Font License.</div>",
            unsafe_allow_html=True)
