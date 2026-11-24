"""Tests for the landing page builder: it shows the real numbers and never trusts text from the data."""
from spinout_scout.site import render

DATA = {
    "built": "2026-11-24",
    "counts": {"dach": 3825, "seed": 342, "checked": 92, "shortlisted": 2, "statements": 471, "verified": 470},
    "companies": [
        {"name": "QuantPi", "city": "Saarbrücken", "country": "Germany", "eic": True, "since": "2024",
         "line": "Tests AI systems.", "site": "https://www.quantpi.com"},
        {"name": "Evil <script>alert(1)</script>", "city": "Wien", "country": "Austria", "eic": False,
         "since": "", "line": "A 'quote' & more", "site": ""},
    ],
}


def test_page_shows_the_funnel_numbers_and_every_company():
    page = render(DATA, "https://tool.example")
    for text in ("3,825", "342", "92", "470 of 471", "99.8%", "QuantPi", "EIC Accelerator winner",
                 "EU research since 2024", 'href="https://tool.example"'):
        assert text in page


def test_text_from_the_data_is_escaped():
    page = render(DATA, "https://tool.example")
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;" in page
    assert "A &#x27;quote&#x27; &amp; more" in page


def test_tiles_alternate_like_a_checkerboard():
    page = render(DATA, "x")
    assert page.index("tile-dark") < page.index("tile-light")
