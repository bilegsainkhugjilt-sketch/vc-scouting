"""Tests for the website reader's offline parts (no internet needed)."""
from spinout_scout.enrich.website import find_about_link, html_to_text, normalise_url

PAGE = """<html><head><title>Acme AI</title><meta name="description" content="Vision AI for factories.">
<style>.x{color:red}</style><script>var tracking = 1;</script></head>
<body><nav><a href="/">Home</a> <a href="/ueber-uns">Über uns</a> <a href="https://other.com/about">Partner</a></nav>
<h1>We build   machine vision</h1><p>Founded in 2019 as a spin-off of TU Munich.</p></body></html>"""


def test_html_to_text_keeps_visible_text_and_drops_scripts():
    title, text, links = html_to_text(PAGE)
    assert title == "Acme AI"
    assert text.startswith("Vision AI for factories.")  # meta description first
    assert "We build machine vision" in text           # whitespace tidied
    assert "Founded in 2019 as a spin-off of TU Munich." in text
    assert "tracking" not in text and "color:red" not in text
    assert ("/ueber-uns", "Über uns") in links


def test_find_about_link_stays_on_the_same_site():
    _, _, links = html_to_text(PAGE)
    assert find_about_link("https://www.acme.ai/", links) == "https://www.acme.ai/ueber-uns"
    assert find_about_link("https://www.acme.ai/", [("https://other.com/about", "About")]) is None


def test_normalise_url():
    assert normalise_url("www.acme.ai") == "https://www.acme.ai"
    assert normalise_url("http://acme.ai") == "http://acme.ai"
