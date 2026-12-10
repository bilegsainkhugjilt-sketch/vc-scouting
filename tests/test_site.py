"""Front page builder (D65): real numbers, the live preview from real companies, and no trust in text from the data."""
import json

from spinout_scout.site import preview, render

META = {"built": "2026-12-10", "eu_companies": 3828, "seed": 580, "checked": 381, "shortlisted": 53,
        "statements": 2558, "verified": 2542}
ROWS = [{"id": "1", "name": "QuantPi", "teaser": "Tests AI systems.", "place": "Saarbrücken, Germany", "founded": "2020",
         "round": "Pre-Seed · EUR 2.5 million", "eic": True, "why": [{"text": "A real startup", "url": "https://q.com"}]},
        {"id": "2", "name": "Evil <script>alert(1)</script>", "teaser": "A 'quote' & more", "place": "Wien, Austria",
         "founded": "", "round": "", "eic": False, "why": [{"text": "</script><b>x</b>", "url": "javascript:alert(1)"}]}]


def test_page_shows_the_funnel_and_the_preview():
    page = render(META, ROWS)
    for text in ('data-n="3828"', "3,828", "580", "381", 'data-n="53"', "99.4%", "QuantPi", 'href="app/"'):
        assert text in page
    assert "GitHub" not in page                      # only once the repository is public
    assert 'href="https://github.com/x/y"' in render(META, ROWS, github="https://github.com/x/y")


def test_text_from_the_data_is_escaped():
    page = render(META, ROWS)
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;" in page
    data = page.split('<script id="preview-data" type="application/json">')[1].split("</script>")[0]
    assert json.loads(data.replace(r"<\/", "</"))[1]["why"][0]["text"] == "</script><b>x</b>"  # inert inside the JSON


def test_preview_takes_shortlisted_companies_only():
    c = lambda i, v: {"id": i, "name": i, "teaser": "", "place": "", "founded": "", "funding_short": "", "eic": False,  # noqa: E731
                      "verdict": v, "why": {"items": [{"text": "t", "url": "", "mark": "✓"}] * 5}}
    rows = preview([c("a", "rejected"), c("b", "shortlisted"), c("c", "unclear"), c("d", "shortlisted")])
    assert [r["id"] for r in rows] == ["b", "d"] and len(rows[0]["why"]) == 3
