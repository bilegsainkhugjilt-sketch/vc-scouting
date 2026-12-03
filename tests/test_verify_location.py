"""City check for websites: German and English spellings, canton codes, no tiny or generic words."""
from spinout_scout.enrich.verify_location import city_found, city_keys, legal_links


def test_city_keys_cover_common_spellings():
    assert set(city_keys("Munchen")) >= {"munchen", "munich", "muenchen"}
    assert city_keys("Renens Vd") == ["renens"]
    assert "frankfurt" in city_keys("Frankfurt am Main")
    assert city_keys("Plan-Les-Ouates") == ["planlesouates"]  # 'plan' alone would match far too much
    assert "vienna" in city_keys("WIEN")


def test_city_found_in_page_text():
    assert city_found("Munchen", "ParTec AG, Possartstraße 20, 81679 München") in {"munchen", "muenchen"}
    assert city_found("Stuttgart", "Digital Worx, Chicago, Illinois") is None
    assert city_found("Saarbrucken", "QuantPi GmbH · Saarbrücken, Germany")
    assert city_found("WIEN", "cogvis software · Vienna, Austria") == "vienna"


def test_legal_links_prefer_the_impressum_on_the_same_site():
    links = [("https://other.example/impressum", "Impressum"), ("/kontakt", "Kontakt"), ("/impressum", "Impressum")]
    assert legal_links("https://www.firma.de/", links) == ["https://www.firma.de/impressum", "https://www.firma.de/kontakt"]
