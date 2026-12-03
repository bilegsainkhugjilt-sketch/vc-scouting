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


TUWIEN_HTML = """<div class="card w18-card-company mb-5"><div class="card-header"><a href="https://prewave.example/">
<img alt="Prewave logo"></a></div><div class="card-body"><p class="card-text"><a href="https://prewave.example/">Prewave</a>
 provides AI risk monitoring &amp; more.</p></div></div>"""


def test_parse_tuwien_reads_name_site_and_text():
    from spinout_scout.ingest.universities import is_relevant_tuwien, parse_tuwien
    rows = parse_tuwien(TUWIEN_HTML)
    assert rows == [{"Id": "prewave", "Name": "Prewave", "Website": "https://prewave.example/",
                     "Description": "Prewave provides AI risk monitoring & more."}]
    assert is_relevant_tuwien(rows[0])
    assert not is_relevant_tuwien(dict(rows[0], Website="https://github.com/x/y"))


def test_tuwien_fact_and_why_text():
    from spinout_scout.present import _register_uni
    text = fact({}, "tuwien")
    assert "TU Wien" in text and _register_uni(text) == "TU Wien"
    assert _register_uni(fact(BASE)) == "EPFL"
