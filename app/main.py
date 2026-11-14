"""Spin-out Scout: Streamlit web app.

Run from the project folder:
    .venv\\Scripts\\python.exe -m streamlit run app/main.py

Week 2 version: browse the seed list built from CORDIS, filter it, and open any company
to see its cited facts. Ranking against a thesis and memos come in weeks 4 and 5.
"""
import sqlite3
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # lets this file import the spinout_scout package

from spinout_scout.db import DEFAULT_DB  # noqa: E402

CLAIM_LABELS = {"eic_accelerator": "🏆 EIC Accelerator", "university_partner": "🎓 University partners",
                "eu_grant": "💶 EU research grants"}

st.set_page_config(page_title="Spin-out Scout", page_icon="🔭", layout="wide")


@st.cache_data
def load_companies(db_path: str) -> pd.DataFrame:
    with sqlite3.connect(db_path) as conn:
        return pd.read_sql_query("""
            SELECT o.org_id, o.name, o.city, o.country, o.website,
                   c.university_linked, c.recent, c.ai_tagged, c.eic_accelerator,
                   c.n_projects, c.total_ec_contribution
            FROM candidates c JOIN organisations o USING (org_id)
            ORDER BY c.total_ec_contribution DESC
        """, conn)


@st.cache_data
def load_evidence(db_path: str, org_id: str) -> pd.DataFrame:
    with sqlite3.connect(db_path) as conn:
        return pd.read_sql_query(
            "SELECT claim_type, value, source_name, source_url, retrieved_at, excerpt "
            "FROM evidence WHERE org_id = ? ORDER BY claim_type, value", conn, params=(org_id,))


st.title("🔭 Spin-out Scout")
st.caption("Research-backed AI startups in Germany, Austria and Switzerland, found in EU research-grant data. "
           "Every fact links to its source.")

if not DEFAULT_DB.exists():
    st.error("No database yet. Build it first:\n\n"
             "`.venv\\Scripts\\python.exe -m spinout_scout.ingest.cordis`")
    st.stop()

companies = load_companies(str(DEFAULT_DB))

# ---- Filters (left sidebar) ----
with st.sidebar:
    st.header("Filters")
    seed_only = st.checkbox("Seed list only", value=True,
                            help="Worked with a university from its own country AND has an EU project "
                                 "starting 2021 or later.")
    ai_only = st.checkbox("AI-tagged only", value=True,
                          help="At least one EU project whose research topics mention AI / machine learning. "
                               "A rough tag: the startup check (coming next) will confirm AI is core.")
    eic_only = st.checkbox("EIC Accelerator winners only", value=False)
    countries = st.multiselect("Country", ["DE", "AT", "CH"], default=["DE", "AT", "CH"])
    search = st.text_input("Search name")

view = companies[companies["country"].isin(countries)]
if seed_only:
    view = view[(view["university_linked"] == 1) & (view["recent"] == 1)]
if ai_only:
    view = view[view["ai_tagged"] == 1]
if eic_only:
    view = view[view["eic_accelerator"] == 1]
if search:
    view = view[view["name"].str.contains(search, case=False, na=False)]

# ---- Summary numbers ----
c1, c2, c3 = st.columns(3)
c1.metric("Companies shown", len(view))
c2.metric("EIC Accelerator winners", int(view["eic_accelerator"].sum()))
c3.metric("With a website in CORDIS", int((view["website"].fillna("") != "").sum()))

st.info("⚠️ Not yet checked: this list still includes consultancies and subsidiaries. "
        "The AI startup check (next step) will label each company with cited reasons.")

# ---- Company table ----
table = view.assign(
    eu_funding_eur=view["total_ec_contribution"].round(0).astype(int),
    eic=view["eic_accelerator"].map({1: "🏆", 0: ""}),
)[["name", "city", "country", "n_projects", "eu_funding_eur", "eic", "website"]]

event = st.dataframe(
    table, hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row",
    column_config={
        "name": "Company", "city": "City", "country": "Country", "n_projects": "EU projects",
        "eu_funding_eur": st.column_config.NumberColumn("EU funding (€)", format="%d"),
        "eic": "EIC", "website": st.column_config.LinkColumn("Website"),
    },
)
st.caption("Click a row to see the company's cited facts.")

# ---- Company detail with evidence ----
rows = event.selection.rows if event and event.selection else []
if rows:
    company = view.iloc[rows[0]]
    st.divider()
    st.subheader(company["name"])
    st.write(f"{company['city']}, {company['country']}"
             + (f" · [{company['website']}]({company['website']})" if company["website"] else " · no website in CORDIS"))
    evidence = load_evidence(str(DEFAULT_DB), company["org_id"])
    for claim_type, label in CLAIM_LABELS.items():
        facts = evidence[evidence["claim_type"] == claim_type]
        if facts.empty:
            continue
        st.markdown(f"**{label}** ({len(facts)})")
        for _, f in facts.iterrows():
            st.markdown(f"- {f['value']} [source: {f['source_name']}]({f['source_url']}) "
                        f"<span style='color:gray'>(retrieved {f['retrieved_at']})</span>",
                        unsafe_allow_html=True)

st.divider()
st.caption("Source: CORDIS, © European Union, CC BY 4.0 (cordis.europa.eu). "
           "Filtered, merged and annotated by Spin-out Scout. Company-level data only.")
