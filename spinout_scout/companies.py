"""The company list as the tools show it (D64): one place that reads the database and works out names, places,
one-liners, verdicts and the first-screen memo.

Used by the Streamlit back office (app/main.py) and by the public web app's data export (spinout_scout/export.py),
so both always show the same companies with the same words. No new claims are made here: everything comes from
the database, and the wording rules live in present.py.
"""
import sqlite3

import pandas as pd

from spinout_scout.check.sectors import SECTORS
from spinout_scout.present import (COUNTRY_NAMES, brand_name, first_sentence, fmt_eur, full_name, funding_line,
                                   memo_markdown, pretty_name, why_items)

CLAIM_ORDER = {"university_spinoff": 0, "eic_accelerator": 1, "eu_grant": 2, "university_partner": 3}
CLAIM_HEADINGS = {"university_spinoff": "University spin-off register", "eic_accelerator": "EIC Accelerator",
                  "eu_grant": "EU research grants", "university_partner": "University partners"}
VERDICT_WORD = {"shortlisted": "Shortlisted", "unclear": "Unclear", "rejected": "Not a fit",
                "unchecked": "Not checked yet"}
VERDICT_RANK = {"shortlisted": 0, "unclear": 1, "unchecked": 2, "rejected": 3}


def load_companies(db_path: str) -> pd.DataFrame:
    """Every candidate company with its latest AI check, one-liner, sectors and funding round."""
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
    df["ai_verdict"] = [verdict_of(r) for _, r in df.iterrows()]
    return df


def seed_list(df: pd.DataFrame) -> pd.DataFrame:
    """The companies the tool shows: university-linked, recent, AI (the seed list, D16, plus the registers)."""
    return df[(df["university_linked"] == 1) & (df["recent"] == 1) & (df["ai_tagged"] == 1)]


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


def verdict_of(row) -> str:
    """Shortlisted = the AI judged it a startup AND AI is core; rejected = at least one clear 'no'."""
    if not row["checked"]:
        return "unchecked"
    if row["is_startup"] == "yes" and row["ai_core"] == "yes":
        return "shortlisted"
    if "no" in (row["is_startup"], row["ai_core"]):
        return "rejected"
    return "unclear"


def site_of(c, res: dict | None) -> str:
    return c["website"] or next((v["url"] for v in (res or {}).get("source_map", {}).values()
                                 if v.get("kind") == "web_home"), "")


def founded_of(res: dict | None) -> str:
    year = (res or {}).get("founded_year") or ""
    return year if year not in ("", "unknown") else ""


def sector_names(c) -> list[str]:
    return [SECTORS[k] for k in c["sectors"].split(",") if k in SECTORS and k != "other"]


def eu_since(c) -> str:
    return c["first_year"] if isinstance(c["first_year"], str) and c["first_year"] else ""


def memo(c, res: dict | None, facts: list[dict], verdict: str, today: str) -> str:
    """D52: the one-page first-screen memo, built only from what the company panel shows."""
    smap = (res or {}).get("source_map", {})
    heading, items = why_items(res, facts, bool(c["eic_accelerator"])) if res else ("", [])
    web = [(("homepage" if v.get("kind") == "web_home" else "about page"), v["url"])
           for v in smap.values() if str(v.get("kind", "")).startswith("web_")]
    eu = [("EU record", f["source_url"]) for f in facts if f["claim_type"] in ("eic_accelerator", "eu_grant")][:8]
    what = (res or {}).get("what_they_do") or {}
    return memo_markdown(dict(
        name=c["short_name"], legal=c["display_name"], place=c["place"], website=site_of(c, res),
        sector=" / ".join(sector_names(c)), verdict=verdict, one_liner=c["teaser"], what=what.get("text", ""),
        what_sources=[smap[s]["url"] for s in what.get("sources", []) if s in smap],
        why_heading=heading, why_items=items, founded=founded_of(res),
        founded_source=next((smap[s]["url"] for s in (res or {}).get("founded_sources", []) if s in smap), ""),
        funding=c["funding"], funding_source=c["f_source"] if c["f_verified"] == 1 else "",
        eu_funding=fmt_eur(c["total_ec_contribution"]), eu_since=eu_since(c), eic=bool(c["eic_accelerator"]),
        sources=web + eu, checked_on=str(c["checked_at"] or "")[:10], today=today))
