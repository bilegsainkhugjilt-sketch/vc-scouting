"""Funding snapshot: read the answer lines; 'none' and 'unknown' become empty, never invented."""
from spinout_scout.check.funding import parse


def test_parse_reads_a_round():
    text = ("Found it.\nROUND: Series A\nAMOUNT: EUR 31 million\nDATE: 2024-03\nINVESTORS: Fund A, Fund B\n"
            "SOURCE: https://news.example/x\nQUOTE: raised EUR 31 million in a Series A led by Fund A")
    f = parse(text)
    assert f["round"] == "Series A" and f["amount"] == "EUR 31 million" and f["date"] == "2024-03"
    assert f["investors"] == "Fund A, Fund B" and f["source_url"] == "https://news.example/x"


def test_parse_none_and_unknown_become_empty():
    f = parse("ROUND: NONE\nAMOUNT: unknown\nDATE: unknown\nINVESTORS: unknown\nSOURCE: NONE\nQUOTE: NONE")
    assert all(v == "" for v in f.values())
