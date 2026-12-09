"""Backtest guards: no record after the cutoff reaches the features, the scoring code never sees outcomes,
the selection is reproducible, and the label parser keeps only well-formed rounds."""
import ast
import sqlite3
from pathlib import Path

import pandas as pd

from spinout_scout.backtest import score
from spinout_scout.backtest.labels import estimate, parse
from spinout_scout.backtest.universe import features, universe

PKG = Path(__file__).resolve().parents[1] / "spinout_scout" / "backtest"


def tiny_db():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript("""
        CREATE TABLE organisations (org_id TEXT, name TEXT, country TEXT, is_sme INTEGER, activity_type TEXT);
        CREATE TABLE projects (project_id TEXT, is_ai INTEGER, is_eic_accelerator INTEGER, funding_scheme TEXT,
                               signature_date TEXT, start_date TEXT);
        CREATE TABLE participations (org_id TEXT, project_id TEXT, role TEXT, ec_contribution REAL);
        INSERT INTO organisations VALUES ('a', 'A GmbH', 'DE', 1, 'PRC'), ('b', 'B AG', 'CH', 1, 'PRC'),
            ('u', 'Uni', 'DE', 0, 'HES'), ('f', 'F SAS', 'FR', 1, 'PRC'), ('epfl:x', 'X', 'CH', 1, 'PRC');
        INSERT INTO projects VALUES ('p1', 1, 0, 'HORIZON-RIA', '2021-03-01', '2021-05-01'),
            ('p2', 1, 1, 'HORIZON-EIC-ACC', '2024-02-01', '2024-03-01'),
            ('p3', 1, 0, 'SME-2', '', '2022-06-01');
        INSERT INTO participations VALUES ('a', 'p1', 'coordinator', 100), ('u', 'p1', 'participant', 50),
            ('a', 'p2', 'coordinator', 999), ('b', 'p2', 'coordinator', 999), ('b', 'p3', 'coordinator', 10),
            ('f', 'p1', 'participant', 1), ('epfl:x', 'p1', 'participant', 1);
    """)
    return conn


def test_universe_is_point_in_time_and_dach_only():
    conn = tiny_db()
    assert universe(conn, "2021-12-31") == ["a"]          # b's first AI project starts in 2022; f is French
    assert universe(conn, "2022-12-31") == ["a", "b"]     # start date used when the signature date is empty


def test_features_ignore_projects_after_the_cutoff():
    f = features(tiny_db(), "2022-12-31").set_index("org_id")
    assert f.loc["a", "n_projects"] == 1                   # the 2024 EIC project is invisible at end-2022
    assert not f.loc["a", "eic_acc"] and f.loc["a", "ec_total"] == 100
    assert f.loc["a", "uni_partner"] and f.loc["a", "coord_ai"]
    assert f.loc["b", "innov"] and not f.loc["b", "uni_partner"]


def test_scoring_code_never_opens_outcomes():
    for name in ("universe.py", "score.py"):
        tree = ast.parse((PKG / name).read_text(encoding="utf-8"))
        imported = {n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        imported |= {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        assert not any("labels" in m or "evaluate" in m for m in imported), name
        assert "outcomes" not in (PKG / name).read_text(encoding="utf-8").replace("outcomes.db, which", "")


def test_rankings_are_reproducible():
    f = pd.DataFrame({"org_id": list("abcdef"), "years_active": [1, 4, 8, 2, 10, 3],
                      "innov": [1, 0, 0, 0, 1, 0], "uni_partner": [1, 1, 0, 0, 0, 1], "coord_ai": [1, 0, 0, 1, 0, 0],
                      "n_ai": [1, 2, 5, 1, 1, 1], "n_projects": [1, 2, 20, 1, 3, 1], "eic_acc": [0, 0, 0, 0, 1, 0],
                      "ec_total": [5, 4, 3, 2, 1, 0], "first_date": ["2022", "2019", "2015", "2021", "2013", "2020"]})
    assert score.rank_tool(f)[0] == "a" and score.rank_tool(f)[-1] == "c"   # young + grant first; R&D firm last
    assert score.rank_heuristic(f) == score.rank_heuristic(f)
    assert set(score.rank_heuristic(f)[:4]) == {"a", "b", "e", "f"}         # flagged companies first
    assert score.random_sample(f, 3) == score.random_sample(f, 3)


def test_parse_keeps_only_well_formed_rounds():
    text = """Some notes.
ROUND: Seed | 2023-05 | EUR 2 million | https://example.com/news | "raised a EUR 2 million seed round"
ROUND: Series A | unknown | unknown | https://example.com/a | no date given
ROUND: NONE"""
    rounds = parse(text)
    assert len(rounds) == 1 and rounds[0]["stage"] == "Seed" and rounds[0]["date"] == "2023-05"
    assert rounds[0]["quote"] == "raised a EUR 2 million seed round"
    assert parse("ROUND: NONE") == []


def test_estimate_scales_with_model():
    lo, mid, hi = estimate(100, "claude-opus-5-5")
    assert round(mid, 2) == 21.0 and lo < mid < hi
    assert estimate(100, "claude-sonnet-5-5")[1] < mid


def test_window_edges():
    from spinout_scout.backtest.evaluate import in_window, window_end, window_start
    assert window_end("2022-12-31") == "2024-06" and window_end("2023-12-31") == "2025-06"
    assert window_start("2022-12-31") == "2023-01" and window_start("2023-06-30") == "2023-07"
    assert in_window("2023-01", "2022-12-31") and in_window("2024-06", "2022-12-31")
    assert not in_window("2022-12", "2022-12-31") and not in_window("2024-07", "2022-12-31")
    assert in_window("2023", "2022-12-31") is True        # whole year inside the window
    assert in_window("2024", "2022-12-31") is None        # straddles the edge: not counted
    assert in_window("2022", "2022-12-31") is False


def test_evaluate_only_joins_in_evaluate():
    for name in ("universe.py", "score.py", "labels.py"):
        assert "evaluate" not in (PKG / name).read_text(encoding="utf-8").split('"""', 2)[-1], name


def test_failed_searches_are_recognised():
    from spinout_scout.backtest.labels import FAILED_TEXT
    assert FAILED_TEXT.search('The search tool returned a "usage limit exceeded" error.\nROUND: NONE')
    assert FAILED_TEXT.search("I couldn't complete this search, so I can't confirm any round.")
    assert FAILED_TEXT.search("ROUND: SEARCH_FAILED")
    assert not FAILED_TEXT.search("I searched news and the company site and found no equity round.\nROUND: NONE")


def test_research_runs_end_to_end_with_a_fake_client(monkeypatch):
    """Runs research() offline: a working search is kept, a search that only returned an error is flagged."""
    from types import SimpleNamespace as NS

    from spinout_scout.backtest import labels
    from spinout_scout.check import funding
    monkeypatch.setattr(funding, "verify", lambda url, quote: True)
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("CREATE TABLE organisations (org_id TEXT, name TEXT, city TEXT, country TEXT, website TEXT)")
    conn.execute("INSERT INTO organisations VALUES ('a', 'A GMBH', 'BERLIN', 'DE', '')")

    def fake(search_content, text):
        reply = NS(content=[NS(type="web_search_tool_result", content=search_content), NS(type="text", text=text)],
                   usage=NS(input_tokens=1000, output_tokens=100, server_tool_use=NS(web_search_requests=1)),
                   stop_reason="end_turn")
        return NS(beta=NS(messages=NS(create=lambda **kw: reply)))

    ok = labels.research(fake([NS(url="https://x")], 'ROUND: Seed | 2023-05 | EUR 1m | https://x | "raised"'),
                         conn, "a", labels.MODEL)
    assert not ok["failed"] and ok["rounds"][0]["verified"] == 1 and ok["errors"] == [] and ok["cost"] > 0
    bad = labels.research(fake(NS(error_code="max_uses_exceeded"), "ROUND: NONE"), conn, "a", labels.MODEL)
    assert bad["failed"] and bad["errors"] == ["max_uses_exceeded"]


def test_import_answers_uses_the_same_rules(monkeypatch, capsys):
    from spinout_scout.backtest import labels
    from spinout_scout.backtest.labels import import_answers, split_answers
    from spinout_scout.check import funding
    monkeypatch.setattr(funding, "verify", lambda url, quote: "fake" not in url)
    text = ("=== org_id: a\nFound a seed.\n"
            'ROUND: Seed | 2023-05 | EUR 1m | https://x/a | "raised"\n'
            'ROUND: Series A | 2024-02 | unknown | https://fake/a | "made up"\n'
            "=== org_id: b\nNothing.\nROUND: NONE\n"
            "=== org_id: c\nSearch broke.\nROUND: SEARCH_FAILED\n")
    assert set(split_answers(text)) == {"a", "b", "c"}
    out = sqlite3.connect(":memory:")
    out.executescript(labels.CREATE)
    todo = [dict(org_id=o, name=o.upper() + " GMBH") for o in ("a", "b", "c", "d")]
    import_answers([text], todo, out)
    assert {r[0]: r[1] for r in out.execute("SELECT org_id, model FROM searched")} == \
        {"a": labels.AGENT_MODEL, "b": labels.AGENT_MODEL}         # c failed, d has no answer
    assert out.execute("SELECT stage, verified FROM rounds ORDER BY date").fetchall() == [("Seed", 1), ("Series A", 0)]
    assert "still missing 1" in capsys.readouterr().out
