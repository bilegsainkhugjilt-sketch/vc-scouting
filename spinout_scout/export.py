"""Data for the public web app (D64): one JSON file the fast front end reads.

    .venv\\Scripts\\python.exe -m spinout_scout.export      # free; rebuilds the demo copy, writes site/data/companies.json

Why a file instead of a live app: the public demo shows a fixed snapshot anyway, so the Python engine does all
the work once and the web page only displays the result. It loads instantly, never sleeps and hosts for free.

Privacy: it reads the public demo copy (demo.py, D56), not the working database, so the same rules apply:
person names redacted, no full web pages, company-level data only. The words come from companies.py and
present.py, the same code the Streamlit back office uses, so both show identical claims.
"""
import datetime as dt
import json
import sqlite3

from spinout_scout import companies as co
from spinout_scout.check.sectors import SECTORS
from spinout_scout.db import DEMO_DB, ROOT
from spinout_scout.present import AI_READING, AI_READING_NOTE, COUNTRY_NAMES, fmt_eur, pretty_fact, why_items

OUT = ROOT / "site" / "data" / "companies.json"
VERDICT = "{{VERDICT}}"  # the memo's verdict line; the page fills it in, so an analyst's own call shows there
WORDS = {"yes": "Yes", "no": "No", "unclear": "Unclear"}


def chips(ids: list[str], smap: dict) -> list[dict]:
    """A reason's sources: T1 = official EU records, T2 = the company's own website or a university register."""
    out = []
    for sid in ids:
        src = smap.get(sid)
        if src:
            label, tier = {"web_home": ("homepage", 2), "web_about": ("about page", 2)}.get(src.get("kind"), ("CORDIS", 1))
            out.append({"label": label, "tier": tier, "url": src["url"]})
    return out


def how(res: dict, model: str, checked_at: str) -> dict:
    """Everything behind the plain answer: both questions, every reason with its quote and sources."""
    smap = res.get("source_map", {})
    reasons = lambda key: [{"text": r["text"], "basis": r.get("basis", ""), "quote": r.get("quote") or "",  # noqa: E731
                            "sources": chips(r["sources"], smap)} for r in res[key]]
    v = res.get("verification", {})
    shown = v.get("verified", 1 + len(res["startup_reasons"]) + len(res["ai_reasons"]))
    note = f"{shown} statements shown, each checked against its source."
    if v.get("quarantined"):
        note += f" {v['quarantined']} more failed verification and were withheld."
    return {"startup": WORDS[res["is_startup"]], "ai": WORDS[res["ai_core"]],
            "startup_reasons": reasons("startup_reasons"), "ai_reasons": reasons("ai_reasons"),
            "note": f"{note} Judged by Claude ({model}) on {str(checked_at)[:10]}."}


def facts_grouped(facts: list[dict]) -> list[dict]:
    return [{"heading": heading, "items": [{"text": pretty_fact(f["value"]), "url": f["source_url"],
                                             "source": f["source_name"]} for f in facts if f["claim_type"] == key]}
            for key, heading in co.CLAIM_HEADINGS.items() if any(f["claim_type"] == key for f in facts)]


def funding_short(line: str) -> str:
    """The table's one-glance version of the funding line; the panel keeps the full sentence."""
    if not line:
        return ""
    if line.startswith("None found"):
        return "None found"
    if line.startswith("A round was reported"):
        return "Unconfirmed"
    return " · ".join(line.split(" · ")[:2])  # stage and amount


def company(c, db: str, today: str) -> dict:
    facts = co.load_evidence(db, c["org_id"])
    res = json.loads(c["result_json"]) if c["checked"] else None
    smap = (res or {}).get("source_map", {})
    heading, items = why_items(res, facts, bool(c["eic_accelerator"])) if res else ("", [])
    what = (res or {}).get("what_they_do") or {}
    site = co.site_of(c, res)
    num = lambda x: float(x) if x == x and x is not None else 0.0  # noqa: E731  (NaN -> 0)
    return {
        "id": c["org_id"], "name": c["short_name"], "legal": c["display_name"], "place": c["place"],
        "country": c["country"], "website": site,
        "site_label": site.split("//")[-1].strip("/").removeprefix("www.") if site else "",
        "sectors": [k for k in c["sectors"].split(",") if k in SECTORS and k != "other"],
        "teaser": c["teaser"] or "", "verdict": c["ai_verdict"], "eic": bool(c["eic_accelerator"]),
        "founded": co.founded_of(res),
        "founded_url": next((smap[s]["url"] for s in (res or {}).get("founded_sources", []) if s in smap), ""),
        "funding": c["funding"] or "", "funding_short": funding_short(c["funding"] or ""), "funding_url": c["f_source"] if c["f_verified"] == 1 and c["f_source"] else "",
        "eu_funding": fmt_eur(c["total_ec_contribution"]), "eu_funding_num": num(c["total_ec_contribution"]),
        "eu_since": co.eu_since(c),
        "what": {"text": what.get("text", ""), "urls": [smap[s]["url"] for s in what.get("sources", []) if s in smap]},
        "why": {"heading": heading, "items": items},
        "how": how(res, c["check_model"], c["checked_at"]) if res else None,
        "facts": facts_grouped(facts),
        "memo": co.memo(c, res, facts, VERDICT, today),
    }


def build(db=DEMO_DB, out=OUT) -> dict:
    today = dt.date.today().isoformat()
    df = co.load_companies(str(db))
    seed = co.seed_list(df)
    seed = seed.assign(_rank=seed["ai_verdict"].map(co.VERDICT_RANK)).sort_values(
        ["_rank", "eic_accelerator", "first_year", "total_ec_contribution"], ascending=[True, False, False, False])
    with sqlite3.connect(db) as conn:
        stmts = verified = 0
        for (rj,) in conn.execute("SELECT result_json FROM startup_checks"):
            v = json.loads(rj).get("verification") or {}
            if v.get("rules", 1) >= 2:
                stmts += v.get("statements", 0)
                verified += v.get("verified", 0)
        # all DACH companies in EU research: the slim public copy stores this count (D65), as it keeps only the tracked ones
        has_meta = conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'meta'").fetchone()
        row = conn.execute("SELECT value FROM meta WHERE key = 'eu_companies'").fetchone() if has_meta else None
        eu_companies = int(row[0]) if row else conn.execute(
            "SELECT COUNT(*) FROM candidates WHERE org_id NOT LIKE '%:%'").fetchone()[0]
    counts = seed["ai_verdict"].value_counts().to_dict()
    data = {
        "meta": {"built": today, "seed": len(seed), "eu_companies": eu_companies,
                 "checked": int(seed["checked"].sum()), "statements": stmts, "verified": verified,
                 **{k: int(counts.get(k, 0)) for k in co.VERDICT_WORD},
                 "verdict_words": co.VERDICT_WORD, "sectors": {k: v for k, v in SECTORS.items() if k != "other"},
                 "countries": COUNTRY_NAMES, "ai_reading": AI_READING, "ai_reading_note": AI_READING_NOTE},
        "companies": [company(c, str(db), today) for _, c in seed.iterrows()],
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return data["meta"]


def main() -> None:
    from spinout_scout import demo
    from spinout_scout.db import DEFAULT_DB
    if DEFAULT_DB.exists():  # refresh the public copy first, so the export never lags the working database
        demo.main()
    meta = build()
    print(f"Wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size / 1e6:.1f} MB): {meta['seed']} companies, "
          f"{meta['shortlisted']} shortlisted, {meta['unclear']} unclear, {meta['rejected']} not a fit, "
          f"{meta['unchecked']} not checked yet.")


if __name__ == "__main__":
    main()
