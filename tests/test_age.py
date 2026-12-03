"""Age check: 'startup: yes' needs a verified founding year in or after YOUNG_FROM."""
import json
import sqlite3

from spinout_scout.check.age import YOUNG_FROM, apply, parse


def test_parse_reads_the_last_answer_lines():
    text = "Found it.\nYEAR: 2007\nSOURCE: https://www.evi.gv.at/f/299586v\nQUOTE: Gegruendet 2007 in Wien"
    assert parse(text) == ("2007", "https://www.evi.gv.at/f/299586v", "Gegruendet 2007 in Wien")
    assert parse("YEAR: NONE\nSOURCE: NONE\nQUOTE: NONE") == ("", "", "")
    assert parse("YEAR: around 2010") == ("", "", "")


def _company(conn, founded=None):
    res = {"is_startup": "yes", "ai_core": "yes", "startup_reasons": [], "source_map": {"W1": {"url": "https://a.example"}},
           "founded_year": founded or "unknown", "founded_sources": ["W1"] if founded else [], "founded_quote": ""}
    conn.execute("INSERT INTO startup_checks VALUES ('o1', 'yes', ?)", (json.dumps(res),))
    return {"rid": conn.execute("SELECT MAX(rowid) FROM startup_checks").fetchone()[0], "res": res}


def test_the_age_rule():
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE startup_checks (org_id, is_startup, result_json)")
    old = dict(year="2007", url="https://reg.example/x", quote="founded 2007", verified=True, method="web search")
    c = _company(conn)
    assert apply(conn, c, old) == "no"
    assert c["res"]["is_startup_ai"] == "yes" and c["res"]["startup_reasons"][0]["sources"] == ["R1"]
    assert c["res"]["source_map"]["R1"]["url"] == "https://reg.example/x"
    young = dict(old, year=str(YOUNG_FROM), quote=f"founded {YOUNG_FROM}")
    assert apply(conn, _company(conn), young) == "yes"
    unverified = dict(old, verified=False)
    assert apply(conn, _company(conn), unverified) == "unclear"


def test_mentioned_years_finds_founding_years_in_reasons():
    from spinout_scout.check.age import mentioned_years
    res = {"startup_reasons": [{"text": "It was founded in 2011, so it is fairly mature."}],
           "ai_reasons": [{"text": "Uses 2024 models since launch."}]}
    assert mentioned_years(res) == {"2011"}
