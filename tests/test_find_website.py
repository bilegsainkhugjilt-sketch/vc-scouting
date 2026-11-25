"""Tests for domain guessing (offline: no DNS or HTTP)."""
from spinout_scout.enrich.find_website import (candidate_domains, core_tokens, is_guessable, page_matches,
                                               same_brand)


def test_redirects_to_another_brand_are_rejected():
    assert same_brand("https://abberior.rocks/superresolution/", "ABBERIOR INSTRUMENTS GMBH")
    assert same_brand("https://www.kiutra.com/", "KIUTRA GMBH")
    assert not same_brand("https://www.bwcon.de/de/cyberone-hightech-award", "CYBER ONE GMBH")
    assert not same_brand("https://www.indie.inc/perception-software/", "EMOTION3D GMBH")

LONG_TEXT = " filler" * 60


def test_core_tokens_drop_legal_forms_and_handle_umlauts():
    assert core_tokens("Alpine Quantum Technologies GmbH") == ["alpine", "quantum", "technologies"]
    assert core_tokens("Müller Robotik UG (haftungsbeschränkt)") == ["mueller", "robotik"]
    assert core_tokens("Müller Robotik UG (haftungsbeschränkt)", umlaut_e=False) == ["muller", "robotik"]


def test_candidate_domains_use_country_tlds():
    doms = candidate_domains("KIUTRA GMBH", "DE")
    assert doms[:3] == ["kiutra.de", "kiutra.com", "kiutra.ai"]
    assert "alpinequantumtechnologies.at" in candidate_domains("Alpine Quantum Technologies GmbH", "AT")
    assert "alpine.at" in candidate_domains("Alpine Quantum Technologies GmbH", "AT")


def test_generic_names_are_not_guessed():
    assert not is_guessable(core_tokens("Data Solutions GmbH"))
    assert candidate_domains("AI Vision GmbH", "DE") == []


def test_page_must_contain_the_full_name_and_not_be_parked():
    assert page_matches("Kiutra GmbH", "kiutra - cryogenics", "Welcome to Kiutra." + LONG_TEXT)
    assert page_matches("Kiutra GmbH", "Cooling", "Some other company." + LONG_TEXT) is None
    assert page_matches("Kiutra GmbH", "kiutra.de", "This domain is for sale! kiutra" + LONG_TEXT) is None
    assert page_matches("Alpine Quantum Technologies GmbH", "AQT",
                        "Alpine Quantum Technologies builds ion-trap computers." + LONG_TEXT)


def test_brand_evidence_accepts_short_brands_but_not_strangers():
    from spinout_scout.enrich.find_website import brand_evidence, distinctive_tokens
    assert distinctive_tokens("IQM GERMANY GMBH") == ["iqm"]
    assert distinctive_tokens("DIPL. PHYS. PEER STRITZINGER GMBH") == ["peer", "stritzinger"]
    long_text = "x " * 200
    assert brand_evidence("IQM GERMANY GMBH", "https://www.meetiqm.com/", "IQM Quantum Computers", long_text)
    assert brand_evidence("HELMUT HUND GMBH", "http://www.hund.de/", "Entwicklungspartner",
                          "Helmut Hund GmbH, Wetzlar. " + long_text)
    assert brand_evidence("AST ADVANCED SPACE GMBH", "https://x.com/", "AST — Flow control", long_text)
    assert brand_evidence("AST ADVANCED SPACE GMBH", "https://x.com/", "The fastest pumps", long_text) is None
    # a renamed or different company: the name is in the address only, not on the page
    assert brand_evidence("SPINNCLOUD SYSTEMS GMBH", "https://spinncloud.com/", "Sparxity", long_text) is None
    # a common word on the page is not enough without the address
    assert brand_evidence("CONTACT SOFTWARE GROUP GMBH", "https://example.com/", "PLM", "Contact us " + long_text) is None
