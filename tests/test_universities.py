"""University spin-off import: keep only young, incorporated, Swiss, AI-related startups with a website."""
from spinout_scout.ingest.universities import fact, host, is_relevant

BASE = {"Year": 2018, "Status": "Incorporated", "Country": "Switzerland", "Website": "https://www.alquant.com/",
        "Sectors": "ICT/AI", "Advanced keywords": "machine learning, finance", "Technology Sectors": "fintech",
        "Description": "Quantitative asset management.", "Laboratory": "n/a"}


def test_relevance_filter():
    assert is_relevant(BASE)
    assert not is_relevant(dict(BASE, Year=2009))                      # too old
    assert not is_relevant(dict(BASE, Status="Stopped"))               # closed
    assert not is_relevant(dict(BASE, Status="M&A"))                   # acquired, no longer independent
    assert not is_relevant(dict(BASE, Country="USA"))                  # outside DACH
    assert not is_relevant(dict(BASE, Website=""))                     # nothing to check
    assert not is_relevant(dict(BASE, Sectors="Medtech", **{"Advanced keywords": "implant", "Technology Sectors": "",
                                                            "Description": "A new hip implant."}))  # no AI


def test_fact_and_host():
    assert fact(BASE) == "Listed by EPFL as an EPFL spin-off, founded in 2018 (status: incorporated)."
    assert host("https://www.Alquant.com/en/") == "alquant.com"
