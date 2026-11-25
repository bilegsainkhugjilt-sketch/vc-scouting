"""The web-search finder only trusts an address that came from the search and passes our own page check."""
from types import SimpleNamespace as NS

from spinout_scout.enrich.search_website import host, parse_answer, search_urls


def test_parse_answer_reads_the_last_website_line():
    text = "I found it.\nWEBSITE: https://www.kiutra.com/\nREASON: Same name, Munich, cryogenics."
    assert parse_answer(text) == ("https://www.kiutra.com/", "Same name, Munich, cryogenics.")
    assert parse_answer("WEBSITE: NONE\nREASON: Company appears to be closed.") == ("", "Company appears to be closed.")
    assert parse_answer("no structured answer") == ("", "")


def test_host_ignores_www_and_scheme():
    assert host("https://www.Kiutra.com/en/") == "kiutra.com"
    assert host("kiutra.com") == "kiutra.com"


def test_search_urls_collects_result_hosts_and_skips_errors():
    content = [
        NS(type="text", text="..."),
        NS(type="web_search_tool_result", content=[NS(url="https://www.kiutra.com/"), NS(url="https://de.linkedin.com/x")]),
        NS(type="web_search_tool_result", content=NS(error_code="max_uses_exceeded")),
    ]
    assert search_urls(content) == {"kiutra.com", "de.linkedin.com"}
