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
