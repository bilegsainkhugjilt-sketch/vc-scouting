"""Automated data-quality checks, stop thresholds and the per-run report.

Run from the project folder:
    .venv\\Scripts\\python.exe -m spinout_scout.quality.report

Writes reports/data_quality_<date>.md and exits with code 1 if any threshold fails ("stop the run").
Pipelines call `enforce()` so every run is checked automatically (docs/backtest-and-quality-plan.md §2.8).
"""
import csv
import datetime as dt
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlparse

from spinout_scout.db import DEFAULT_DB, ROOT, connect
from spinout_scout.quality.labels import AUDIT_MIN, GOLDEN_MIN

REPORTS = ROOT / "reports"
GOLDEN = ROOT / "golden" / "golden_set.csv"
DACH = {"DE", "AT", "CH"}
FRESH_DAYS = 90

# Thresholds (docs/backtest-and-quality-plan.md §2.8). Changes must be logged in DECISIONS.md.
THRESHOLDS = {"verified_source_rate": 0.98, "quote_pass_rate": 0.95, "duplicate_rate": 0.01,
              "audit_error_rate": 0.05}


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% interval for a share k/n (Wilson score). Honest on small samples: 0 of 20 still allows up to ~16%."""
    if not n:
        return 0.0, 1.0
    p, d = k / n, 1 + z * z / n
    mid, half = (p + z * z / (2 * n)) / d, z * ((p * (1 - p) + z * z / (4 * n)) / n) ** 0.5 / d
    return max(0.0, mid - half), min(1.0, mid + half)


def _valid_url(u: str) -> bool:
    p = urlparse(u or "")
    return p.scheme in ("http", "https") and bool(p.netloc)


def _valid_date(d: str) -> bool:
    try:
        dt.date.fromisoformat((d or "")[:10])
        return True
    except ValueError:
        return False


def _domain(url: str) -> str:
    return urlparse(url if "://" in (url or "") else "https://" + (url or "")).netloc.lower().removeprefix("www.")


def _name_key(name: str) -> str:
    legal = r"\b(gmbh|mbh|ag|sa|sarl|sàrl|ug|kg|co|se|ltd|e\.?v)\b"
    return re.sub(r"[^a-z0-9]", "", re.sub(legal, "", (name or "").lower()))


def compute(conn) -> list[dict]:
    """Run every check. Each result: name, value, threshold, status (PASS / FAIL / PENDING / INFO), detail."""
    today = dt.date.today().isoformat()
    results = []

    def add(name, status, value="", threshold="", detail=""):
        results.append(dict(name=name, status=status, value=value, threshold=threshold, detail=detail))

    # 1. Every stored fact has a valid source: URL, type, tier 1-5, retrieved_at and as_of dates
    facts = conn.execute("SELECT source_url, source_type, source_tier, retrieved_at, as_of FROM evidence").fetchall()
    good = sum(_valid_url(f["source_url"]) and bool(f["source_type"]) and f["source_tier"] in (1, 2, 3, 4, 5)
               and _valid_date(f["retrieved_at"]) and _valid_date(f["as_of"]) for f in facts)
    rate = good / len(facts) if facts else 1.0
    add("Facts with a verified source (URL, type, tier, retrieved_at, as_of)",
        "PASS" if rate >= THRESHOLDS["verified_source_rate"] else "FAIL", f"{rate:.1%} ({good:,}/{len(facts):,})",
        f"≥ {THRESHOLDS['verified_source_rate']:.0%}")

    # 2. Logic: no dates in the future
    future = conn.execute("SELECT COUNT(*) FROM evidence WHERE substr(as_of,1,10) > ? OR substr(retrieved_at,1,10) > ?",
                          (today, today)).fetchone()[0]
    future += conn.execute("SELECT COUNT(*) FROM pages WHERE substr(fetched_at,1,10) > ?", (today,)).fetchone()[0]
    add("Dates in the future", "PASS" if future == 0 else "FAIL", future, "0")

    # 3. Schema: candidates must be in DE/AT/CH
    bad_country = conn.execute(f"SELECT COUNT(*) FROM candidates c JOIN organisations o USING (org_id) "
                               f"WHERE o.country NOT IN ({','.join(repr(c) for c in sorted(DACH))})").fetchone()[0]
    add("Candidates with a country outside DACH", "PASS" if bad_country == 0 else "FAIL", bad_country, "0")

    # 4. Quote verification pass rate and unsourced claims in outputs (startup checks)
    stmts = verified = unsourced = bad_year = 0
    legacy = Counter()
    for (rj,) in conn.execute("SELECT result_json FROM startup_checks"):
        res = json.loads(rj)
        v = res.get("verification")
        if v and v.get("rules", 1) >= 2:  # the threshold applies to answers made under the current rules
            stmts += v["statements"]
            verified += v["verified"]
        elif v:  # legacy answers: made before quotes were required for founding years (reported, not gated)
            legacy["answers"] += 1
            legacy["statements"] += v["statements"]
            legacy["quarantined"] += v["quarantined"]
        shown = [x for x in [res.get("what_they_do"), *res.get("startup_reasons", []), *res.get("ai_reasons", [])] if x]
        unsourced += sum(not x.get("sources") or any(s not in res.get("source_map", {}) for s in x["sources"])
                         for x in shown)
        fy = res.get("founded_year", "unknown")
        if fy not in ("unknown", "") and not (fy.isdigit() and 1800 <= int(fy) <= dt.date.today().year):
            bad_year += 1
    if stmts:
        rate = verified / stmts
        add("Quote-verification pass rate (AI statements)", "PASS" if rate >= THRESHOLDS["quote_pass_rate"] else "FAIL",
            f"{rate:.1%} ({verified}/{stmts})", f"≥ {THRESHOLDS['quote_pass_rate']:.0%}")
    else:
        add("Quote-verification pass rate (AI statements)", "INFO", "no checks under current rules yet")
    if legacy:
        add("Legacy AI answers (made before the 17 Nov rules; failed parts quarantined, not gated)", "INFO",
            f"{legacy['answers']} answers, {legacy['quarantined']}/{legacy['statements']} statements quarantined", "",
            "re-run them under the current rules (~$0.65 for 20) to include them in the pass rate")
    add("Unsourced claims shown in outputs", "PASS" if unsourced == 0 else "FAIL", unsourced, "0")
    add("Implausible founding years", "PASS" if bad_year == 0 else "FAIL", bad_year, "0")

    # 5. Uniqueness / entity resolution: same website domain or same name+city under different CORDIS ids
    orgs = conn.execute("""SELECT o.org_id, o.name, o.city, COALESCE(NULLIF(o.website,''), w.url) AS site
                           FROM candidates c JOIN organisations o USING (org_id)
                           LEFT JOIN websites w USING (org_id)""").fetchall()
    groups = defaultdict(set)
    for o in orgs:
        if o["site"]:
            groups["site:" + _domain(o["site"])].add(o["org_id"])
        groups["name:" + _name_key(o["name"]) + "|" + _name_key(o["city"])].add(o["org_id"])
    dup_groups = {k: v for k, v in groups.items() if len(v) > 1 and k not in ("site:",)}
    dup_ids = set().union(*dup_groups.values()) if dup_groups else set()
    rate = len(dup_ids) / len(orgs) if orgs else 0.0
    names = {o["org_id"]: o["name"] for o in orgs}
    detail = "; ".join(" = ".join(sorted(names[i] for i in ids)) for ids in list(dup_groups.values())[:10])
    add("Possible duplicate companies (for review, not auto-merged)",
        "PASS" if rate <= THRESHOLDS["duplicate_rate"] else "FAIL", f"{rate:.2%} ({len(dup_ids)}/{len(orgs)})",
        f"≤ {THRESHOLDS['duplicate_rate']:.0%}", detail)

    # 6. Source integrity: every page we say we fetched has its text stored
    no_text = conn.execute("SELECT COUNT(*) FROM pages WHERE status = 'ok' AND (text IS NULL OR text = '')").fetchone()[0]
    add("Fetched pages without stored text", "PASS" if no_text == 0 else "INFO", no_text, "0",
        "a page that is JavaScript-only yields no text; it is simply not used as a source")

    # 7. Freshness (live mode)
    cutoff = (dt.date.today() - dt.timedelta(days=FRESH_DAYS)).isoformat()
    stale = conn.execute("SELECT COUNT(*) FROM pages WHERE substr(fetched_at,1,10) < ?", (cutoff,)).fetchone()[0]
    add(f"Web pages older than {FRESH_DAYS} days", "PASS" if stale == 0 else "INFO", stale)

    # 8. Conflicts and quarantine (reported every run)
    n_conf = conn.execute("SELECT COUNT(*) FROM conflicts").fetchone()[0]
    by_field = dict(conn.execute("SELECT field, COUNT(*) FROM conflicts GROUP BY field").fetchall())
    add("Open conflicts (all values kept, most frequent shown)", "INFO", n_conf, "", json.dumps(by_field))
    q = Counter(r[0].split(":")[0] for r in conn.execute("SELECT reason FROM quarantine"))
    add("Quarantined records", "INFO", sum(q.values()), "", json.dumps(dict(q)))

    # 9. Golden set and manual audit (need Jun's hand labels)
    results += golden_results(conn)
    results.append(audit_result())
    results.append(review_result())
    return results


def review_result(path=None) -> dict:
    """D62: how often the analyst overruled the AI in the app. Reported, not a threshold."""
    from spinout_scout import reviews
    over, n = reviews.disagreement(reviews.load(path or reviews.REVIEWS_DB))
    if not n:
        return dict(name="Analyst overrides", status="INFO", value="no reviews yet", threshold="reported",
                    detail="the 'Overrule the AI' button in the company panel")
    return dict(name="Analyst overrides", status="INFO", value=f"analyst overruled the AI on {over} of {n} reviewed",
                threshold="reported", detail="")


def golden_results(conn) -> list[dict]:
    """Compare the AI's answers with Jun's hand labels (golden/golden_set.csv)."""
    if not GOLDEN.exists():
        return [dict(name="Golden set", status="PENDING", value="no file yet", threshold="", detail="")]
    with open(GOLDEN, encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.DictReader(f) if (r.get("is_startup") or "").strip()]
    if len(rows) < GOLDEN_MIN:
        return [dict(name="Golden set", status="PENDING", value=f"{len(rows)}/{GOLDEN_MIN} companies labelled",
                     threshold=f"minimum {GOLDEN_MIN}", detail="")]
    fact_errors, agree, compared, misses = [], Counter(), Counter(), defaultdict(list)
    for r in rows:
        check = conn.execute("SELECT result_json FROM startup_checks WHERE org_id = ?", (r["org_id"],)).fetchone()
        if (r.get("website_correct") or "").strip().lower() == "no":
            fact_errors.append(f"{r['company']}: website we use is wrong")
        if not check:
            continue
        res = json.loads(check[0])
        for field in ("is_startup", "ai_core"):
            jun = r[field].strip().lower()
            if jun:
                compared[field] += 1
                agree[field] += res[field] == jun
                if res[field] != jun:  # which way the AI is wrong matters: a missed startup is a missed deal
                    misses[field].append(f"{r['company']} (AI {res[field]}, Jun {jun})")
        fy = res.get("founded_year", "unknown")
        if fy not in ("unknown", "") and r.get("founded_year", "").strip() and fy != r["founded_year"].strip():
            fact_errors.append(f"{r['company']}: founded {fy} vs label {r['founded_year']}")
    out = [dict(name=f"Golden set: key facts correct ({len(rows)} labelled)",
                status="PASS" if not fact_errors else "FAIL", value=f"{len(fact_errors)} errors", threshold="100%",
                detail="; ".join(fact_errors))]
    for field, label in (("is_startup", "startup"), ("ai_core", "AI core")):
        if compared[field]:
            lo, hi = wilson(agree[field], compared[field])
            missed = sum("AI no, Jun yes" in m for m in misses[field])
            out.append(dict(name=f"Golden set: AI agrees with Jun on '{label}'", status="INFO",
                            value=f"{agree[field] / compared[field]:.0%} ({agree[field]}/{compared[field]}; "
                                  f"95% range {lo:.0%}–{hi:.0%})",
                            threshold="reported",
                            detail=(f"AI said no where Jun said yes: {missed}. " if misses[field] else "")
                            + "; ".join(misses[field])))
    return out


def audit_result() -> dict:
    """Error rate from the latest filled-in manual audit sheet (reports/audit_*.csv)."""
    sheets = sorted(REPORTS.glob("audit_*.csv"))
    if not sheets:
        return dict(name="Manual audit error rate", status="PENDING", value="no audit sheet yet", threshold="< 5%",
                    detail="create one: python -m spinout_scout.quality.audit")
    with open(sheets[-1], encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.DictReader(f) if (r.get("correct") or "").strip()]
    if len(rows) < AUDIT_MIN:
        return dict(name="Manual audit error rate", status="PENDING",
                    value=f"{len(rows)}/{AUDIT_MIN} records checked in {sheets[-1].name}", threshold="< 5%", detail="")
    errors = sum(r["correct"].strip().lower() == "no" for r in rows)
    rate = errors / len(rows)
    hi = wilson(errors, len(rows))[1]
    return dict(name="Manual audit error rate", status="PASS" if rate < THRESHOLDS["audit_error_rate"] else "FAIL",
                value=f"{rate:.1%} ({errors}/{len(rows)} wrong, {sheets[-1].name})", threshold="< 5%",
                detail=f"With {len(rows)} records the true rate could be up to {hi:.0%} (95% upper bound); "
                       f"showing it is below 5% with confidence needs about 75 error-free records.")


def write_report(conn, results: list[dict]) -> Path:
    REPORTS.mkdir(exist_ok=True)
    path = REPORTS / f"data_quality_{dt.date.today().isoformat()}.md"
    counts = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in ("organisations", "candidates", "evidence", "pages", "websites", "startup_checks",
                        "conflicts", "quarantine")}
    completeness = {
        "website (CORDIS or found)": conn.execute("""SELECT AVG(COALESCE(NULLIF(o.website,''), w.url) IS NOT NULL)
            FROM candidates c JOIN organisations o USING (org_id) LEFT JOIN websites w USING (org_id)
            WHERE c.university_linked AND c.recent AND c.ai_tagged""").fetchone()[0] or 0,
        "readable homepage": conn.execute("""SELECT AVG(EXISTS (SELECT 1 FROM pages p WHERE p.org_id = c.org_id
            AND p.kind = 'home' AND p.status = 'ok')) FROM candidates c
            WHERE c.university_linked AND c.recent AND c.ai_tagged""").fetchone()[0] or 0,
        "AI startup check": conn.execute("""SELECT AVG(c.org_id IN (SELECT org_id FROM startup_checks))
            FROM candidates c WHERE c.university_linked AND c.recent AND c.ai_tagged""").fetchone()[0] or 0,
    }
    failed = [r for r in results if r["status"] == "FAIL"]
    lines = [f"# Data quality report, {dt.datetime.now():%Y-%m-%d %H:%M}", "",
             f"**Overall: {'FAIL: run stopped' if failed else 'PASS'}** "
             f"({len(failed)} failed, {sum(r['status'] == 'PENDING' for r in results)} pending)", "",
             "## Checks", "", "| Check | Status | Value | Threshold |", "|---|---|---|---|"]
    lines += [f"| {r['name']} | {r['status']} | {r['value']} | {r['threshold']} |" for r in results]
    lines += ["", "## Record counts", "", "| Table | Rows |", "|---|---|"]
    lines += [f"| {t} | {n:,} |" for t, n in counts.items()]
    lines += ["", "## Completeness (AI seed list)", "", "| Field | Share |", "|---|---|"]
    lines += [f"| {k} | {v:.0%} |" for k, v in completeness.items()]
    details = [r for r in results if r["detail"]]
    if details:
        lines += ["", "## Details", ""] + [f"- **{r['name']}:** {r['detail']}" for r in details]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def enforce(conn=None, context: str = "") -> None:
    """Run all checks and write the report; stop the pipeline (exit code 1) if any threshold fails."""
    conn = conn or connect(DEFAULT_DB)
    results = compute(conn)
    path = write_report(conn, results)
    failed = [r for r in results if r["status"] == "FAIL"]
    print(f"\nData quality{' after ' + context if context else ''}: {'FAIL' if failed else 'PASS'} "
          f"-> {path.relative_to(ROOT)}")
    for r in failed:
        print(f"  FAILED: {r['name']}: {r['value']} (threshold {r['threshold']})")
    if failed:
        sys.exit(1)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    enforce()


if __name__ == "__main__":
    main()
