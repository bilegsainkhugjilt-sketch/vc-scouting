"""Tests for the startup check's offline parts: verification, quarantine rules and cost."""
from spinout_scout.check.startup import cost_usd, reason_problems, validate

SOURCES = {
    "E1": {"kind": "cordis", "text": "Coordinator in EU project VISION (HORIZON, 2023–2026).", "url": "u1"},
    "W1": {"kind": "web_home", "text": "Acme builds  machine-vision software\nfor factories. Gegründet 2019 in München.",
           "url": "u2"},
}


def reason(text="x", sources=("W1",), quote="", basis="stated"):
    return {"text": text, "sources": list(sources), "quote": quote, "basis": basis}


def answer(**overrides):
    base = {"what_they_do": reason("Sells vision software", quote="builds machine-vision software for factories"),
            "is_startup": "yes", "startup_reasons": [], "ai_core": "yes", "ai_reasons": [],
            "founded_year": "unknown", "founded_sources": [], "founded_quote": "",
            "spinout_of": "", "spinout_sources": [], "spinout_quote": ""}
    return base | overrides


def test_quote_must_appear_in_a_cited_source():
    assert reason_problems(reason(quote="builds machine-vision software for factories"), SOURCES) == []
    assert "quote not found" in reason_problems(reason(quote="we build robots"), SOURCES)[0]
    # a quote from a source that was not cited is rejected
    assert reason_problems(reason(sources=["E1"], quote="builds machine-vision software", basis="inferred"),
                           SOURCES)


def test_stated_web_claim_needs_a_quote_but_inferred_does_not():
    assert reason_problems(reason(quote="", basis="stated"), SOURCES) == ["stated web claim without a supporting quote"]
    assert reason_problems(reason(quote="", basis="inferred"), SOURCES) == []


def test_unknown_or_missing_sources_are_rejected():
    assert reason_problems(reason(sources=["E9"], basis="inferred"), SOURCES)
    assert reason_problems(reason(sources=[], basis="inferred"), SOURCES)


def test_failed_reasons_are_quarantined_not_shown():
    clean, failed = validate(answer(startup_reasons=[reason("good", quote="machine-vision software"),
                                                      reason("bad", quote="invented sentence")]), SOURCES)
    assert [r["text"] for r in clean["startup_reasons"]] == ["good"]
    assert len(failed) == 1 and failed[0]["field"] == "startup_reasons"
    assert clean["verification"] == {"statements": 3, "verified": 2, "quarantined": 1, "rules": 2}


def test_founded_year_needs_a_verbatim_quote_containing_the_year_original_language():
    ok, failed = validate(answer(founded_year="2019", founded_sources=["W1"], founded_quote="Gegründet 2019 in München"),
                          SOURCES)
    assert ok["founded_year"] == "2019" and not failed
    bad, failed = validate(answer(founded_year="2018", founded_sources=["W1"], founded_quote="Gegründet 2019 in München"),
                           SOURCES)
    assert bad["founded_year"] == "unknown" and failed[0]["field"] == "founded_year"


def test_cost():
    assert round(cost_usd("claude-opus-5-5", 1_000_000, 100_000), 2) == 6.00


def test_founding_year_must_be_in_a_cited_source():
    from spinout_scout.check.startup import reason_problems, unsourced_founding_years
    sources = {"W1": {"text": "We build AI sprayers.", "kind": "web_home", "url": "u"},
               "W2": {"text": "Together they found Ecorobotix in October 2011", "kind": "web_about", "url": "v"}}
    bad = {"text": "It was founded in 2011, so it is mature.", "sources": ["W1"], "quote": "", "basis": "inferred"}
    assert reason_problems(bad, sources) == ["founding year 2011 is in none of the cited sources"]
    assert reason_problems(dict(bad, sources=["W2"]), sources) == []
    # our own rule text is not a founding claim
    assert unsourced_founding_years("Founded in 2007 (our rule: founded 2014 or later).", ["since 2007"]) == []
