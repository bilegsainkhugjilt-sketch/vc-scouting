"""Tests for the presentation helpers (name casing, money, footnotes, memo sentences)."""
from spinout_scout.present import brand_name, cite, full_name, fmt_eur, memo_lede, pretty_fact, pretty_name


def test_brand_name_drops_legal_form_and_borrows_spelling_from_description():
    assert brand_name("QUANTPI GMBH", "QuantPi sells a software platform.") == "QuantPi"
    assert brand_name("ENLITEAI GMBH", "Vienna company", "FLEX by EnliteAI Energy") == "EnliteAI"
    assert brand_name("KI ELEMENTS GMBH", "ki:elements builds speech biomarkers.") == "ki:elements"
    # a web address or an ALL-CAPS logo text is not a spelling
    assert brand_name("SIMSCALE GMBH", "Visit simscale.com", "SIMSCALE", "SimScale sells simulation.") == "SimScale"
    assert brand_name("APHERIS AI GMBH", "APHERIS Foundry") == "Apheris AI"
    assert brand_name("Swisens AG") == "Swisens"
    assert brand_name("ENLITEAI GMBH") == "Enliteai"


def test_full_name_keeps_the_legal_form():
    assert full_name("QUANTPI GMBH", "QuantPi sells a software platform.") == "QuantPi GmbH"
    assert full_name("CODASIP GMBH") == "Codasip GmbH"
    assert full_name("CODASIP GMBH", float("nan"), None) == "Codasip GmbH"  # missing text from pandas
    assert full_name("RealWear Switzerland AG") == "RealWear Switzerland AG"


def test_pretty_fact_fixes_university_names_only():
    assert pretty_fact("Worked with BERLINER HOCHSCHULE FUR TECHNIK on an EU research project.") == \
        "Worked with Berliner Hochschule für Technik on an EU research project."
    assert pretty_fact("Participant in EU project TRISTAN (HORIZON, 2022–2026).") == \
        "Participant in EU project TRISTAN (HORIZON, 2022–2026)."


def test_pretty_name_fixes_all_caps_and_legal_forms():
    assert pretty_name("CODASIP GMBH") == "Codasip GmbH"
    assert pretty_name("TECHNIKON FORSCHUNGS- UND PLANUNGSGESELLSCHAFT MBH") == \
        "Technikon Forschungs- und Planungsgesellschaft mbH"
    assert pretty_name("TECHNISCHE UNIVERSITAET MUENCHEN") == "Technische Universitaet Muenchen"


def test_pretty_name_keeps_names_the_company_wrote_in_mixed_case():
    assert pretty_name("RealWear Switzerland AG") == "RealWear Switzerland AG"
    assert pretty_name("") == ""
    assert pretty_name(None) == ""


def test_fmt_eur():
    assert fmt_eur(25_199_531) == "€25.2M"
    assert fmt_eur(330_681) == "€331k"
    assert fmt_eur(0) == "–"
    assert fmt_eur(None) == "–"


def test_cite_compacts_ranges():
    assert cite([3, 4, 5, 9]) == "3–5, 9"
    assert cite([1]) == "1"
    assert cite([]) == ""
    assert cite(list(range(1, 117))) == "1–4 …"


def test_memo_lede_every_sentence_has_footnotes():
    facts = [
        {"n": 1, "claim_type": "eic_accelerator",
         "value": "Received EIC Accelerator funding for RISCV (2022–2025)."},
        {"n": 2, "claim_type": "eu_grant", "value": "Coordinator in EU project RISCV (HORIZON, 2022–2025)."},
        {"n": 3, "claim_type": "eu_grant", "value": "Participant in EU project OLD (H2020, 2019–2021)."},
        {"n": 4, "claim_type": "university_partner",
         "value": "Worked with TECHNISCHE UNIVERSITAET DRESDEN on an EU research project."},
    ]
    lede = memo_lede("Codasip GmbH", facts)
    assert [c for _, c in lede] == ["2–3", "1", "4"]
    assert lede[0][0] == "Codasip GmbH has taken part in 2 EU-funded research projects since 2019."
    assert "RISCV (2022–2025)" in lede[1][0]
    assert "Technische Universitaet Dresden" in lede[2][0]
