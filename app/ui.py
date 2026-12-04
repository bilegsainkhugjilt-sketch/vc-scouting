"""Shared look for every page: colours (light/dark), fonts, widget styling and the top bar.

Used by app/main.py (explore companies) and app/pages/label.py (hand-labelling).
"""
import html
import os
from pathlib import Path

import streamlit as st

from spinout_scout.db import is_public
from spinout_scout.present import wave_keyframes

BLUE = "#2E6BFF"  # the brand's one colour: only the full stop in "scoured." (D38)
SANS = "'Geist', 'Segoe UI', Arial, sans-serif"
MONO = "'Geist Mono', Consolas, monospace"
# Where the brand in the top bar leads: the landing page (site/). Set SCOURED_LANDING_URL once it is hosted.
LANDING_URL = os.environ.get("SCOURED_LANDING_URL", "http://localhost:8600")
# The "s." logo (D39), made by scripts/make_logo.py: the browser-tab icon, and the top bar's logo.
# The top-bar version takes its colours from CSS variables, so it turns white in dark mode.
BRAND_DIR = Path(__file__).resolve().parent / "static" / "brand"
ICON = BRAND_DIR / "favicon-64.png"
S_MARK = (BRAND_DIR / "s-mark-themed.svg").read_text(encoding="utf-8")
# Hovering the wordmark sends a wave over its letters, left to right and back, while the mouse stays (D44)
WAVE_CSS, WAVE_MS = wave_keyframes("bw", 8, step=70, half=150, pause=420, lift="-0.2em")
BRAND_LETTERS = "".join(
    f'<span class="wl" style="animation-name:bw{i};{"color:var(--brand-dot)" if ch == "." else ""}">{ch}</span>'
    for i, ch in enumerate("scoured."))

# Two palettes: every colour on the page is a named variable, so switching theme swaps one dictionary.
# Monochrome (D38): the accent is ink in light mode and paper in dark mode; on_accent is the text on it.
THEMES = {
    "Light": dict(bg="#FFFFFF", dot="#ECECE8", text="#0B0B0C", soft="#3A3A3F", muted="#6E6E74", line="#E4E4E0",
                  hover="#C9C9C4", card="#FFFFFF", panel="#F4F4F2", panel_line="transparent", inset="#FFFFFF",
                  bar="#FFFFFF", bar_line="#E4E4E0", t2_bg="#0B0B0C", t2_fg="#FFFFFF", t3_bg="#F4F4F2",
                  t3_fg="#0B0B0C", t3_line="transparent", eic_bg="#0B0B0C", eic_fg="#FFFFFF", link="#0B0B0C",
                  accent="#0B0B0C", on_accent="#FFFFFF", sel_soft="#BDBDBD", edge="#D6D6D1",
                  footer="#9A9AA0", toggle_off="rgba(11, 11, 12, 0.2)"),
    "Dark": dict(bg="#000000", dot="#1C1C20", text="#F2F2EE", soft="#C9C9C4", muted="#8B8B92", line="#232327",
                 hover="#3A3A40", card="#0E0E10", panel="#0E0E10", panel_line="#232327", inset="#16161A",
                 bar="#0E0E10", bar_line="#232327", t2_bg="#F2F2EE", t2_fg="#000000", t3_bg="#0E0E10",
                 t3_fg="#F2F2EE", t3_line="#232327", eic_bg="#F2F2EE", eic_fg="#000000", link="#F2F2EE",
                 accent="#F2F2EE", on_accent="#000000", sel_soft="#55555A", edge="#38383E",
                 footer="#5E5E66", toggle_off="#3A3A40"),
}



def apply_theme() -> str:
    """Pick light or dark (remembered in ?theme=), write the palette as CSS variables and the shared styles.
    Returns the chosen theme name."""
    # Theme choice: remembered in the page address (?theme=dark), so a refresh or a shared link keeps it.
    _default = "Dark" if st.query_params.get("theme") == "dark" else "Light"
    theme = st.session_state.get("theme_choice") or st.session_state.get("theme_last") or _default
    st.session_state["theme_choice"] = st.session_state["theme_last"] = theme  # also undoes a "deselect" click
    st.query_params["theme"] = theme.lower()
    pal = THEMES[theme]
    css_vars = ";".join(f"--{k.replace('_', '-')}:{v}" for k, v in pal.items())

    st.markdown(f"<style>:root{{{css_vars};--brand-dot:{BLUE};--sans:{SANS};--mono:{MONO};"
                f"--wave-ms:{WAVE_MS}ms}}" + chr(10) + f"{WAVE_CSS}</style>",
                unsafe_allow_html=True)
    st.markdown("""
    <style>
      @font-face { font-family: 'Geist'; src: url('/app/static/fonts/Geist-Variable.woff2') format('woff2');
                   font-weight: 100 900; font-display: swap; }
      @font-face { font-family: 'Geist Mono'; src: url('/app/static/fonts/GeistMono-Variable.woff2') format('woff2');
                   font-weight: 100 900; font-display: swap; }
      html, body, [class*="css"], .stApp, button, input, textarea { font-family: var(--sans); }
      .stApp { background-color: var(--bg); color: var(--text); }
      header[data-testid="stHeader"] { background: transparent; }
      .block-container { padding-top: 1.6rem; padding-bottom: 4rem; max-width: 1200px; }

      /* Streamlit widgets follow the chosen palette */
      label p, [data-testid="stWidgetLabel"] p, [data-testid="stMarkdownContainer"] p { color: var(--text); }
      [data-baseweb="input"], [data-baseweb="input"] > div, [data-baseweb="base-input"], .stApp input {
          background-color: var(--card) !important; color: var(--text) !important; border-color: var(--line) !important; }
      .stApp input::placeholder { color: var(--muted) !important; }
      [data-baseweb="select"] > div { background-color: var(--card) !important; color: var(--text) !important;
          border-color: var(--line) !important; }
      [data-baseweb="select"] svg { fill: var(--text); }
      [data-baseweb="popover"] ul, [data-baseweb="popover"] li { background-color: var(--card) !important; color: var(--text) !important; }
      [data-testid="stExpander"] details { background: var(--card); border: 1px solid var(--line); border-radius: 12px; }
      [data-testid="stExpander"] summary, [data-testid="stExpander"] summary p { color: var(--text); }
      /* Streamlit paints an open or hovered expander header with the light theme's grey and keeps it pinned
         while scrolling: in dark mode that hid the text. Pin it to our palette in every state. */
      [data-testid="stExpander"] summary, [data-testid="stExpander"] summary:hover,
      [data-testid="stExpander"] summary:focus, [data-testid="stExpander"] summary:focus-visible,
      [data-testid="stExpander"] details[open] > summary { background: var(--card) !important; color: var(--text) !important; }
      [data-testid="stExpander"] summary *, [data-testid="stExpander"] summary:hover * { color: var(--text) !important; }
      [data-testid="stExpander"] summary:hover p { text-decoration: underline; text-underline-offset: 3px; }
      .stButton > button { background: var(--card); color: var(--text); border: 1px solid var(--line); border-radius: 10px; }
      [data-testid="stButtonGroup"] button { background: var(--card); color: var(--text); border-color: var(--line); }
      [data-testid="stPopover"] button, [data-testid="stPopoverButton"] { background: var(--card) !important;
          color: var(--text) !important; border-color: var(--line) !important; }
      [data-testid="stPopover"] button p, [data-testid="stPopover"] button span { color: var(--text) !important; }
      [data-testid="stPopoverBody"] { background: var(--card); color: var(--text); }
      [data-testid="stCheckbox"] label:has(input:not(:checked)) > div:first-of-type { background: var(--toggle-off); }

      /* top bar: white in light mode, near-black in dark mode */
      [class*="st-key-topbar"] { background: var(--bar); border: 1px solid var(--bar-line); border-radius: 14px;
          padding: 0.55rem 0.7rem 0.55rem 1.1rem; }
      .brand { display: flex; align-items: center; gap: 0.65rem; font-size: 1.25rem; font-weight: 500;
               letter-spacing: -0.03em; color: var(--text) !important; text-decoration: none !important; }
      .brand-logo { display: inline-flex; width: 28px; height: 28px; flex: 0 0 auto; transition: transform .2s;
                    --mark-tile: var(--text); --mark-ink: var(--bg); }
      .brand-logo svg { width: 100%; height: 100%; }
      a.brand:hover .brand-logo { transform: rotate(-8deg); }
      .wordmark-sm .wl { display: inline-block; animation-duration: 0s; }
      a.brand:hover .wordmark-sm .wl { animation-duration: var(--wave-ms); animation-iteration-count: infinite;
          animation-timing-function: cubic-bezier(.45, 0, .55, 1); }
      .topbar-tag { font-family: var(--mono); font-size: 0.74rem; color: var(--muted); letter-spacing: 0.05em;
                    text-align: right; }
      .topbar-cta { display: inline-block; background: var(--accent); color: var(--on-accent); border-radius: 9px;
                    padding: 0.5rem 1rem; font-weight: 500; font-size: 0.9rem; white-space: nowrap; }
      [class*="st-key-topbar"] [data-testid="stButtonGroup"] { justify-content: flex-end; }
      [class*="st-key-topbar"] [data-testid="stPageLink"] a { padding: 0.25rem 0.5rem; border-radius: 8px; }
      [class*="st-key-topbar"] [data-testid="stPageLink"] a span, [class*="st-key-topbar"] [data-testid="stPageLink"] a p {
          color: var(--text); font-weight: 500; }
      /* the page you're on: a filled tab (ink in light mode, paper in dark mode), not a disabled link */
      [class*="st-key-topbar"] [data-testid="stPageLink"] a:hover { background: var(--panel); }
      [class*="st-key-nav-on"] [data-testid="stPageLink"] a,
      [class*="st-key-nav-on"] [data-testid="stPageLink"] a:hover { background: var(--accent); cursor: default; }
      [class*="st-key-nav-on"] [data-testid="stPageLink"] a span,
      [class*="st-key-nav-on"] [data-testid="stPageLink"] a p { color: var(--on-accent) !important; }
      @media (max-width: 1000px) {
        .topbar-tag { display: none; }
        .topbar-cta { font-size: 0.8rem; padding: 0.45rem 0.7rem; }
      }

      /* hero */
      .eyebrow { font-family: var(--mono); font-size: 0.78rem; letter-spacing: 0.12em; text-transform: uppercase;
                 color: var(--accent); margin: 4rem 0 1rem 0; }
      .hero { font-size: clamp(2.6rem, 5.2vw, 4.6rem); line-height: 1; font-weight: 500;
              letter-spacing: -0.045em; color: var(--text); margin: 0; max-width: 15ch; }
      .sub { font-size: 1.2rem; line-height: 1.55; color: var(--soft); letter-spacing: -0.015em; max-width: 38rem;
             margin: 1.4rem 0 2.6rem 0; }
      .tiles { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; margin-bottom: 3.2rem; }
      .tile { border-radius: 16px; padding: 1.4rem 1.5rem 1.3rem 1.5rem; min-height: 150px; display: flex;
              flex-direction: column; justify-content: space-between; }
      .tile .num { font-family: var(--mono); font-size: clamp(2.2rem, 4vw, 3.3rem); line-height: 1; letter-spacing: -0.04em; }
      .tile .lab { font-size: 0.95rem; letter-spacing: -0.01em; line-height: 1.4; }
      .tile-blue { background: var(--accent); color: var(--on-accent); }
      .tile-black { background: var(--t2-bg); color: var(--t2-fg); }
      .tile-grey { background: var(--t3-bg); color: var(--t3-fg); border: 1px solid var(--t3-line); }
      .tile-grey .lab { color: var(--muted); }

      /* filters */
      .stats { font-family: var(--mono); font-size: 0.78rem; color: var(--muted); letter-spacing: 0.03em;
               margin: 1.2rem 0 1.6rem 0; padding-bottom: 1rem; border-bottom: 1px solid var(--line); }
      .stats b { color: var(--text); font-weight: 500; }

      /* company cards (left column) */
      [class*="st-key-cardlist"] { gap: 12px; }
      [class*="st-key-card-"] { background: var(--card); border: 1px solid var(--line); border-radius: 14px;
          padding: 1rem 1.2rem 1.05rem 1.2rem; gap: 0.35rem;
          height: auto !important; min-height: 0 !important; flex: 0 0 auto !important; }
      [class*="st-key-card-"]:hover { border-color: var(--hover); }
      [class*="st-key-card-sel-"] { background: var(--accent); border-color: var(--accent); }
      [class*="st-key-card-"] [data-testid="stElementContainer"],
      [class*="st-key-card-"] [data-testid="stMarkdown"],
      [class*="st-key-card-"] [data-testid="stMarkdown"] > div { height: auto !important; margin: 0 !important; }
      [class*="st-key-card-"] [data-testid="stMarkdownContainer"],
      [class*="st-key-profile"] [data-testid="stMarkdown"] { margin-bottom: 0 !important; }
      [class*="st-key-card-"] button { border: none; background: transparent; padding: 0; min-height: 0;
          color: var(--text); justify-content: flex-start; }
      [class*="st-key-card-"] button, [class*="st-key-card-"] button div,
      [class*="st-key-card-"] button p { white-space: normal; text-align: left; width: 100%; color: var(--text);
          font-size: 1.1rem; font-weight: 500; letter-spacing: -0.02em; line-height: 1.3; }
      [class*="st-key-card-"] button:hover, [class*="st-key-card-"] button:focus,
      [class*="st-key-card-"] button:hover p { background: transparent; color: var(--accent); }
      [class*="st-key-card-sel-"] button, [class*="st-key-card-sel-"] button p,
      [class*="st-key-card-sel-"] button:hover p { color: var(--on-accent); }
      .card-meta { font-family: var(--mono); font-size: 0.76rem; color: var(--muted); letter-spacing: 0.01em; line-height: 1.7; }
      [class*="st-key-card-sel-"] .card-meta { color: var(--sel-soft); }
      .tag { display: inline-block; font-family: var(--mono); font-size: 0.66rem; letter-spacing: 0.06em;
             text-transform: uppercase; padding: 0 0.45rem; border-radius: 5px; margin-left: 0.45rem; line-height: 1.7; }
      .tag-eic { color: var(--text); border: 1px solid var(--text); }
      .tag-ai { background: var(--accent); color: var(--on-accent); }
      [class*="st-key-card-sel-"] .tag-eic { color: var(--on-accent); border-color: var(--on-accent); }

      /* profile (right column) */
      [class*="st-key-profile"] { background: var(--panel); border: 1px solid var(--panel-line); border-radius: 18px;
          padding: 2.2rem 2.4rem 1.8rem 2.4rem; position: sticky; top: 1rem; }
      .p-kicker { font-family: var(--mono); font-size: 0.72rem; letter-spacing: 0.12em; text-transform: uppercase;
                  color: var(--muted); }
      .p-name { font-size: 2.4rem; line-height: 1.04; font-weight: 500; letter-spacing: -0.045em; color: var(--text);
                margin: 0.7rem 0 0.5rem 0; }
      .p-place { font-family: var(--mono); font-size: 0.78rem; color: var(--muted); margin-bottom: 1.6rem; }
      .p-place a { color: var(--link); text-decoration: none; }
      .p-lede { font-size: 1.14rem; line-height: 1.7; color: var(--text); letter-spacing: -0.015em; }
      .p-lede sup, .notes sup { font-family: var(--mono); color: var(--accent); font-size: 0.62em; margin-left: 2px;
                                white-space: nowrap; }
      .p-status { font-size: 0.86rem; line-height: 1.5; color: var(--soft); background: var(--inset); border-radius: 12px;
                  padding: 0.8rem 1rem; margin: 1.6rem 0 0.6rem 0; }
      .p-status b { color: var(--text); font-weight: 500; }
      .notes-h { font-family: var(--mono); font-size: 0.7rem; letter-spacing: 0.12em; text-transform: uppercase;
                 color: var(--accent); margin: 2rem 0 0.6rem 0; }
      .notes { list-style: none; padding: 0; margin: 0; font-size: 0.88rem; line-height: 1.5; color: var(--soft); }
      .notes li { padding: 0.6rem 0; border-bottom: 1px solid var(--line); }
      .notes .n { display: inline-block; min-width: 2.2rem; font-family: var(--mono); color: var(--muted); }
      .notes a { font-family: var(--mono); font-size: 0.74rem; color: var(--link); text-decoration: none; white-space: nowrap; }
      .notes a:hover { text-decoration: underline; }
      details.more summary { font-family: var(--mono); font-size: 0.74rem; color: var(--muted); cursor: pointer;
                             padding: 0.6rem 0; list-style: none; }
      details.more summary:hover { color: var(--accent); }
      .footer { font-family: var(--mono); font-size: 0.72rem; color: var(--footer); margin-top: 2.4rem; }

      /* AI startup check */
      .tag-no { border: 1px solid var(--hover); color: var(--muted); }
      .tag-unclear { border: 1px dashed var(--hover); color: var(--muted); }
      [class*="st-key-card-sel-"] .tag-no, [class*="st-key-card-sel-"] .tag-unclear { border-color: var(--sel-soft); color: var(--on-accent); }
      .check { background: var(--inset); border-radius: 14px; padding: 1.3rem 1.4rem 1.1rem 1.4rem; margin: 1.8rem 0 0.4rem 0; }
      .verdict { display: inline-block; font-family: var(--mono); font-size: 0.72rem; letter-spacing: 0.06em;
                 text-transform: uppercase; padding: 0.3rem 0.65rem; border-radius: 7px; margin: 0.6rem 0.4rem 0 0; }
      .v-yes { background: var(--accent); color: var(--on-accent); }
      .v-no { color: var(--soft); border: 1px solid var(--hover); }  /* one accent: yes = filled, no = outlined */
      .v-unclear { border: 1px dashed var(--hover); color: var(--soft); }
      .check-what { font-size: 1.02rem; line-height: 1.6; color: var(--text); margin: 1rem 0 0.4rem 0; }
      .check-fact { font-size: 0.9rem; color: var(--soft); margin: 0.2rem 0; }
      .check-h { font-family: var(--mono); font-size: 0.7rem; letter-spacing: 0.1em; text-transform: uppercase;
                 color: var(--muted); margin: 1.2rem 0 0.3rem 0; }
      .reasons { margin: 0; padding-left: 1.1rem; font-size: 0.9rem; line-height: 1.55; color: var(--text); }
      .reasons li { margin: 0.45rem 0; }
      .src { font-family: var(--mono); font-size: 0.68rem; color: var(--link); text-decoration: none; white-space: nowrap;
             border: 1px solid var(--line); border-radius: 5px; padding: 0 0.35rem; margin-left: 0.2rem; }
      .src:hover { border-color: var(--accent); }
      .quote { font-size: 0.85rem; font-style: italic; color: var(--muted); margin-top: 0.2rem;
               border-left: 2px solid var(--line); padding-left: 0.6rem; }
      .src b { font-weight: 600; margin-right: 0.15rem; }
      .stApp a.src, .stApp .notes a, .stApp .p-place a { color: var(--link) !important; }
      .basis { font-family: var(--mono); font-size: 0.62rem; letter-spacing: 0.06em; text-transform: uppercase;
               padding: 0 0.35rem; border-radius: 4px; margin-right: 0.3rem; vertical-align: 1px; }
      .basis-stated { background: var(--panel); color: var(--soft); border: 1px solid var(--line); }
      .basis-inferred { border: 1px dashed var(--hover); color: var(--muted); }
      .quote-inline { font-size: 0.85rem; font-style: italic; color: var(--muted); }
      .check-foot { font-size: 0.78rem; color: var(--muted); margin-top: 1.1rem; line-height: 1.5; }

      /* ---------- refined form controls (D44): thin outlines, soft corners, one filled action ---------- */
      [data-testid="stForm"] { border: 1px solid var(--edge) !important; border-radius: 16px !important;
          padding: 1.4rem 1.6rem 1.2rem 1.6rem !important; background: var(--card); }
      [data-baseweb="input"], [data-baseweb="textarea"], [data-baseweb="select"] > div {
          border: 1px solid var(--edge) !important; border-radius: 10px !important; box-shadow: none !important; }
      [data-baseweb="input"] > div, [data-baseweb="textarea"] > div, .stApp textarea { background: transparent !important; }
      [data-baseweb="input"]:hover, [data-baseweb="textarea"]:hover, [data-baseweb="select"] > div:hover {
          border-color: var(--hover) !important; }
      [data-baseweb="input"]:focus-within, [data-baseweb="textarea"]:focus-within,
      [data-baseweb="select"] > div:focus-within { border-color: var(--soft) !important;
          box-shadow: 0 0 0 3px color-mix(in srgb, var(--text) 8%, transparent) !important; }
      .stApp input, .stApp textarea { font-size: 0.95rem !important; }
      /* buttons: outlined by default, the main action filled (ink in light mode, paper in dark mode) */
      [data-testid^="stBaseButton-secondary"], [data-testid^="stBaseButton-tertiary"] {
          background: transparent !important; color: var(--text) !important; border: 1px solid var(--edge) !important;
          border-radius: 10px !important; padding: 0.45rem 1rem !important; font-weight: 500 !important; }
      [data-testid^="stBaseButton-secondary"]:hover:not(:disabled) { background: var(--panel) !important;
          border-color: var(--hover) !important; }
      [data-testid^="stBaseButton-secondary"]:disabled { opacity: 0.35 !important; }
      /* ...but the company names in the list are links, not buttons: no outline, no padding */
      [class*="st-key-card-"] [data-testid^="stBaseButton-secondary"],
      [class*="st-key-card-"] [data-testid^="stBaseButton-secondary"]:hover {
          border: none !important; padding: 0 !important; background: transparent !important; min-height: 0 !important; }
      [class*="st-key-card-sel-"] [data-testid^="stBaseButton-secondary"],
      [class*="st-key-card-sel-"] [data-testid^="stBaseButton-secondary"] * { color: var(--on-accent) !important; }
      [data-testid^="stBaseButton-primary"] { background: var(--accent) !important; color: var(--on-accent) !important;
          border: 1px solid var(--accent) !important; border-radius: 10px !important; padding: 0.5rem 1.3rem !important;
          font-weight: 500 !important; }
      [data-testid^="stBaseButton-primary"]:hover, [data-testid^="stBaseButton-primary"]:focus,
      [data-testid^="stBaseButton-primary"]:focus-visible, [data-testid^="stBaseButton-primary"]:active,
      [data-testid^="stBaseButton-primary"]:disabled { background: var(--accent) !important;
          border-color: var(--accent) !important; color: var(--on-accent) !important; }
      [data-testid^="stBaseButton-primary"] *, [data-testid^="stBaseButton-primary"]:disabled * {
          color: var(--on-accent) !important; }
      [data-testid^="stBaseButton-primary"]:hover { opacity: 0.86; transform: translateY(-1px); }
      [data-testid^="stBaseButton-primary"]:disabled { opacity: 0.55; }
      /* answer pills (Yes / No / Unclear): outlined, the chosen one filled */
      [data-testid="stForm"] [data-testid="stButtonGroup"] [role="radiogroup"] { gap: 0.6rem; flex-wrap: wrap; }
      [data-testid="stForm"] [data-testid="stButtonGroup"] button {
          border: 1px solid var(--edge) !important; border-radius: 12px !important; min-width: 10rem;
          min-height: 3rem; padding: 0 1.2rem !important; justify-content: flex-start !important;
          background: var(--card) !important; color: var(--text) !important; margin: 0 !important; }
      [data-testid="stForm"] [data-testid="stButtonGroup"] button p { font-size: 0.95rem !important; font-weight: 500; }
      [data-testid="stForm"] [data-testid="stButtonGroup"] button:hover { border-color: var(--hover) !important;
          background: var(--panel) !important; }
      [data-testid="stForm"] [data-testid="stButtonGroup"] button[aria-checked="true"] {
          background: var(--accent) !important; border-color: var(--accent) !important; color: var(--on-accent) !important; }
      [data-testid="stForm"] [data-testid="stButtonGroup"] button[aria-checked="true"] * { color: var(--on-accent) !important; }
      [data-testid="stForm"] [data-testid="stWidgetLabel"] p { font-size: 0.95rem; color: var(--text); font-weight: 500; }
      [data-testid="stForm"] [data-testid="stElementContainer"] { margin-bottom: 0.35rem; }
      [data-testid="stForm"] [data-baseweb="input"] { min-height: 2.9rem; }
      [data-testid="stForm"] [data-baseweb="input"] input { padding-left: 0.9rem !important; }

      /* ---------- smoothness (D43) ----------
         1. While a page redraws, Streamlit fades the old content to ~33% ("stale") and pops the new content
            in: that looked like a glitch. Keep everything fully visible until it is replaced. */
      [data-stale="true"], [data-stale="true"] * { opacity: 1 !important; transition: none !important; }
      /* 2. No flickering "Running..." indicator or coloured line at the top. */
      [data-testid="stStatusWidget"], [data-testid="stDecoration"] { display: none !important; }
      /* 3. A page that opens fades in softly instead of snapping into place. */
      @keyframes page-in { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: none; } }
      [data-testid="stMainBlockContainer"] { animation: page-in .45s cubic-bezier(.2, .8, .2, 1) both; }
      /* 4. Everything you hover or click changes gently, not instantly. */
      [class*="st-key-card-"], [class*="st-key-card-"] button, [class*="st-key-card-"] p, .card-desc, .card-meta,
      [data-testid="stPageLink"] a, [data-testid="stPageLink"] a *, .stButton > button, .src, .why a, .topbar-cta,
      [data-baseweb="input"], [data-baseweb="select"] > div, [data-testid="stExpander"] summary, .brand-logo {
          transition: background-color .25s ease, border-color .25s ease, color .25s ease, opacity .25s ease,
                      transform .25s cubic-bezier(.2, .8, .2, 1), box-shadow .25s ease !important; }
      [class*="st-key-card-"]:hover { transform: translateY(-1px); }
      [class*="st-key-card-sel-"] { box-shadow: 0 6px 24px rgba(0, 0, 0, .08); }
      [data-testid="stExpanderDetails"] { animation: page-in .3s ease both; }
      html { scroll-behavior: smooth; }
      @media (prefers-reduced-motion: reduce) {
        *, *::before, *::after { animation: none !important; transition: none !important; scroll-behavior: auto !important; }
      }
    </style>
    """, unsafe_allow_html=True)
    if theme == "Dark":
        # Streamlit draws its own widgets in the config's primaryColor (ink), which vanishes on black:
        # flip them to paper on black here.
        st.markdown("""
        <style>
          [data-testid="stCheckbox"] label[data-selected="true"] > div:first-of-type {
              background: var(--accent) !important; border-color: var(--accent) !important; }
          [data-testid="stCheckbox"] label[data-selected="true"] svg polyline { stroke: var(--on-accent) !important; }
          [data-testid="stRadioOption"] > div > div:first-child {
              background: transparent !important; border: 1px solid var(--muted) !important; }
          [data-testid="stRadioOption"][data-selected="true"] > div > div:first-child {
              background: var(--accent) !important; border-color: var(--accent) !important; }
          [data-testid="stRadioOption"][data-selected="true"] > div > div:first-child > div {
              background: var(--on-accent) !important; }
          [data-testid="stButtonGroup"] button[aria-checked="true"] { background: var(--hover) !important;
              color: var(--text) !important; }
          .react-aria-SelectionIndicator { background: var(--accent) !important; }
        </style>""", unsafe_allow_html=True)
    return theme


def esc(text) -> str:
    """Escape text from the data before putting it into HTML (the data comes from outside)."""
    return html.escape(str(text or ""))


def topbar(active: str) -> None:
    """Brand, page links, light/dark switch and the 'thesis search' teaser."""
    with st.container(key="topbar"):
        b1, b2, b3, b4, b5 = st.columns([2.0, 1.0, 1.15, 1.1, 1.75], vertical_alignment="center")
        b1.markdown(f'<a class="brand" href="{esc(LANDING_URL)}" target="_self" title="About scoured." aria-label="scoured. (about this tool)">'
                    f'<span class="brand-logo">{S_MARK}</span>'  # spans only: a <div> inside a link splits it
                    f'<span class="wordmark-sm" aria-hidden="true">{BRAND_LETTERS}</span></a>', unsafe_allow_html=True)
        pages = [(b2, "main.py", "explore", "Shortlist", ":material/travel_explore:")]
        if not is_public():  # D56: the hosted demo has no labelling page (it writes files on this machine)
            pages.append((b3, "pages/label.py", "label", "Label data", ":material/fact_check:"))
        for col, page, name, label, icon in pages:
            with col.container(key=f"nav-{'on' if active == name else 'off'}-{name}"):
                st.page_link(page, label=label, icon=icon)
        b4.segmented_control("Theme", ["Light", "Dark"], key="theme_choice", label_visibility="collapsed",
                             format_func=lambda t: ":material/light_mode:" if t == "Light" else ":material/dark_mode:")
        b5.markdown('<div style="text-align:right"><span class="topbar-cta">Thesis search · soon</span></div>',
                    unsafe_allow_html=True)
