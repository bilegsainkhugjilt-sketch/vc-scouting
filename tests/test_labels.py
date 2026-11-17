"""Tests for the hand-label helpers: rules for saving, and that saving changes only the intended row."""
import csv

from spinout_scout.quality.labels import check_audit, check_golden, load, save_row


def test_golden_needs_both_verdicts_a_valid_year_and_a_source():
    assert check_golden({"is_startup": "yes", "ai_core": "", "source_urls": "https://x.de"})
    assert check_golden({"is_startup": "yes", "ai_core": "no", "source_urls": "", "founded_year": ""})  # no source
    assert check_golden({"is_startup": "yes", "ai_core": "no", "source_urls": "https://x.de", "founded_year": "19"})
    assert check_golden({"is_startup": "yes", "ai_core": "no", "source_urls": "https://x.de/impressum",
                         "founded_year": "2019"}) == []
    # "unclear" on both, nothing claimed: no source needed
    assert check_golden({"is_startup": "unclear", "ai_core": "unclear", "source_urls": ""}) == []


def test_audit_no_needs_a_note():
    assert check_audit({"correct": "no", "note": ""})
    assert check_audit({"correct": "no", "note": "quote not on page"}) == []
    assert check_audit({"correct": ""})


def test_save_row_changes_only_that_row_and_keeps_umlauts(tmp_path):
    path = tmp_path / "g.csv"
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["org_id", "company", "is_startup"])
        w.writeheader()
        w.writerows([{"org_id": "1", "company": "Müller AI", "is_startup": ""},
                     {"org_id": "2", "company": "Größe GmbH", "is_startup": ""}])
    save_row(path, "org_id", "2", {"is_startup": "yes"})
    _, rows = load(path)
    assert rows[0] == {"org_id": "1", "company": "Müller AI", "is_startup": ""}
    assert rows[1]["is_startup"] == "yes" and rows[1]["company"] == "Größe GmbH"
