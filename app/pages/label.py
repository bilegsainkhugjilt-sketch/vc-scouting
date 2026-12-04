"""Labelling page: Jun's hand labels for the golden set and the audit sheet, one item at a time.

Opened from the top bar ("Label data"). Saves straight into golden/golden_set.csv and the latest
reports/audit_<date>.csv, so labels can also be opened in Excel. The AI's own verdicts are never shown
here, so the human labels stay independent (docs/backtest-and-quality-plan.md §2.6).
"""
import sys
from pathlib import Path
from urllib.parse import quote_plus, urlparse

import streamlit as st

APP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(APP.parent), str(APP)]  # project root (spinout_scout package) and app/ (ui.py)

from spinout_scout.present import pretty_name  # noqa: E402
from spinout_scout.quality.labels import (AUDIT_MIN, GOLDEN, GOLDEN_MIN, audit_done, check_audit,  # noqa: E402
                                          check_golden, golden_done, latest_audit, load, save_row)
from ui import ICON, apply_theme, esc, topbar  # noqa: E402

st.set_page_config(page_title="Label data · scoured.", page_icon=str(ICON), layout="wide")
apply_theme()
topbar("label")

from spinout_scout.db import is_public  # noqa: E402
if is_public():  # D56: labels are written to files on Jun's machine, so the hosted demo has no labelling page
    st.markdown("<div class='plain-note'>Labelling is part of the private research setup, not the public demo. "
                "Go back to the <a href='/' target='_self'>shortlist</a>.</div>", unsafe_allow_html=True)
    st.stop()

st.markdown("""
<style>
  .hero.small { font-size: clamp(2rem, 3.6vw, 3rem); max-width: none; }
  .item { background: var(--panel); border: 1px solid var(--panel-line); border-radius: 16px; padding: 1.4rem 1.6rem; }
  .item-name { font-size: 1.7rem; font-weight: 500; letter-spacing: -0.035em; color: var(--text); line-height: 1.1; }
  .item-meta { font-family: var(--mono); font-size: 0.78rem; color: var(--muted); margin: 0.35rem 0 1rem 0; }
  .links a { display: inline-block; font-family: var(--mono); font-size: 0.78rem; color: var(--link);
             border: 1px solid var(--line); background: var(--card); border-radius: 8px; padding: 0.3rem 0.7rem;
             margin: 0 0.4rem 0.4rem 0; text-decoration: none; }
  .links a:hover { border-color: var(--accent); }
  .claim { font-size: 1.1rem; line-height: 1.6; color: var(--text); margin: 0.4rem 0 0.6rem 0; }
  .quote { font-style: italic; color: var(--muted); border-left: 2px solid var(--line); padding-left: 0.7rem; margin-bottom: 0.8rem; }
  .hint { font-size: 0.85rem; color: var(--soft); line-height: 1.55; }
  .hint b { color: var(--text); font-weight: 500; }
  .form-hint { font-size: 0.88rem; color: var(--text); background: var(--panel); border-left: 2px solid var(--text);
               border-radius: 0 8px 8px 0; padding: 0.55rem 0.9rem; margin-top: 0.6rem; animation: page-in .25s ease both; }
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="eyebrow">// Hand labels · you are the ground truth</div>
<div class="hero small">Label data</div>
<div class="sub">Your answers are what the AI is measured against, so judge each item yourself, from public
sources. Unsure? Choose "unclear" or leave it empty: unknown beats a guess. Everything saves into the
same spreadsheet files, so you can stop and continue any time.</div>
""", unsafe_allow_html=True)

golden_fields, golden_rows = load(GOLDEN) if GOLDEN.exists() else ([], [])
audit_path = latest_audit()
audit_fields, audit_rows = load(audit_path) if audit_path else ([], [])
g_done = sum(golden_done(r) for r in golden_rows)
a_done = sum(audit_done(r) for r in audit_rows)

st.markdown(f"""
<div class="tiles">
  <div class="tile tile-blue"><div class="num">{g_done}/{len(golden_rows)}</div>
       <div class="lab">Golden-set companies labelled · minimum {GOLDEN_MIN}</div></div>
  <div class="tile tile-black"><div class="num">{a_done}/{len(audit_rows)}</div>
       <div class="lab">Audit statements checked · minimum {AUDIT_MIN}</div></div>
  <div class="tile tile-grey"><div class="num">{'✓' if g_done >= GOLDEN_MIN and a_done >= AUDIT_MIN else '…'}</div>
       <div class="lab">{'Minimums reached: tell Claude "labels done"' if g_done >= GOLDEN_MIN and a_done >= AUDIT_MIN
                         else 'Do the audit first: it is quicker'}</div></div>
</div>
""", unsafe_allow_html=True)


def first_open(rows, done) -> int:
    return next((i for i, r in enumerate(rows) if not done(r)), 0)


def nav(rows, done, key: str, label) -> int:
    """Previous / next buttons plus a jump list; returns the current row index."""
    if key not in st.session_state:
        st.session_state[key] = first_open(rows, done)
    c1, c2, c3 = st.columns([1, 4, 1], vertical_alignment="center")
    if c1.button("← Previous", key=f"{key}_prev", disabled=st.session_state[key] == 0):
        st.session_state[key] -= 1
        st.rerun()
    if c3.button("Next →", key=f"{key}_next", disabled=st.session_state[key] >= len(rows) - 1):
        st.session_state[key] += 1
        st.rerun()
    options = list(range(len(rows)))
    pick = c2.selectbox("Jump to", options, index=st.session_state[key], label_visibility="collapsed",
                        format_func=lambda i: f"{i + 1}. {label(rows[i])}{'  ✓' if done(rows[i]) else ''}",
                        key=f"{key}_jump_{st.session_state[key]}")
    if pick != st.session_state[key]:
        st.session_state[key] = pick
        st.rerun()
    return st.session_state[key]


CHOICE_WORDS = {"yes": "✓  Yes", "no": "✕  No", "unclear": "?  Unclear"}


def radio(label, options, saved, key, help=None, words=None):
    """One answer as large choice cards (Yes / No / Unclear); returns the stored lower-case value or None."""
    words = words or CHOICE_WORDS
    return st.segmented_control(label, options, key=key, help=help, selection_mode="single",
                                default=saved if saved in options else None, format_func=words.get)


def save(path, key, value, entry, problems, state_key, rows, done):
    if problems:
        st.markdown("".join(f"<div class='form-hint'>{esc(p)}</div>" for p in problems), unsafe_allow_html=True)
        return
    try:
        save_row(path, key, value, entry)
    except PermissionError:
        st.error(f"Couldn't save: {path.name} is open in Excel. Close it there, then click save again.")
        return
    st.toast("Saved")
    _, fresh = load(path)
    nxt = next((i for i in range(st.session_state[state_key] + 1, len(fresh)) if not done(fresh[i])), None)
    st.session_state[state_key] = nxt if nxt is not None else st.session_state[state_key]
    st.rerun()


tab_audit, tab_golden = st.tabs([f"Audit · {a_done}/{len(audit_rows)}", f"Golden set · {g_done}/{len(golden_rows)}"])

# ---------------------------------------------------------------- audit
with tab_audit:
    if not audit_rows:
        st.info("No audit sheet yet. Create one with: .venv\\Scripts\\python.exe -m spinout_scout.quality.audit")
    else:
        st.markdown("<div class='hint'><b>Your job:</b> open the source link and check whether it really supports "
                    "the statement. If there's a quote, find it on the page with <b>Ctrl+F</b>.</div>",
                    unsafe_allow_html=True)
        i = nav(audit_rows, audit_done, "a_idx", lambda r: pretty_name(r["company"]))
        r = audit_rows[i]
        links = "".join(f"<a href='{esc(u.strip())}' target='_blank'>Open source {k + 1} ↗</a>"
                        for k, u in enumerate(r["source_url"].split("|")) if u.strip())
        quote = f"<div class='quote'>“{esc(r['quote'])}”</div>" if r.get("quote") else ""
        st.markdown(f"<div class='item'><div class='item-meta'>Statement {r['n']} · {esc(r['kind'])}</div>"
                    f"<div class='item-name'>{esc(pretty_name(r['company']))}</div>"
                    f"<div class='claim'>{esc(r['claim'])}</div>{quote}<div class='links'>{links}</div></div>",
                    unsafe_allow_html=True)
        with st.form(f"audit_{r['n']}"):
            correct = radio("Does the source support this statement?", ["yes", "no"], r.get("correct"),
                            f"a_correct_{r['n']}", words={"yes": "✓  Yes, it does", "no": "✕  No, it doesn't"})
            note = st.text_input("What's wrong with it? (needed if you chose No)", value=r.get("note", ""),
                                 key=f"a_note_{r['n']}", placeholder="e.g. the page says 2018, not 2019")
            if st.form_submit_button("Save & next", type="primary"):
                entry = {"correct": correct or "", "note": note}
                save(audit_path, "n", r["n"], entry, check_audit(entry), "a_idx", audit_rows, audit_done)

# ---------------------------------------------------------------- golden set
with tab_golden:
    if not golden_rows:
        st.info("No golden set yet. Create it with: .venv\\Scripts\\python.exe -m spinout_scout.quality.golden")
    else:
        st.markdown("<div class='hint'><b>Your job:</b> judge the company yourself, like an analyst. Good places to "
                    "look: its homepage, the <b>Impressum</b> (legal page, linked at the bottom of German sites: "
                    "often shows founding details and owners), the about page, and the EU record. "
                    "<b>Don't look it up in scoured. first</b>: your answer must stay independent.</div>",
                    unsafe_allow_html=True)
        i = nav(golden_rows, golden_done, "g_idx", lambda r: pretty_name(r["company"]))
        r = golden_rows[i]
        site = r.get("website_we_use", "").strip()
        root = f"{urlparse(site).scheme}://{urlparse(site).netloc}" if site else ""
        links = (f"<a href='{esc(site)}' target='_blank'>Website ↗</a>" if site else "")
        links += (f"<a href='{esc(root)}/impressum' target='_blank'>Try Impressum ↗</a>" if root else "")
        links += (f"<a href='{esc(r['cordis_link'])}' target='_blank'>EU record ↗</a>" if r.get("cordis_link") else "")
        links += f"<a href='https://duckduckgo.com/?q={quote_plus(pretty_name(r['company']))}' target='_blank'>Web search ↗</a>"
        st.markdown(f"<div class='item'><div class='item-meta'>Company {i + 1} of {len(golden_rows)} · "
                    f"{esc(r['country'])}</div><div class='item-name'>{esc(pretty_name(r['company']))}</div>"
                    f"<div class='item-meta'>{esc(site) or 'no website on record'}</div>"
                    f"<div class='links'>{links}</div></div>", unsafe_allow_html=True)
        k = r["org_id"]
        with st.form(f"golden_{k}"):
            c1, c2 = st.columns(2)
            with c1:
                website_ok = radio("Is the website above really this company's own site?", ["yes", "no"],
                                   r.get("website_correct"), f"g_web_{k}")
                is_startup = radio("Is it a startup?", ["yes", "no", "unclear"], r.get("is_startup"), f"g_st_{k}",
                                   help="Yes = young, independent, building its own product, the kind a VC would "
                                        "invest in. No = consultancy, service firm, research office, branch of a "
                                        "bigger company, or an old established business.")
                ai_core = radio("Is AI at the core of its own product?", ["yes", "no", "unclear"], r.get("ai_core"),
                                f"g_ai_{k}", help="Yes only if AI or machine learning is central to what the "
                                                  "company itself sells. Taking part in an AI research project "
                                                  "doesn't count.")
            with c2:
                founded = st.text_input("Founding year (only if a source states it)", value=r.get("founded_year", ""),
                                        placeholder="e.g. 2019", key=f"g_year_{k}")
                spinout = st.text_input("Spin-off of which university or institute? (only if stated)",
                                        value=r.get("spinout_of", ""), placeholder="e.g. TU München", key=f"g_spin_{k}")
                sources = st.text_area("Links you used (one per line)",
                                       value=(r.get("source_urls") or "").replace(" | ", "\n"),
                                       placeholder="https://company.de/impressum", key=f"g_src_{k}", height=90)
            notes = st.text_input("Notes (anything odd: acquired, renamed, closed, unsure...)", value=r.get("notes", ""),
                                  key=f"g_notes_{k}")
            if st.form_submit_button("Save & next", type="primary"):
                entry = {"website_correct": website_ok or "", "is_startup": is_startup or "", "ai_core": ai_core or "",
                         "founded_year": founded, "spinout_of": spinout,
                         "source_urls": " | ".join(u.strip() for u in sources.splitlines() if u.strip()),
                         "notes": notes}
                save(GOLDEN, "org_id", k, entry, check_golden(entry), "g_idx", golden_rows, golden_done)
