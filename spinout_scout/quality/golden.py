"""Golden set: 25 companies Jun labels by hand. Used to measure the AI check's accuracy and as regression tests.

Run from the project folder (creates golden/golden_set.csv; never overwrites one that exists):
    .venv\\Scripts\\python.exe -m spinout_scout.quality.golden

Selection (reproducible, seed 7): 10 companies from the first trial (already checked by the AI) and 15 from
the newcomer / EIC group (checked next), so the set covers both the "established firm" and the
"likely startup" side.
"""
import csv
import random

from spinout_scout.check.startup import pick_group
from spinout_scout.db import DEFAULT_DB, ROOT, connect

GOLDEN_DIR = ROOT / "golden"
GOLDEN = GOLDEN_DIR / "golden_set.csv"
COLUMNS = ["org_id", "company", "country", "website_we_use", "cordis_link",
           # Jun fills these in:
           "website_correct", "is_startup", "ai_core", "founded_year", "spinout_of", "source_urls", "notes"]


def select(conn, seed: int = 7) -> list[str]:
    rng = random.Random(seed)
    checked = sorted(r[0] for r in conn.execute("SELECT org_id FROM startup_checks"))
    newcomers = sorted(pick_group(conn, "newcomers"))
    return rng.sample(checked, min(10, len(checked))) + rng.sample(newcomers, min(15, len(newcomers)))


def main() -> None:
    if GOLDEN.exists():
        print(f"{GOLDEN} already exists: not overwritten (it may hold your labels).")
        return
    conn = connect(DEFAULT_DB)
    GOLDEN_DIR.mkdir(exist_ok=True)
    rows = []
    for org_id in select(conn):
        o = conn.execute("""SELECT o.name, o.country, COALESCE(NULLIF(o.website,''), w.url) AS site
                            FROM organisations o LEFT JOIN websites w USING (org_id) WHERE o.org_id = ?""",
                         (org_id,)).fetchone()
        link = conn.execute("SELECT source_url FROM evidence WHERE org_id = ? ORDER BY as_of DESC LIMIT 1",
                            (org_id,)).fetchone()
        rows.append({"org_id": org_id, "company": o["name"], "country": o["country"], "website_we_use": o["site"] or "",
                     "cordis_link": link[0] if link else ""})
    with open(GOLDEN, "w", encoding="utf-8-sig", newline="") as f:  # utf-8-sig: Excel shows umlauts correctly
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {len(rows)} companies to {GOLDEN}. See golden/README.md for how to label them.")


if __name__ == "__main__":
    main()
