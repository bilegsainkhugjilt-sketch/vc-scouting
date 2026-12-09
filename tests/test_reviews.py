"""Analyst reviews (D62): the analyst's call wins, the AI's verdict is kept, disagreements are counted."""
import pytest

from spinout_scout import reviews


def test_save_load_remove_and_final_verdict(tmp_path):
    db = tmp_path / "r.db"
    assert reviews.load(db) == {}
    reviews.save("a", "rejected", "  old R&D firm " + "x" * 400, "shortlisted", path=db)
    reviews.save("b", "shortlisted", "", "shortlisted", path=db)
    got = reviews.load(db)
    assert got["a"]["decision"] == "rejected" and got["a"]["ai_verdict"] == "shortlisted"
    assert got["a"]["note"].startswith("old R&D firm") and len(got["a"]["note"]) == reviews.NOTE_MAX
    assert reviews.final_verdict("shortlisted", got["a"]) == "rejected"
    assert reviews.final_verdict("unclear", None) == "unclear"
    assert reviews.disagreement(got) == (1, 2)
    reviews.remove("a", path=db)
    assert set(reviews.load(db)) == {"b"}


def test_unknown_decision_is_refused(tmp_path):
    with pytest.raises(ValueError):
        reviews.save("a", "maybe", "", "unclear", path=tmp_path / "r.db")


def test_unchecked_companies_are_not_counted_as_disagreement():
    assert reviews.disagreement({"a": dict(decision="shortlisted", ai_verdict="unchecked")}) == (0, 0)


def test_quality_report_counts_overrides(tmp_path):
    from spinout_scout.quality.report import review_result
    db = tmp_path / "r.db"
    assert review_result(db)["value"] == "no reviews yet"
    reviews.save("a", "rejected", "", "shortlisted", path=db)
    assert review_result(db)["value"] == "analyst overruled the AI on 1 of 1 reviewed"
