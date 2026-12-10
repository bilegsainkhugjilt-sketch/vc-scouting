"""Web app data export (D64): the table's short funding words, and the file's shape on the public demo copy."""
import json

import pytest

from spinout_scout.db import DEMO_DB
from spinout_scout.export import VERDICT, build, funding_short


def test_funding_short_keeps_the_table_to_one_glance():
    assert funding_short("") == ""
    assert funding_short("None found in our web search (a round may still exist: check before the call)") == "None found"
    assert funding_short("A round was reported, but we couldn't confirm it on a public page") == "Unconfirmed"
    assert funding_short("Seed · EUR 3 million · Mar 2024 · Some Fund") == "Seed · EUR 3 million"


@pytest.mark.skipif(not DEMO_DB.exists(), reason="needs the public demo copy (python -m spinout_scout.demo)")
def test_export_from_the_public_copy(tmp_path):
    out = tmp_path / "companies.json"
    meta = build(DEMO_DB, out)
    data = json.loads(out.read_text(encoding="utf-8"))
    assert meta["seed"] == len(data["companies"]) > 0
    assert sum(meta[k] for k in ("shortlisted", "unclear", "rejected", "unchecked")) == meta["seed"]
    first = data["companies"][0]
    assert first["verdict"] == "shortlisted"                      # shortlisted companies come first
    for c in data["companies"]:
        assert VERDICT in c["memo"]                                # the page fills in the analyst's call
        assert all(i["url"].startswith("http") for i in c["why"]["items"] if i["url"])
        if c["verdict"] == "shortlisted":
            assert c["what"]["text"] and c["why"]["items"]         # every shortlisted company says why
