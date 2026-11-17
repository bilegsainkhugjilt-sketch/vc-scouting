"""Tests for the quality checks: thresholds fail when they should, quarantine works, duplicates are found."""
import json

from spinout_scout.db import connect
from spinout_scout.quality import quarantine
from spinout_scout.quality.report import compute


def _db(tmp_path):
    conn = connect(tmp_path / "q.db")
    conn.execute("INSERT INTO organisations VALUES ('A','Acme AI GmbH','','DE','Berlin','https://acme.ai',1,'PRC')")
    conn.execute("INSERT INTO candidates VALUES ('A',1,1,1,0,1,1000)")
    conn.execute("INSERT INTO evidence (org_id, claim_type, value, source_name, source_url, retrieved_at, "
                 "source_type, source_tier, as_of) VALUES ('A','eu_grant','x','CORDIS','https://cordis.europa.eu/p/1',"
                 "'2026-11-14','cordis_project',1,'2023-01-01')")
    conn.commit()
    return conn


def status(results, prefix):
    return next(r["status"] for r in results if r["name"].startswith(prefix))


def test_clean_data_passes(tmp_path):
    res = compute(_db(tmp_path))
    assert status(res, "Facts with a verified source") == "PASS"
    assert status(res, "Dates in the future") == "PASS"
    assert status(res, "Unsourced claims") == "PASS"


def test_fact_without_as_of_date_fails_the_source_threshold(tmp_path):
    conn = _db(tmp_path)
    conn.execute("UPDATE evidence SET as_of = NULL")
    assert status(compute(conn), "Facts with a verified source") == "FAIL"


def test_future_date_fails(tmp_path):
    conn = _db(tmp_path)
    conn.execute("UPDATE evidence SET as_of = '2099-01-01'")
    assert status(compute(conn), "Dates in the future") == "FAIL"


def test_unsourced_claim_in_output_fails(tmp_path):
    conn = _db(tmp_path)
    res = {"what_they_do": {"text": "x", "sources": [], "quote": ""}, "startup_reasons": [], "ai_reasons": [],
           "is_startup": "yes", "ai_core": "yes", "founded_year": "unknown", "source_map": {},
           "verification": {"statements": 1, "verified": 1, "quarantined": 0}}
    conn.execute("INSERT INTO startup_checks VALUES ('A','m','2026-11-17','yes','yes','x',?,0,0,0)", (json.dumps(res),))
    assert status(compute(conn), "Unsourced claims") == "FAIL"


def test_duplicates_are_detected_by_website_domain(tmp_path):
    conn = _db(tmp_path)
    conn.execute("INSERT INTO organisations VALUES ('B','ACME AI','','DE','Munich','http://www.acme.ai/',1,'PRC')")
    conn.execute("INSERT INTO candidates VALUES ('B',1,1,1,0,1,1000)")
    res = compute(conn)
    assert status(res, "Possible duplicate") == "FAIL"  # 2 of 2 companies involved = 100% > 1%


def test_pass_rate_threshold_applies_to_current_rules_only(tmp_path):
    conn = _db(tmp_path)

    def add(org, rules, verified):
        res = {"what_they_do": {"text": "x", "sources": ["E1"], "quote": ""}, "startup_reasons": [],
               "ai_reasons": [], "is_startup": "no", "ai_core": "no", "founded_year": "unknown",
               "source_map": {"E1": {"url": "u", "kind": "cordis"}},
               "verification": {"statements": 10, "verified": verified, "quarantined": 10 - verified, "rules": rules}}
        conn.execute("INSERT INTO startup_checks VALUES (?,'m','2026-11-17','no','no','x',?,0,0,0)",
                     (org, json.dumps(res)))
    add("L", 1, 5)   # legacy answer: 50% would fail, but is only reported
    assert status(compute(conn), "Quote-verification") == "INFO"
    add("N", 2, 9)   # current rules: 90% < 95% -> the run fails
    assert status(compute(conn), "Quote-verification") == "FAIL"


def test_quarantine_is_counted(tmp_path):
    conn = _db(tmp_path)
    quarantine(conn, "startup_checks", "A", "ai_reasons: quote not found in the cited source", {"text": "x"})
    res = compute(conn)
    assert next(r for r in res if r["name"] == "Quarantined records")["value"] == 1
