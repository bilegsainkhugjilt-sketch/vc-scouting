"""scoured.: Streamlit web app (futuristic colour-block design, light or dark theme).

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
from spinout_scout.present import COUNTRY_NAMES, fmt_eur, full_name, memo_lede, pretty_fact, pretty_name  # noqa: E402
from ui import ICON, apply_theme, esc, topbar  # noqa: E402  (app/ui.py: shared look)

PAGE_SIZE = 20
NOTES_SHOWN = 5  # sources shown per section before "Show more"
CLAIM_ORDER = {"eic_accelerator": 0, "eu_grant": 1, "university_partner": 2}
CLAIM_HEADINGS = {"eic_accelerator": "EIC Accelerator", "eu_grant": "EU research grants",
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
                   (SELECT GROUP_CONCAT(COALESCE(p.title, '') || ' ' || substr(COALESCE(p.text, ''), 1, 600), ' ')
                      FROM pages p WHERE p.org_id = o.org_id) AS own_text,
                   (SELECT MIN(substr(COALESCE(pr.signature_date, pr.start_date), 1, 4))
                      FROM participations pa JOIN projects pr USING (project_id)
                      WHERE pa.org_id = o.org_id) AS first_year
            FROM candidates c JOIN organisations o USING (org_id)
            LEFT JOIN startup_checks sc ON sc.org_id = o.org_id AND sc.checked_at =
                 (SELECT MAX(checked_at) FROM startup_checks s2 WHERE s2.org_id = o.org_id)
        """, conn)
    df["checked"] = df["is_startup"].notna()
    df["passes"] = (df["is_startup"] == "yes") & (df["ai_core"] == "yes")
    # the company's own spelling ("QuantPi GmbH") where its website shows it, else the tidied CORDIS name
    df["display_name"] = [full_name(n, line, own) for n, line, own in zip(df["name"], df["one_line"], df["own_text"])]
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
            f"<span class='basis basis-inferred' title='The verdicts are judgements, not stated facts'>AI judgement</span>")


if not DEFAULT_DB.exists():
    st.error("No database yet. Build it first:\n\n`.venv\\Scripts\\python.exe -m spinout_scout.ingest.cordis`")
    st.stop()

companies = load_companies(str(DEFAULT_DB))
companies["verdict"] = companies.apply(verdict_of, axis=1)

st.markdown("""
<style>
  .block-container { max-width: 1380px; }
  .page-title { font-size: 2rem; font-weight: 500; letter-spacing: -0.04em; color: var(--text); margin: 2rem 0 0.2rem 0; }
  .page-sub { font-size: 1rem; color: var(--soft); line-height: 1.5; max-width: 52rem; }
  .strip { display: flex; flex-wrap: wrap; gap: 8px; margin: 0.9rem 0 1.4rem 0; }
  .chip { font-size: 0.86rem; color: var(--soft); background: var(--card); border: 1px solid var(--line);
          border-radius: 9px; padding: 0.3rem 0.7rem; }
  .chip b { font-family: var(--mono); color: var(--text); font-weight: 500; margin-right: 0.2rem; }
  .chip-blue { background: var(--accent); border-color: var(--accent); color: var(--on-accent); }
  .chip-blue b { color: var(--on-accent); }
  [class*="st-key-filters"] { background: var(--panel); border: 1px solid var(--panel-line); border-radius: 14px;
      padding: 1rem 1rem 0.6rem 1rem; position: sticky; top: 1rem; }
  .f-h { font-family: var(--mono); font-size: 0.68rem; letter-spacing: 0.1em; text-transform: uppercase;
         color: var(--muted); margin: 0.2rem 0 0.1rem 0; }
  .list-head { font-family: var(--mono); font-size: 0.72rem; color: var(--muted); letter-spacing: 0.03em; margin: 0.2rem 0 0.6rem 0; }
  .card-desc { font-size: 0.9rem; line-height: 1.45; color: var(--soft); margin: 0.05rem 0 0.15rem 0; }
  .card-desc.wait { color: var(--muted); font-style: italic; }
  [class*="st-key-card-sel-"] .card-desc { color: var(--on-accent); opacity: .85; }
  .tag-wait { border: 1px solid var(--line); color: var(--muted); }
  [class*="st-key-card-sel-"] .tag-wait { border-color: var(--sel-soft); color: var(--on-accent); }
  .p-name { font-size: 2rem; }
  .facts { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0.55rem 1.2rem; margin: 1rem 0 0.4rem 0; }
  .fact .k { font-family: var(--mono); font-size: 0.66rem; letter-spacing: 0.08em; text-transform: uppercase; color: var(--muted); }
  .fact .v { font-size: 0.98rem; color: var(--text); }
  .lede-small { font-size: 0.92rem; line-height: 1.6; color: var(--soft); margin-top: 0.8rem; }
  .lede-small sup { font-family: var(--mono); color: var(--accent); font-size: 0.65em; white-space: nowrap; }
  .howto h4 { font-size: 0.95rem; margin: 0.6rem 0 0.15rem 0; }
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------- top bar, title, status strip
topbar("explore")

seed = companies[(companies["university_linked"] == 1) & (companies["recent"] == 1) & (companies["ai_tagged"] == 1)]
n = seed["verdict"].value_counts()
h1, h2 = st.columns([5, 1.2], vertical_alignment="bottom")
h1.markdown("<div class='page-title'>Company shortlist</div>"
            "<div class='page-sub'>Research-backed AI startups in Germany, Austria and Switzerland, found in EU "
            "grant data. Every fact links to its source.</div>", unsafe_allow_html=True)
with h2.popover("How to read this", icon=":material/info:", width="stretch"):
    st.markdown("""
<div class='howto'>
<h4>Where the companies come from</h4>
Small private companies in DE/AT/CH that took part in EU-funded research (CORDIS), worked with a university,
and touched AI topics. So: companies <i>with research behind them</i>, not every startup.
<h4>Verdicts</h4>
<b>Shortlisted</b>: Claude judged it a venture-style startup <i>and</i> AI is core to its product.
<b>Rejected</b>: at least one clear "no" (e.g. a consultancy, or AI isn't its product).
<b>Unclear</b>: the sources don't settle it. <b>Not yet checked</b>: no AI judgement yet.
<h4>Sources</h4>
<b>T1</b> = official EU records (CORDIS). <b>T2</b> = the company's own website. Every statement links to one.
<h4>Stated vs inferred</h4>
<b>Stated</b>: a source says it directly, usually with a word-for-word quote.
<b>Inferred</b>: Claude's judgement from the sources. Quotes are checked by code; anything that fails is withheld.
</div>""", unsafe_allow_html=True)

st.markdown(
    f"<div class='strip'><span class='chip'><b>{len(seed)}</b> tracked</span>"
    f"<span class='chip'><b>{int(seed['checked'].sum())}</b> checked by AI</span>"
    f"<span class='chip chip-blue'><b>{n.get('shortlisted', 0)}</b> shortlisted</span>"
    f"<span class='chip'><b>{n.get('unchecked', 0)}</b> not yet checked</span>"
    f"<span class='chip'><b>{n.get('rejected', 0)}</b> rejected</span></div>", unsafe_allow_html=True)

col_f, col_l, col_d = st.columns([0.8, 1.45, 1.6], gap="medium")

# ---------------------------------------------------------------- filter panel
with col_f, st.container(key="filters"):
    # The rarely used "Advanced" switches are drawn at the bottom of the panel, but their values are needed
    # first (they decide the counts), so they are read from the session state here.
    seed_only = st.session_state.get("adv_seed", True)
    ai_only = st.session_state.get("adv_ai", True)
    base = companies
    if seed_only:
        base = base[(base["university_linked"] == 1) & (base["recent"] == 1)]
    if ai_only:
        base = base[base["ai_tagged"] == 1]
    counts = base["verdict"].value_counts()
    options = ["shortlisted", "unclear", "unchecked", "rejected", "all"]
    default = next((o for o in ("shortlisted", "unclear", "unchecked") if counts.get(o, 0)), "all")
    st.markdown("<div class='f-h'>Show</div>", unsafe_allow_html=True)
    show = st.radio("Show", options, index=options.index(default), label_visibility="collapsed", key="show",
                    format_func=lambda o: f"All companies ({len(base)})" if o == "all"
                    else f"{VERDICT_UI[o][0]} ({counts.get(o, 0)})")
    st.markdown("<div class='f-h'>Country</div>", unsafe_allow_html=True)
    countries = [c for c in ("DE", "AT", "CH") if st.checkbox(COUNTRY_NAMES[c], value=True, key=f"cc_{c}")]
    st.markdown("<div class='f-h'>Signals</div>", unsafe_allow_html=True)
    eic_only = st.checkbox("EIC Accelerator winner", help="Won the EU's main grant-plus-equity programme for startups.")
    newcomer = st.checkbox("Newcomer (first EU project 2020+)",
                           help="New to EU research since 2020: more likely to be a young company.")
    st.markdown("<div class='f-h'>Sort by</div>", unsafe_allow_html=True)
    sort_by = st.selectbox("Sort by", ["Recommended", "Newest to EU research", "Most EU funding", "Name A–Z"],
                           label_visibility="collapsed",
                           help="Recommended: shortlisted first, then unclear, not yet checked, rejected; "
                                "within each, EIC winners and newer companies first.")
    with st.expander("Advanced", expanded=False):
        st.toggle("University partner, active since 2021", value=True, key="adv_seed",
                  help="The seed-list rule: worked with a university from its own country on an EU project, "
                       "with a project starting 2021 or later.")
        st.toggle("AI research topics", value=True, key="adv_ai",
                  help="At least one EU project whose research topics mention AI or machine learning.")

view = base[base["country"].isin(countries)]
if show != "all":
    view = view[view["verdict"] == show]
if eic_only:
    view = view[view["eic_accelerator"] == 1]
if newcomer:
    view = view[view["first_year"] >= "2020"]

# ---------------------------------------------------------------- company list
with col_l:
    search = st.text_input("Search", placeholder="Search company name", label_visibility="collapsed")
    if search:
        view = view[view["display_name"].str.contains(search, case=False, na=False)]
    view = view.assign(_rank=view["verdict"].map(VERDICT_RANK))
    view = {"Recommended": view.sort_values(["_rank", "eic_accelerator", "first_year", "total_ec_contribution"],
                                            ascending=[True, False, False, False]),
            "Newest to EU research": view.sort_values(["first_year", "total_ec_contribution"], ascending=False),
            "Most EU funding": view.sort_values("total_ec_contribution", ascending=False),
            "Name A–Z": view.sort_values("display_name")}[sort_by]
    st.markdown(f"<div class='list-head'>{len(view)} companies · sorted by {sort_by.lower()}</div>",
                unsafe_allow_html=True)
    if view.empty:
        st.info("No companies match. Try another 'Show' option or remove a filter.")
    else:
        if st.session_state.get("selected") not in set(view["org_id"]):
            st.session_state["selected"] = view.iloc[0]["org_id"]
        st.session_state.setdefault("limit", PAGE_SIZE)
        with st.container(key="cardlist"):
            for _, c in view.head(st.session_state["limit"]).iterrows():
                selected = c["org_id"] == st.session_state["selected"]
                with st.container(key=f"card-{'sel-' if selected else ''}{c['org_id']}"):
                    if st.button(c["display_name"], key=f"open-{c['org_id']}"):
                        st.session_state["selected"] = c["org_id"]
                        st.rerun()
                    one = (c["one_line"] or "").strip()
                    if one:
                        desc = f"<div class='card-desc'>{esc(one if len(one) <= 140 else one[:137].rsplit(' ', 1)[0] + '…')}</div>"
                    else:
                        desc = "<div class='card-desc wait'>Not yet checked by AI: description pending</div>"
                    label, cls = VERDICT_UI[c["verdict"]]
                    tags = f"<span class='tag {cls}'>{label}</span>"
                    tags += "<span class='tag tag-eic'>EIC</span>" if c["eic_accelerator"] else ""
                    since = f" · in EU research since {c['first_year']}" if c["first_year"] else ""
                    st.markdown(f"{desc}<div class='card-meta'>{esc(c['display_city'])}, {esc(c['country'])} · "
                                f"{fmt_eur(c['total_ec_contribution'])} EU funding{since}{tags}</div>",
                                unsafe_allow_html=True)
            if len(view) > st.session_state["limit"]:
                if st.button(f"Show more ({len(view) - st.session_state['limit']} left)"):
                    st.session_state["limit"] += PAGE_SIZE
                    st.rerun()

# ---------------------------------------------------------------- company panel: Summary / Why / Sources
with col_d:
    if not view.empty:
        c = view[view["org_id"] == st.session_state["selected"]].iloc[0]
        facts = load_evidence(str(DEFAULT_DB), c["org_id"])
        res = json.loads(c["result_json"]) if c["checked"] else None
        smap = (res or {}).get("source_map", {})
        with st.container(key="profile"):
            site = (f" · <a href='{esc(c['website'])}' target='_blank'>{esc(c['website'])} ↗</a>"
                    if c["website"] else "")
            label, cls = VERDICT_UI[c["verdict"]]
            st.markdown(f"<div class='p-kicker'>Company<span class='tag {cls}'>{label}</span></div>"
                        f"<div class='p-name'>{esc(c['display_name'])}</div>"
                        f"<div class='p-place'>{esc(c['display_city'])}, "
                        f"{COUNTRY_NAMES.get(c['country'], c['country'])}{site}</div>", unsafe_allow_html=True)
            t_sum, t_why, t_src = st.tabs(["Summary", "Why", "Sources"])

            with t_sum:
                if res:
                    what = res.get("what_they_do")
                    what_html = (f"<div class='check-what'>{esc(what['text'])} {source_chips(what['sources'], smap)}</div>"
                                 if what else "<div class='check-what'>Description withheld: it failed verification.</div>")
                    top = f"<div>{verdict_pills(res)}</div>{what_html}"
                else:
                    top = ("<div class='p-status'><b>Not yet checked by AI.</b> Whether this is a venture-style startup "
                           "with AI at its core hasn't been judged yet. The facts below come from EU records.</div>")
                founded = (res or {}).get("founded_year", "unknown")
                founded = founded if founded not in ("", "unknown") else "unknown"
                spin = (res or {}).get("spinout_of") or "not stated"
                grid = [("Founded", founded), ("Spin-out of", spin),
                        ("EU funding", fmt_eur(c["total_ec_contribution"])), ("EU projects", int(c["n_projects"])),
                        ("In EU research since", c["first_year"] or "unknown"),
                        ("EIC Accelerator", "Winner" if c["eic_accelerator"] else "No"),
                        ("University partners", int(c["n_unis"])),
                        ("Country", COUNTRY_NAMES.get(c["country"], c["country"]))]
                grid_html = "".join(f"<div class='fact'><div class='k'>{k}</div><div class='v'>{esc(v)}</div></div>"
                                    for k, v in grid)
                lede = " ".join(f"{esc(s)}<sup>{n_}</sup>" for s, n_ in memo_lede(c["display_name"], facts))
                st.markdown(f"{top}<div class='facts'>{grid_html}</div>"
                            f"<div class='lede-small'>From EU records: {lede} <i>(numbers refer to the Sources tab)</i></div>",
                            unsafe_allow_html=True)

            with t_why:
                if res:
                    startup = "".join(render_reason(r, smap) for r in res["startup_reasons"])
                    ai = "".join(render_reason(r, smap) for r in res["ai_reasons"])
                    st.markdown(
                        f"<div>{verdict_pills(res)}</div>"
                        f"<div class='check-h'>Why startup: {VERDICT_WORDS[res['is_startup']].lower()}</div>"
                        f"<ul class='reasons'>{startup or '<li>No verified reason.</li>'}</ul>"
                        f"<div class='check-h'>Why AI at the core: {VERDICT_WORDS[res['ai_core']].lower()}</div>"
                        f"<ul class='reasons'>{ai or '<li>No verified reason.</li>'}</ul>"
                        + integrity_line(res, c["check_model"], c["checked_at"]), unsafe_allow_html=True)
                else:
                    st.markdown("<div class='p-status'>No AI judgement yet, so there are no reasons to show. "
                                "The Sources tab lists everything we know from EU records.</div>",
                                unsafe_allow_html=True)

            with t_src:
                pages = [(k, v) for k, v in smap.items() if k.startswith("W")]
                web = "".join(f"<li><a href='{esc(v['url'])}' target='_blank'>{esc(v['url'])} ↗</a></li>" for _, v in pages)
                notes = (f"<div class='notes-h' style='margin-top:0'>// Company web pages read by the AI ({len(pages)})</div>"
                         f"<ol class='notes'>{web}</ol>" if pages else "")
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
                    if rest:
                        notes += (f"<details class='more'><summary>+ Show {len(rest)} more</summary>"
                                  "<ol class='notes'>" + "".join(item(f) for f in rest) + "</ol></details>")
                if facts:
                    notes += f"<div class='footer'>EU records retrieved {esc(facts[0]['retrieved_at'])}</div>"
                st.markdown(notes, unsafe_allow_html=True)

reports = sorted((ROOT / "reports").glob("data_quality_*.md"))
if reports:
    first = reports[-1].read_text(encoding="utf-8").splitlines()[2] if reports[-1].stat().st_size else ""
    quality = "PASS" if "Overall: PASS" in first else "FAIL" if "FAIL" in first else "unknown"
    st.markdown(f"<div class='footer'>Data quality: <b>{quality}</b> · latest automated report "
                f"{esc(reports[-1].stem.removeprefix('data_quality_'))} (reports/{esc(reports[-1].name)})</div>",
                unsafe_allow_html=True)
st.markdown("<div class='footer'>Source: CORDIS, © European Union, CC BY 4.0 (cordis.europa.eu). "
            "Filtered, merged and annotated by scoured. Company-level data only. "
            "Type: Geist by Vercel, SIL Open Font License.</div>",
            unsafe_allow_html=True)
