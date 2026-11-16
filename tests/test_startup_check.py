"""Tests for the startup check's offline parts: sources, validation of reasons and quotes, cost."""
from spinout_scout.check.startup import cost_usd, validate, validate_reason

SOURCES = {
    "E1": {"kind": "cordis", "text": "Coordinator in EU project VISION (HORIZON, 2023–2026).", "url": "u1"},
    "W1": {"kind": "web_home", "text": "Acme builds  machine-vision software\nfor factories. Founded 2019.", "url": "u2"},
}


def test_quote_must_appear_in_the_cited_page():
    ok = validate_reason({"text": "Sells vision software", "sources": ["W1"],
                          "quote": "builds machine-vision software for factories"}, SOURCES)
    assert ok["status"] == "verified"  # whitespace and line breaks don't matter
    bad = validate_reason({"text": "Sells robots", "sources": ["W1"], "quote": "we build robots"}, SOURCES)
    assert bad["status"] == "unsupported" and "quote not found" in bad["problems"][0]


def test_quote_from_a_page_that_was_not_cited_is_rejected():
    r = validate_reason({"text": "x", "sources": ["E1"], "quote": "builds machine-vision software"}, SOURCES)
    assert r["status"] == "unsupported"


def test_unknown_or_missing_sources_are_rejected():
    assert validate_reason({"text": "x", "sources": ["E9"], "quote": ""}, SOURCES)["status"] == "unsupported"
    assert validate_reason({"text": "x", "sources": [], "quote": ""}, SOURCES)["status"] == "unsupported"
    assert validate_reason({"text": "x", "sources": ["E1"], "quote": ""}, SOURCES)["status"] == "verified"


def test_founded_year_without_valid_source_is_dropped():
    result = {"what_they_do": {"text": "x", "sources": ["W1"], "quote": ""}, "is_startup": "yes",
              "startup_reasons": [], "ai_core": "yes", "ai_reasons": [], "founded_year": "2019",
              "founded_sources": ["W7"], "spinout_of": "TU Munich", "spinout_sources": []}
    out = validate(result, SOURCES)
    assert out["founded_year"] == "unknown" and out["spinout_of"] == ""


def test_cost():
    assert round(cost_usd("claude-opus-5-5", 1_000_000, 100_000), 2) == 6.00
