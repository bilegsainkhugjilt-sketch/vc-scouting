"""scoured.: the analyst tool (Streamlit, light or dark theme).

Run from the project folder:
    .venv\\Scripts\\python.exe -m streamlit run app/main.py

Plain-first layout (D40): one headline, one filter row, a list of companies in one sentence each,
and a company panel that answers "what does it do?" and "why is it on the list?" in a few cited
lines. The machinery (every reason, quotes, source tiers, EU records) sits behind
"How we checked this". The AI does the heavy lifting in the background; the screen shows answers.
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

from spinout_scout import reviews as rv  # noqa: E402
from spinout_scout.db import app_db, is_public  # noqa: E402
from spinout_scout.check.sectors import SECTORS  # noqa: E402
from spinout_scout.present import (COUNTRY_NAMES, brand_name, first_sentence, fmt_eur, full_name,  # noqa: E402
                                   funding_line, memo_markdown, pretty_fact, pretty_name, why_items,
                                   AI_READING, AI_READING_NOTE)
from ui import ICON, apply_theme, esc, topbar  # noqa: E402  (app/ui.py: shared look)

PAGE_SIZE = 20
NOTES_SHOWN = 5  # sources shown per section before "Show more"
CLAIM_ORDER = {"university_spinoff": 0, "eic_accelerator": 1, "eu_grant": 2, "university_partner": 3}
CLAIM_HEADINGS = {"university_spinoff": "University spin-off register", "eic_accelerator": "EIC Accelerator",
                  "eu_grant": "EU research grants",
                  "university_partner": "University partners"}

st.set_page_config(page_title="scoured. · Every startup scoured, every claim sourced", page_icon=str(ICON), layout="wide")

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
                   sc.checked_at,
                   (SELECT t.tagline FROM taglines t WHERE t.org_id = o.org_id AND t.based_on = sc.one_line) AS tagline,
                   (SELECT s.sectors FROM sectors s WHERE s.org_id = o.org_id) AS sectors,
                   f.round AS f_round, f.amount AS f_amount, f.date AS f_date, f.investors AS f_investors,
                   f.source_url AS f_source, f.verified AS f_verified,
                   (SELECT GROUP_CONCAT(COALESCE(p.title, '') || ' ' || substr(COALESCE(p.text, ''), 1, 600), ' ')
                      FROM pages p WHERE p.org_id = o.org_id) AS own_text,
                   (SELECT MIN(substr(COALESCE(pr.signature_date, pr.start_date), 1, 4))
                      FROM participations pa JOIN projects pr USING (project_id)
                      WHERE pa.org_id = o.org_id) AS first_year
            FROM candidates c JOIN organisations o USING (org_id)
            LEFT JOIN startup_checks sc ON sc.org_id = o.org_id AND sc.checked_at =
                 (SELECT MAX(checked_at) FROM startup_checks s2 WHERE s2.org_id = o.org_id)
            LEFT JOIN funding f ON f.org_id = o.org_id
        """, conn)
        # D56: the public demo copy ships display names instead of website text
        names = pd.read_sql_query("SELECT * FROM names", conn) if conn.execute(
            "SELECT 1 FROM sqlite_master WHERE name = 'names'").fetchone() else None
    df["sectors"] = df["sectors"].fillna("")
    df["funding"] = [funding_line(r, a, d, i, v) for r, a, d, i, v in
                     zip(df["f_round"], df["f_amount"], df["f_date"], df["f_investors"], df["f_verified"])]
    df["checked"] = df["is_startup"].notna()
    df["passes"] = (df["is_startup"] == "yes") & (df["ai_core"] == "yes")
    # the company's own spelling ("QuantPi GmbH") where its website shows it, else the tidied CORDIS name
    df["display_name"] = [full_name(n, line, own) for n, line, own in zip(df["name"], df["one_line"], df["own_text"])]
    df["short_name"] = [brand_name(n, line, own) for n, line, own in zip(df["name"], df["one_line"], df["own_text"])]
    if names is not None:
        known = names.set_index("org_id")
        df["display_name"] = [known["display_name"].get(o, d) for o, d in zip(df["org_id"], df["display_name"])]
        df["short_name"] = [known["short_name"].get(o, s) for o, s in zip(df["org_id"], df["short_name"])]
    df["display_city"] = df["city"].map(pretty_name)
    # "Lausanne, Switzerland", or just "Austria" when the source gives no city
    df["place"] = [", ".join(p for p in (city, COUNTRY_NAMES.get(cc, cc)) if p)
                   for city, cc in zip(df["display_city"].fillna(""), df["country"])]
    # the ~10-word one-liner (D41) if one was made from the current description, else its first sentence
    df["teaser"] = [tl if isinstance(tl, str) and tl else first_sentence(line)
                    for tl, line in zip(df["tagline"], df["one_line"])]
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
                "inferred": (AI_READING, "basis-inferred", "The AI's conclusion from the sources, not a sentence "
                                                           "they state"),
                "unrated": ("", "", "")}


def render_reason(r: dict, source_map: dict) -> str:
    quote = f"<div class='quote'>“{esc(r['quote'])}”</div>" if r.get("quote") else ""
    word, cls, tip = BASIS_LABELS.get(r.get("basis", "unrated"), BASIS_LABELS["unrated"])
    basis = f"<span class='basis {cls}' title='{tip}'>{word}</span> " if word else ""
    return f"<li>{basis}{esc(r['text'])} {source_chips(r['sources'], source_map)}{quote}</li>"


# ---------------------------------------------------------------- verdicts (one plain word per company)
VERDICT_UI = {"shortlisted": ("Shortlisted", "tag-ai"), "unclear": ("Unclear", "tag-unclear"),
              "unchecked": ("Not yet checked", "tag-wait"), "rejected": ("Rejected", "tag-no")}
VERDICT_RANK = {"shortlisted": 0, "unclear": 1, "unchecked": 2, "rejected": 3}


def verdict_of(row) -> str:
    """Shortlisted = the AI judged it a startup AND AI is core; rejected = at least one clear 'no'."""
    if not row["checked"]:
        return "unchecked"
    if row["is_startup"] == "yes" and row["ai_core"] == "yes":
        return "shortlisted"
    if "no" in (row["is_startup"], row["ai_core"]):
        return "rejected"
    return "unclear"


def integrity_line(res: dict, model: str, checked_at: str) -> str:
    v = res.get("verification", {})
    shown = v.get("verified", 1 + len(res["startup_reasons"]) + len(res["ai_reasons"]))
    text = f"{shown} statements shown, each checked against its source."
    if v.get("quarantined"):
        text += (f" {v['quarantined']} more failed verification and were withheld"
                 + (" (from an answer made before founding years needed a quote)" if v.get("rules", 2) < 2 else "")
                 + ".")
    return (f"<div class='check-foot'>{text} Judged by Claude ({esc(model)}) on {esc(str(checked_at)[:10])}. "
            f"A first screen, not a verdict: open the sources before relying on it.</div>")


def verdict_pills(res: dict) -> str:
    v_class = {"yes": "v-yes", "no": "v-no", "unclear": "v-unclear"}
    return (f"<span class='verdict {v_class[res['is_startup']]}'>Startup: {VERDICT_WORDS[res['is_startup']]}</span>"
            f"<span class='verdict {v_class[res['ai_core']]}'>AI at the core: {VERDICT_WORDS[res['ai_core']]}</span>"
            f"<span class='basis basis-inferred' title='The verdicts are the AI analyst's conclusions, not stated facts'>{AI_READING}</span>")


DB = app_db()
if not DB.exists():
    st.error("No database yet. Build it first:\n\n`.venv\\Scripts\\python.exe -m spinout_scout.ingest.cordis`")
    st.stop()

companies = load_companies(str(DB))
companies["ai_verdict"] = companies.apply(verdict_of, axis=1)
# D62: an analyst can overrule the AI. Locally the call is saved in data/reviews.db; in the hosted demo it stays
# in the visitor's own session, so nobody changes what the next visitor sees.
PUBLIC = is_public()
REVIEWS = st.session_state.setdefault("reviews", {}) if PUBLIC else rv.load()
companies["verdict"] = [rv.final_verdict(v, REVIEWS.get(o)) for o, v in zip(companies["org_id"], companies["ai_verdict"])]
VERDICT_WORD = {"shortlisted": "Shortlisted", "unclear": "Unclear", "rejected": "Not a fit",
                "unchecked": "Not checked yet"}
# the 342: worked with a university, active since 2021, AI research topics (the seed list, D16)
seed = companies[(companies["university_linked"] == 1) & (companies["recent"] == 1) & (companies["ai_tagged"] == 1)]
counts = seed["verdict"].value_counts()

st.markdown("""
<style>
  .block-container { max-width: 1180px; }
  .headline { font-size: clamp(1.9rem, 3vw, 2.5rem); font-weight: 500; letter-spacing: -0.04em; line-height: 1.1;
              color: var(--text); margin: 2.4rem 0 0.4rem 0; }
  .subline { font-size: 1.02rem; color: var(--soft); line-height: 1.5; margin-bottom: 1.4rem; }
  .list-head { font-size: 0.85rem; color: var(--muted); margin: 0.1rem 0 0.6rem 0; }
  [class*="st-key-card-"] { padding: 0.9rem 1.1rem 0.95rem 1.1rem; }
  .card-desc { font-size: 0.95rem; line-height: 1.45; color: var(--soft); margin: 0.1rem 0 0.25rem 0;
               display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
  .card-desc.wait { color: var(--muted); }
  [class*="st-key-card-sel-"] .card-desc { color: var(--on-accent); opacity: .85; }
  .card-meta { font-family: var(--sans); font-size: 0.82rem; letter-spacing: 0; }
  .status { margin-left: 0.4rem; padding: 0 0.45rem; border-radius: 5px; border: 1px solid var(--hover); font-size: 0.75rem; }
  [class*="st-key-card-sel-"] .status { border-color: var(--sel-soft); }
  [class*="st-key-profile"] { padding: 1.9rem 2rem 1.4rem 2rem; }
  .p-name { font-size: 2.1rem; margin: 0 0 0.3rem 0; }
  .p-place { font-family: var(--sans); font-size: 0.88rem; margin-bottom: 1.2rem; }
  .p-what { font-size: 1.08rem; line-height: 1.6; color: var(--text); letter-spacing: -0.01em; }
  .why-h { font-size: 0.9rem; color: var(--muted); margin: 1.6rem 0 0.6rem 0; }
  .why { list-style: none; padding: 0; margin: 0; }
  .why li { display: flex; gap: 0.7rem; font-size: 1rem; line-height: 1.45; color: var(--text); padding: 0.35rem 0; }
  .why .m { flex: 0 0 1.2rem; font-weight: 500; }
  .why a { font-size: 0.8rem; color: var(--muted) !important; text-decoration: none; white-space: nowrap; margin-left: 0.3rem; }
  .why a:hover { color: var(--text) !important; text-decoration: underline; }
  .why .basis { margin-left: 0.35rem; vertical-align: 0.12em; white-space: nowrap; }
  .why-note { font-size: 0.78rem; color: var(--muted); margin-top: 0.5rem; line-height: 1.5; }
  .keyfacts { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 0.8rem; margin: 1.6rem 0 0.4rem 0;
              padding-top: 1.1rem; border-top: 1px solid var(--line); }
  .keyfacts .k { font-size: 0.8rem; color: var(--muted); }
  .keyfacts .v { font-family: var(--mono); font-size: 1.15rem; color: var(--text); letter-spacing: -0.02em; }
  .plain-note { font-size: 0.95rem; line-height: 1.55; color: var(--soft); }
  .fund { margin: 0.9rem 0 0.3rem 0; }
  .fund .k { font-size: 0.8rem; color: var(--muted); }
  .fund .fv { font-size: 1rem; line-height: 1.45; color: var(--text); }
  .fund a { font-size: 0.8rem; color: var(--muted) !important; text-decoration: none; margin-left: 0.3rem; white-space: nowrap; }
  .fund a:hover { color: var(--text) !important; text-decoration: underline; }
  [class*="st-key-profile"] [data-testid="stExpander"] details { background: transparent; border: none;
      border-top: 1px solid var(--line); border-radius: 0; margin-top: 1rem; }
  [class*="st-key-profile"] [data-testid="stExpander"] summary { padding-left: 0; }
  [class*="st-key-profile"] [data-testid="stExpander"] summary,
  [class*="st-key-profile"] [data-testid="stExpander"] summary:hover,
  [class*="st-key-profile"] [data-testid="stExpander"] summary:focus,
  [class*="st-key-profile"] [data-testid="stExpander"] details[open] > summary { background: var(--panel) !important; }
  .how-h { font-size: 0.85rem; color: var(--muted); margin: 1rem 0 0.3rem 0; }
  .how-p { font-size: 0.9rem; line-height: 1.55; color: var(--soft); }
  .footer { font-family: var(--sans); }
  .review { font-size: 0.92rem; line-height: 1.5; color: var(--soft); margin: -0.4rem 0 1.1rem 0; padding: 0.55rem 0.8rem;
            border-left: 3px solid var(--text); background: var(--hover); border-radius: 0 6px 6px 0; }
  .review b { color: var(--text); font-weight: 500; }
</style>
""", unsafe_allow_html=True)

topbar("explore")
if st.session_state.get("flash"):  # D62: say where an overruled company went
    st.toast(st.session_state.pop("flash"), icon=":material/rate_review:")

# ---------------------------------------------------------------- one headline, one sentence
st.markdown(f"<div class='headline'>{counts.get('shortlisted', 0)} AI startups worth a first call</div>"
            f"<div class='subline'>Picked by an AI analyst from {len(seed)} research-backed AI companies in Germany, "
            f"Austria and Switzerland, found in EU research grants and university spin-off registers. "
            f"Every reason links to its source.</div>", unsafe_allow_html=True)

# Filters, list and company panel redraw on their own when you click (a Streamlit "fragment"), so the
# headline and top bar stay still instead of flickering (D43).
@st.fragment
def shortlist_area() -> None:
    # ---------------------------------------------------------------- one filter row
    SHOW = {"shortlisted": f"Shortlist ({counts.get('shortlisted', 0)})",
            "unclear": f"Unclear ({counts.get('unclear', 0)})",
            "rejected": f"Not a fit ({counts.get('rejected', 0)})",
            "unchecked": f"Not checked yet ({counts.get('unchecked', 0)})",
            "all": f"All {len(seed)} companies"}
    f1, f2, f3, f4 = st.columns([2.1, 1.25, 0.95, 1])
    search = f1.text_input("Search", placeholder="Search a company or topic, e.g. drug discovery, energy, chips",
                           label_visibility="collapsed")
    # D51: a fund's focus in one click (sector tags made once from the verified descriptions)
    sector = f2.selectbox("Sector", ["any"] + [k for k in SECTORS if k != "other"], label_visibility="collapsed",
                          format_func=lambda k: "Any sector" if k == "any" else SECTORS[k])
    country = f3.selectbox("Country", ["All countries", "DE", "AT", "CH"], label_visibility="collapsed",
                           format_func=lambda cc: COUNTRY_NAMES.get(cc, cc))
    show = f4.selectbox("Show", list(SHOW), format_func=SHOW.get, label_visibility="collapsed")

    view = seed if show == "all" else seed[seed["verdict"] == show]
    if sector != "any":
        view = view[view["sectors"].str.split(",").map(lambda ks: sector in ks)]
    if country != "All countries":
        view = view[view["country"] == country]
    if search:
        hit = (view["display_name"].str.contains(search, case=False, na=False, regex=False)
               | view["one_line"].str.contains(search, case=False, na=False, regex=False))
        view = view[hit]
    # shortlisted first, then EIC winners and the companies newest to EU research
    view = (view.assign(_rank=view["verdict"].map(VERDICT_RANK))
            .sort_values(["_rank", "eic_accelerator", "first_year", "total_ec_contribution"],
                         ascending=[True, False, False, False]))

    col_l, col_d = st.columns([1, 1.3], gap="large")

    # ---------------------------------------------------------------- the list: name, one sentence, place
    STATUS_WORD = {"unclear": "Unclear", "rejected": "Not a fit", "unchecked": "Not checked yet"}
    with col_l:
        lh1, lh2 = st.columns([1, 1.2], vertical_alignment="center")
        lh1.markdown(f"<div class='list-head'>{len(view)} {'company' if len(view) == 1 else 'companies'}</div>",
                     unsafe_allow_html=True)
        if not view.empty:  # D52: the list as a spreadsheet, e.g. for a CRM
            export = pd.DataFrame({
                "Company": view["short_name"], "Legal name": view["display_name"],
                "City": view["display_city"], "Country": view["country"].map(lambda cc: COUNTRY_NAMES.get(cc, cc)),
                "Verdict": view["verdict"].map(VERDICT_WORD),
                "AI verdict": view["ai_verdict"].map(VERDICT_WORD),
                "Analyst note": [REVIEWS.get(o, {}).get("note", "") for o in view["org_id"]],
                "What it does": view["teaser"],
                "Sector": view["sectors"].map(lambda s: "; ".join(SECTORS.get(k, k) for k in s.split(",") if k)),
                "Latest funding round (verified)": view["funding"],
                "Funding source": [s if v == 1 else "" for s, v in zip(view["f_source"], view["f_verified"])],
                "EU research funding (EUR)": view["total_ec_contribution"].round(0),
                "In EU research since": view["first_year"], "EIC Accelerator winner": view["eic_accelerator"].map({1: "yes", 0: "no"}),
                "Website": view["website"],
            })
            lh2.download_button("Download list (CSV)", export.to_csv(index=False).encode("utf-8-sig"),
                                file_name="scoured_shortlist.csv", mime="text/csv", on_click="ignore",
                                icon=":material/download:", use_container_width=True)
        if view.empty:
            st.info("Nothing matches. Try another word, or show all companies.")
        else:
            if st.session_state.get("selected") not in set(view["org_id"]):
                st.session_state["selected"] = view.iloc[0]["org_id"]
            st.session_state.setdefault("limit", PAGE_SIZE)
            with st.container(key="cardlist"):
                for _, c in view.head(st.session_state["limit"]).iterrows():
                    selected = c["org_id"] == st.session_state["selected"]
                    with st.container(key=f"card-{'sel-' if selected else ''}{c['org_id']}"):
                        if st.button(c["short_name"], key=f"open-{c['org_id']}"):
                            st.session_state["selected"] = c["org_id"]
                            st.rerun(scope="fragment")
                        desc = (f"<div class='card-desc'>{esc(c['teaser'])}</div>" if c["teaser"]
                                else "<div class='card-desc wait'>Not checked by the AI yet</div>")
                        signal = " · EIC winner" if c["eic_accelerator"] else ""
                        signal += " · your call" if c["org_id"] in REVIEWS else ""
                        status = (f"<span class='status'>{STATUS_WORD[c['verdict']]}</span>"
                                  if c["verdict"] in STATUS_WORD and show == "all" else "")
                        st.markdown(f"{desc}<div class='card-meta'>{esc(c['place'])}{signal}{status}</div>",
                                    unsafe_allow_html=True)
                if len(view) > st.session_state["limit"]:
                    if st.button(f"Show more ({len(view) - st.session_state['limit']} left)"):
                        st.session_state["limit"] += PAGE_SIZE
                        st.rerun(scope="fragment")


    def how_we_checked(c, res: dict | None, facts: list[dict]) -> None:
        """Everything behind the plain answer: the AI's full reasoning with quotes, and the EU records."""
        smap = (res or {}).get("source_map", {})
        out = ""
        if res:
            out += ("<div class='how-p'>An AI analyst (Claude) read this company's records (EU research grants, or a "
                    "university's spin-off register) and its own "
                    "website, then answered two questions: is it a real startup, and is AI at the core of its product? "
                    "Every reason must cite a source; word-for-word quotes are checked by code, and anything that fails "
                    "is withheld. <b>T1</b> = official EU records, <b>T2</b> = the company's website or a university's "
                    "register. "
                    "<i>Stated</i> = the source says it; <i>AI's reading</i> = the AI's conclusion from the sources.</div>")
            for title, key, verdict in (("Is it a startup?", "startup_reasons", res["is_startup"]),
                                        ("Is AI at the core?", "ai_reasons", res["ai_core"])):
                reasons = "".join(render_reason(r, smap) for r in res[key]) or "<li>No verified reason.</li>"
                out += (f"<div class='how-h'>{title} {VERDICT_WORDS[verdict]}</div>"
                        f"<ul class='reasons'>{reasons}</ul>")
            out += integrity_line(res, c["check_model"], c["checked_at"])

        def item(f):
            return (f"<li>{esc(pretty_fact(f['value']))} <a href='{esc(f['source_url'])}' target='_blank'>"
                    f"{esc(f['source_name'])} ↗</a></li>")

        for claim_type, heading in CLAIM_HEADINGS.items():
            group = [f for f in facts if f["claim_type"] == claim_type]
            if not group:
                continue
            shown, rest = group[:NOTES_SHOWN], group[NOTES_SHOWN:]
            more = (f"<details class='more'><summary>+ {len(rest)} more</summary><ol class='notes'>"
                    + "".join(item(f) for f in rest) + "</ol></details>") if rest else ""
            out += (f"<div class='how-h'>{heading} ({len(group)})</div><ol class='notes'>"
                    + "".join(item(f) for f in shown) + f"</ol>{more}")
        st.markdown(out, unsafe_allow_html=True)


    def review_box(c) -> None:
        """D62: the analyst's own call. The AI's verdict stays visible next to it, never replaced."""
        org, rev = c["org_id"], REVIEWS.get(c["org_id"])
        ai_word = VERDICT_WORD[c["ai_verdict"]]
        with st.popover("Change your call" if rev else "Overrule the AI", icon=":material/rate_review:"):
            st.markdown(f"<div class='how-p'>The AI said <b>{ai_word}</b>. Your call replaces it in the list, the "
                        "CSV and the memo; the AI's verdict stays visible next to it.</div>", unsafe_allow_html=True)
            choice = st.segmented_control("Your call", list(rv.DECISIONS), format_func=rv.DECISIONS.get,
                                          default=rev["decision"] if rev else None, key=f"rv-{org}")
            note = st.text_input("Why? (about the company, not about people)", value=rev["note"] if rev else "",
                                 max_chars=rv.NOTE_MAX, key=f"rv-note-{org}",
                                 placeholder="e.g. established R&D service firm, not a startup")
            b1, b2 = st.columns(2)
            if b1.button("Save", type="primary", disabled=choice is None, key=f"rv-save-{org}",
                         use_container_width=True):
                if PUBLIC:
                    REVIEWS[org] = dict(decision=choice, note=note.strip()[:rv.NOTE_MAX], ai_verdict=c["ai_verdict"])
                else:
                    rv.save(org, choice, note, c["ai_verdict"])
                st.session_state["flash"] = (f"{c['short_name']}: your call is saved. It now shows under "
                                             f"'{VERDICT_WORD[choice]}' (the AI said {ai_word}).")
                st.rerun()  # whole page: the headline count and the list follow the new call
            if rev and b2.button("Back to the AI's verdict", key=f"rv-undo-{org}", use_container_width=True):
                if PUBLIC:
                    REVIEWS.pop(org, None)
                else:
                    rv.remove(org)
                st.session_state["flash"] = f"{c['short_name']}: back to the AI's verdict ({ai_word})."
                st.rerun()
            if PUBLIC:
                st.caption("In this demo your call is kept only in this browser session.")

    # ---------------------------------------------------------------- the company: what it does, why it's here
    with col_d:
        if not view.empty:
            c = view[view["org_id"] == st.session_state["selected"]].iloc[0]
            facts = load_evidence(str(DB), c["org_id"])
            res = json.loads(c["result_json"]) if c["checked"] else None
            with st.container(key="profile"):
                site = c["website"] or next((v["url"] for v in (res or {}).get("source_map", {}).values()
                                             if v.get("kind") == "web_home"), "")
                shown_site = site.split("//")[-1].strip("/").removeprefix("www.")
                link = f" · <a href='{esc(site)}' target='_blank'>{esc(shown_site)} ↗</a>" if site else ""
                sector_names = [SECTORS[k] for k in c["sectors"].split(",") if k in SECTORS and k != "other"]
                sector_html = f" · {esc(' / '.join(sector_names))}" if sector_names else ""
                rev = REVIEWS.get(c["org_id"])
                call = ""
                if rev:  # D62: the analyst's own call comes first; the AI's verdict stays next to it
                    note = f" · “{esc(rev['note'])}”" if rev["note"] else ""
                    call = (f"<div class='review'><b>Your call: {VERDICT_WORD[rev['decision']]}</b> · the AI said "
                            f"{VERDICT_WORD[c['ai_verdict']]}{note}</div>")
                st.markdown(f"<div class='p-name'>{esc(c['short_name'])}</div>"
                            f"<div class='p-place'>{esc(c['place'])}{link}{sector_html}</div>{call}",
                            unsafe_allow_html=True)
                if res:
                    what = res.get("what_they_do")
                    body = f"<div class='p-what'>{esc(what['text'])}</div>" if what else ""
                    heading, items = why_items(res, facts, bool(c["eic_accelerator"]))
                    if rev and rev["decision"] != c["ai_verdict"]:
                        heading = f"The AI's reasons (it said {VERDICT_WORD[c['ai_verdict']]})"
                    # D55: the AI's own conclusions carry a label, so they can't pass for facts the source states
                    lis = "".join(f"<li><span class='m'>{i['mark']}</span><span>{esc(i['text'])}"
                                  + (f" <span class='basis basis-inferred' title='{esc(AI_READING_NOTE)}'>"
                                     f"{AI_READING}</span>" if i.get("basis") == "inferred" else "")
                                  + (f"<a href='{esc(i['url'])}' target='_blank'>source ↗</a>" if i["url"] else "")
                                  + "</span></li>" for i in items)
                    note = (f"<div class='why-note'>{esc(AI_READING_NOTE)}</div>"
                            if any(i.get("basis") == "inferred" for i in items) else "")
                    body += f"<div class='why-h'>{heading}</div><ul class='why'>{lis}</ul>{note}"
                else:
                    body = ("<div class='plain-note'>The AI analyst hasn't checked this company yet, so there's no verdict. "
                            "What we know so far comes from EU research records, under <i>How we checked this</i>.</div>")
                founded = (res or {}).get("founded_year") or ""
                founded = founded if founded not in ("", "unknown") else "–"
                body += ("<div class='keyfacts'>"
                         f"<div><div class='k'>Founded</div><div class='v'>{esc(founded)}</div></div>"
                         f"<div><div class='k'>EU funding</div><div class='v'>{fmt_eur(c['total_ec_contribution'])}</div></div>"
                         f"<div><div class='k'>In EU research since</div><div class='v'>{esc(c['first_year'] if isinstance(c['first_year'], str) and c['first_year'] else '–')}</div></div>"
                         "</div>")
                if c["funding"]:  # D50: shown only when a round was verified on its source page
                    fsrc = (f"<a href='{esc(c['f_source'])}' target='_blank'>source ↗</a>"
                            if c["f_verified"] == 1 and c["f_source"] else "")
                    body += (f"<div class='fund'><div class='k'>Latest funding round</div>"
                             f"<div class='fv'>{esc(c['funding'])} {fsrc}</div></div>")
                st.markdown(body, unsafe_allow_html=True)
                review_box(c)
                with st.expander("How we checked this"):
                    how_we_checked(c, res, facts)
                # D52: a one-page first-screen memo, built only from what this panel shows
                smap = (res or {}).get("source_map", {})
                f_src = next((smap[s]["url"] for s in (res or {}).get("founded_sources", []) if s in smap), "")
                web = [(("homepage" if v.get("kind") == "web_home" else "about page"), v["url"])
                       for v in smap.values() if str(v.get("kind", "")).startswith("web_")]
                eu = [("EU record", f["source_url"]) for f in facts if f["claim_type"] in ("eic_accelerator", "eu_grant")][:8]
                memo = memo_markdown(dict(
                    name=c["short_name"], legal=c["display_name"],
                    place=c["place"], website=site,
                    sector=" / ".join(sector_names),
                    verdict=VERDICT_WORD[c["verdict"]] + (
                        f" (analyst's call; the AI said {VERDICT_WORD[c['ai_verdict']]}"
                        + (f": {REVIEWS[c['org_id']]['note']}" if REVIEWS[c["org_id"]]["note"] else "") + ")"
                        if c["org_id"] in REVIEWS else ""),
                    one_liner=c["teaser"], what=(res or {}).get("what_they_do", {}).get("text", ""),
                    what_sources=[smap[s]["url"] for s in (res or {}).get("what_they_do", {}).get("sources", []) if s in smap],
                    why_heading=heading if res else "", why_items=items if res else [],
                    founded=founded if founded != "–" else "", founded_source=f_src,
                    funding=c["funding"], funding_source=c["f_source"] if c["f_verified"] == 1 else "",
                    eu_funding=fmt_eur(c["total_ec_contribution"]), eu_since=c["first_year"] if isinstance(c["first_year"], str) else "",
                    eic=bool(c["eic_accelerator"]), sources=web + eu, checked_on=str(c["checked_at"] or "")[:10],
                    today=pd.Timestamp.today().strftime("%Y-%m-%d")))
                st.download_button("Download first-screen memo", memo.encode("utf-8"),
                                   file_name=f"{c['short_name'].replace(' ', '_')}_memo.md", mime="text/markdown",
                                   on_click="ignore", icon=":material/description:", key=f"memo-{c['org_id']}")


shortlist_area()

# ---------------------------------------------------------------- small print
reports = sorted((ROOT / "reports").glob("data_quality_*.md"))
quality = ""
if reports and reports[-1].stat().st_size:
    first = reports[-1].read_text(encoding="utf-8").splitlines()[2]
    quality = (" · Automated data-quality checks: " + ("passed" if "Overall: PASS" in first else "see report")
               + f" ({esc(reports[-1].stem.removeprefix('data_quality_'))})")
st.markdown("<div class='footer'>A first screen, not an investment recommendation. Data: CORDIS, © European Union, "
            "CC BY 4.0; EPFL Startup Compass and TU Wien Informatics spin-offs (public lists). "
            f"Company-level data only{quality}.</div>", unsafe_allow_html=True)
