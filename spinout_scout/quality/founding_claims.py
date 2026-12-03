"""Withdraw stored statements that claim a founding year no source contains (D55).

    .venv\\Scripts\\python.exe -m spinout_scout.quality.founding_claims            # free; shows what it would do
    .venv\\Scripts\\python.exe -m spinout_scout.quality.founding_claims --apply    # moves them to quarantine

New answers are checked by `reason_problems` in check/startup.py. This applies the same rule to answers made
before it existed. To be fair to old answers whose source numbering may have shifted since, a year passes if
it appears in ANY of the company's current sources, or is the founding year the age check verified.
"""
import argparse
import json

from spinout_scout.check.startup import build_sources, unsourced_founding_years
from spinout_scout.db import DEFAULT_DB, connect
from spinout_scout.quality import quarantine
from spinout_scout.quality.report import enforce

REASON_KEYS = ("startup_reasons", "ai_reasons")


def find(conn) -> list[tuple]:
    """(rowid, org_id, name, key, statement, years) for every stored statement that fails the rule."""
    out = []
    for r in conn.execute("""SELECT sc.rowid AS rid, sc.org_id, o.name, sc.result_json FROM startup_checks sc
            JOIN organisations o USING (org_id)
            WHERE sc.checked_at = (SELECT MAX(checked_at) FROM startup_checks s2 WHERE s2.org_id = sc.org_id)"""):
        res = json.loads(r["result_json"])
        texts = [v["text"] for v in build_sources(conn, r["org_id"]).values()]
        age = res.get("age_check") or {}
        texts += [str(age.get("year") or "")] if age.get("verified") else []
        texts += [res.get("founded_quote") or ""]
        for key in REASON_KEYS:
            for x in res.get(key, []):
                years = unsourced_founding_years(x.get("text", ""), [t for t in texts if t])
                if years:
                    out.append((r["rid"], r["org_id"], r["name"], key, x, years))
    return out


def apply(conn, bad: list[tuple]) -> None:
    for rid, org, _name, key, stmt, years in bad:
        res = json.loads(conn.execute("SELECT result_json FROM startup_checks WHERE rowid = ?", (rid,)).fetchone()[0])
        res[key] = [x for x in res[key] if x != stmt]
        v = res.setdefault("verification", {})
        v["verified"] = max(0, v.get("verified", 0) - 1)
        v["quarantined"] = v.get("quarantined", 0) + 1
        quarantine(conn, "startup_checks", org, f"{key}: founding year {', '.join(years)} is in none of the "
                   "sources (D55)", stmt)
        conn.execute("UPDATE startup_checks SET result_json = ? WHERE rowid = ?",
                     (json.dumps(res, ensure_ascii=False), rid))
    conn.commit()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="move the failing statements to quarantine")
    args = ap.parse_args()
    conn = connect(DEFAULT_DB)
    bad = find(conn)
    for _rid, _org, name, _key, stmt, years in bad:
        print(f"  {name[:34]:34} claims founded {', '.join(years)}: {stmt['text'][:90]}")
    print(f"{len(bad)} statements claim a founding year that no source contains.")
    if args.apply and bad:
        apply(conn, bad)
        print("Moved to quarantine.")
        enforce(conn, "founding-year claims")


if __name__ == "__main__":
    main()
