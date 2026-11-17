"""Manual audit: sample 30 random records for Jun to check by hand against their sources.

Run from the project folder:
    .venv\\Scripts\\python.exe -m spinout_scout.quality.audit

Writes reports/audit_<date>.csv. Open it in Excel, follow each link, and fill the `correct` column with
yes / no (plus a note if no). The next quality report computes the error rate (target below 5%).
"""
import csv
import datetime as dt
import json
import random

from spinout_scout.db import DEFAULT_DB, connect
from spinout_scout.quality.report import REPORTS

SAMPLE = 30


def build_sample(conn, n: int = SAMPLE, seed: int | None = None) -> list[dict]:
    """Half official facts (tier 1), half verified AI statements (tier 5), so both kinds get audited."""
    rng = random.Random(seed)
    facts = [dict(kind="EU grant fact (tier 1)", company=r["name"], claim=r["value"], quote="", source_url=r["source_url"])
             for r in conn.execute("""SELECT o.name, e.value, e.source_url FROM evidence e
                                      JOIN organisations o USING (org_id)""")]
    ai = []
    for org, name, rj in conn.execute("SELECT s.org_id, o.name, s.result_json FROM startup_checks s "
                                      "JOIN organisations o USING (org_id)"):
        res = json.loads(rj)
        for r in [res.get("what_they_do"), *res.get("startup_reasons", []), *res.get("ai_reasons", [])]:
            if r:
                urls = [res["source_map"][s]["url"] for s in r["sources"] if s in res.get("source_map", {})]
                ai.append(dict(kind=f"AI statement (tier 5, {r.get('basis', 'unrated')})", company=name,
                               claim=r["text"], quote=r.get("quote", ""), source_url=" | ".join(urls)))
    half = n // 2
    picked = rng.sample(ai, min(half, len(ai)))
    picked += rng.sample(facts, min(n - len(picked), len(facts)))
    rng.shuffle(picked)
    return picked


def main() -> None:
    conn = connect(DEFAULT_DB)
    REPORTS.mkdir(exist_ok=True)
    path = REPORTS / f"audit_{dt.date.today().isoformat()}.csv"
    rows = build_sample(conn)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:  # utf-8-sig: Excel shows umlauts correctly
        w = csv.DictWriter(f, fieldnames=["n", "kind", "company", "claim", "quote", "source_url", "correct", "note"])
        w.writeheader()
        for i, r in enumerate(rows, start=1):
            w.writerow({"n": i, **r, "correct": "", "note": ""})
    print(f"Wrote {len(rows)} records to {path}. Fill 'correct' with yes/no, then run the quality report.")


if __name__ == "__main__":
    main()
