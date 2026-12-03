"""Apply the website checks (D47): withdraw everything built on a website that belongs to someone else.

    .venv\\Scripts\\python.exe -m spinout_scout.enrich.apply_site_checks

A site is rejected when BOTH checks fail: the city isn't on the site (verify_location) AND Claude found it's a
different organisation or a parked page (verify_identity). For each rejected site the startup verdict, its
one-liner, the stored pages and the found-website record move to quarantine (kept for the record, never shown),
and the address goes on the `site_rejected` list so no step uses it again. The company then counts as
"not checked yet" until its real website is found. Safe to run twice.
"""
import datetime as dt

from spinout_scout.db import DEFAULT_DB, connect
from spinout_scout.quality import quarantine
from spinout_scout.quality.report import enforce

REASON = "website belongs to a different organisation (city check and identity check both failed, D47)"


def main() -> None:
    conn = connect(DEFAULT_DB)
    now = dt.datetime.now().isoformat(timespec="seconds")
    bad = conn.execute("""
        SELECT si.org_id, si.url, si.reason, o.name, o.website AS cordis_site, w.url AS found_site
        FROM site_identity si JOIN site_location sl USING (org_id) JOIN organisations o USING (org_id)
        LEFT JOIN websites w USING (org_id)
        WHERE si.verdict = 'different' AND sl.status <> 'ok'
          AND si.url = sl.url  -- the verdict must be about the address the company uses NOW""").fetchall()
    moved = 0
    for b in bad:
        org = b["org_id"]
        for url in {b["url"], b["cordis_site"], b["found_site"]} - {None, ""}:
            conn.execute("INSERT OR IGNORE INTO site_rejected VALUES (?, ?, ?, ?)", (org, url, b["reason"], now))
        acted = False
        for table in ("startup_checks", "taglines", "pages", "websites"):
            rows = [dict(r) for r in conn.execute(f"SELECT * FROM {table} WHERE org_id = ?", (org,))]
            if rows:
                quarantine(conn, table, org, REASON, rows)
                conn.execute(f"DELETE FROM {table} WHERE org_id = ?", (org,))
                acted = True
        if acted:
            moved += 1
            print(f"  withdrawn: {b['name'][:45]:45} {b['url']}")
    conn.commit()
    print(f"{moved} companies set back to 'not checked yet'; {len(bad)} wrong websites stay blocked.")
    enforce(conn, "website checks")


if __name__ == "__main__":
    main()
