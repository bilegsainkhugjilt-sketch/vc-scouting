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


def test_eth_list_reader_and_first_filter():
    from spinout_scout.ingest.universities import eth_candidates, parse_eth
    cell = lambda *xs: {"cells": [{"content": x, "isHeader": False} for x in xs]}
    data = {"tbody": {"rows": [cell("Lexy GmbH", "ETH Start-up", "2026", "https://lexy-ai.ch/", "D-INFK"),
                               cell("Sepal GmbH", "ETH Start-up", "2026", "&nbsp;", "D-BIOL"),          # no website
                               cell("Old AG", "ETH Spin-off", "2009", "https://old.ch/", "D-MAVT"),     # too old
                               cell("Hyme Software, Inc.", "ETH Start-up", "2025", "https://hymeai.com/", "D-MATH")]}}
    rows = parse_eth(data)
    assert rows[0] == {"Id": "lexy-gmbh", "Name": "Lexy GmbH", "Type": "ETH Start-up", "Year": 2026,
                       "Website": "https://lexy-ai.ch/", "Department": "D-INFK"}
    assert rows[1]["Website"] == ""
    assert [r["Name"] for r in eth_candidates(rows)] == ["Lexy GmbH"]           # Inc. = incorporated abroad


def test_eth_fact_never_claims_a_founding_year():
    from spinout_scout.present import _register_uni
    text = fact({"Year": None, "Laboratory": "D-INFK", "Status": "ETH Start-up"}, "eth")
    assert text == "Listed by ETH Zurich as an ETH Start-up (department D-INFK)."
    assert "founded" not in text and _register_uni(text) == "ETH Zurich"
