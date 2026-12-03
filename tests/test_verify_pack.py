"""The verification pack: random but reproducible, no overlap between parts, and an honest score."""
from spinout_scout.quality.verify_pack import cell, pick, score

SRC = {"W1": {"url": "https://a.example/", "kind": "web_home"}}


def company(i, is_startup, ai_core):
    res = {"is_startup": is_startup, "ai_core": ai_core, "source_map": SRC,
           "what_they_do": {"text": f"Company {i} builds things.", "sources": ["W1"], "quote": "builds", "basis": "stated"},
           "startup_reasons": [{"text": "Young.", "sources": ["W1"], "quote": "", "basis": "inferred"}],
           "ai_reasons": [{"text": "Uses AI.", "sources": ["W1"], "quote": "AI", "basis": "stated"}]}
    v = "shortlisted" if (is_startup, ai_core) == ("yes", "yes") else ("rejected" if "no" in (is_startup, ai_core) else "unclear")
    return dict(org_id=f"o{i}", name=f"C{i}", legal=f"C{i} GmbH", city="Berlin", country="Germany", res=res,
                read_on="2026-11-25", verdict=v)


CHECKS = ([company(i, "yes", "yes") for i in range(10)] + [company(i, "no", "no") for i in range(10, 40)]
          + [company(i, "unclear", "unclear") for i in range(40, 50)])


def test_pick_is_reproducible_mixed_and_without_overlap():
    a1, b1 = pick(CHECKS, seed=7)
    a2, b2 = pick(CHECKS, seed=7)
    assert [s["text"] for s in a1] == [s["text"] for s in a2] and [c["org_id"] for c in b1] == [c["org_id"] for c in b2]
    assert sorted(c["verdict"] for c in b1).count("shortlisted") == 6 and len(b1) == 15
    assert not {s["org_id"] for s in a1} & {c["org_id"] for c in b1}
    assert len(a1) == 30 and max(sum(s["org_id"] == o for s in a1) for o in {s["org_id"] for s in a1}) <= 2


def test_cell_keeps_tables_intact():
    assert cell("Innovative Antworten\nseit 1996 | x") == "Innovative Antworten seit 1996 / x"


def test_score_counts_agreement_and_lists_disagreements(tmp_path):
    key = tmp_path / "key.csv"
    key.write_text("id,org_id,company,tool_claim,tool_is_startup,tool_ai_core,tool_verdict,tool_website\n"
                   "A01,o1,Alpha,supported,,,,\nA02,o2,Beta,supported,,,,\nA03,o3,Gamma,supported,,,,\n"
                   "B01,o4,Delta,,yes,yes,shortlisted,https://d.example\n"
                   "B02,o5,Echo,,no,no,rejected,https://e.example\n", encoding="utf-8")
    ans = tmp_path / "ans.csv"
    ans.write_text("id,supported,website_correct,is_startup,ai_core,note\n"
                   "A01,yes,,,,\nA02,No,,,,\"page says 2018, not 2019\"\nA03,couldnt_open,,,,\n"
                   "B01,,yes,yes,yes,\nB02,,yes,yes,no,looks young\n", encoding="utf-8")
    report = score(ans, key)
    assert "1 supported, 0 partly, 1 not supported (of 2 the checker could open; 1 not checked)" in report
    assert "is_startup: agreed on 1 of 2" in report and "ai_core: agreed on 2 of 2" in report
    assert "shortlist decision (startup AND AI core): agreed on 2 of 2" in report
    assert "A02 Beta: no: page says 2018, not 2019" in report
    assert "B02 Echo: tool no/no, checker yes/no: looks young" in report
