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


def test_first_sentence_drops_brackets_and_keeps_one_sentence():
    from spinout_scout.present import first_sentence
    assert first_sentence("QuantPi sells a platform that tests AI systems (LLMs, RAG) before deployment. "
                          "It reports risk.") == "QuantPi sells a platform that tests AI systems before deployment."
    assert first_sentence("Builds e.g. sensors for 3.5 GHz radios") == "Builds e.g. sensors for 3.5 GHz radios"
    assert first_sentence(None) == ""
    assert first_sentence(float("nan")) == ""


def test_short_org():
    from spinout_scout.present import short_org
    assert short_org("CISPA - Helmholtz Center for Information Security and Saarland University") == "CISPA"
    assert short_org("German Research Center for Artificial Intelligence (DFKI)") == "DFKI"
    assert short_org("Charité Berlin") == "Charité Berlin"


RES = {
    "is_startup": "yes", "ai_core": "yes", "founded_year": "2020", "founded_sources": ["W2"],
    "spinout_of": "CISPA - Helmholtz Center", "spinout_sources": ["W2"],
    "startup_reasons": [{"text": "Young company.", "sources": ["W2"]}],
    "ai_reasons": [{"text": "The core product is an AI testing engine (for LLMs). Built on research.", "sources": ["W1"]}],
    "source_map": {"W1": {"url": "https://a.example/"}, "W2": {"url": "https://a.example/about"}},
}
FACTS = [{"claim_type": "eic_accelerator", "value": "EIC", "source_url": "https://cordis.example/1"},
         {"claim_type": "university_partner", "value": "Worked with SAARLAND UNIVERSITY on an EU research project.",
          "source_url": "https://cordis.example/2"}]


def test_why_items_for_a_shortlisted_company_cite_every_item():
    from spinout_scout.present import why_items
    heading, items = why_items(RES, FACTS, eic=True)
    assert heading == "Why it's on the list"
    assert [i["text"] for i in items] == ["A real startup: founded 2020, spun out of CISPA",
                                          "AI is the product: the core product is an AI testing engine",
                                          "Won the EU's top startup programme (EIC Accelerator)"]
    assert all(i["url"] for i in items)
    _, items = why_items(RES, FACTS, eic=False)
    assert items[-1]["text"] == "Does EU research with Saarland University"


def test_why_items_for_a_rejected_company_show_the_no():
    from spinout_scout.present import why_items
    res = dict(RES, ai_core="no", ai_reasons=[{"text": "It sells cryogenic coolers.", "sources": ["W1"]}])
    heading, items = why_items(res, FACTS, eic=False)
    assert heading == "Why it's not on the list"
    assert items == [{"mark": "✕", "text": "AI isn't the product: it sells cryogenic coolers", "url": "https://a.example/",
                     "basis": ""}]


def test_wave_keyframes_go_out_and_back_and_end_at_rest():
    from spinout_scout.present import wave_keyframes
    css, period = wave_keyframes("w", 8, step=80, half=170, pause=360)
    assert period == 2 * 7 * 80 + 2 * 170 + 360
    assert css.count("@keyframes w") == 8
    # the first and last letters rise once, the middle ones twice (out and back)
    first, middle = css.split("\n")[0], css.split("\n")[3]
    assert first.count("translateY(-0.08em)") == 2      # one rise (peak held for 0 ms = 2 frames)
    assert middle.count("translateY(-0.08em)") == 4     # two rises
    assert all(line.endswith("100%{transform:translateY(0)}}") for line in css.split("\n"))


def test_why_items_explain_an_unconfirmed_age():
    from spinout_scout.present import why_items
    res = dict(RES, is_startup="unclear", age_check={"year": "", "verified": False})
    heading, items = why_items(res, FACTS, eic=False)
    assert heading == "Not clear yet: age not confirmed"
    assert items[0]["mark"] == "?" and "founding year couldn't be verified" in items[0]["text"]
    assert items[1]["text"].startswith("AI is the product")


def test_funding_line_shows_only_verified_details():
    from spinout_scout.present import funding_line, nice_date
    assert nice_date("2024-10") == "Oct 2024" and nice_date("2023") == "2023"
    assert funding_line("Series B", "USD 34 million", "2024-10", "Fund A, Fund B", 1) == \
        "Series B · USD 34 million · Oct 2024 · Fund A, Fund B"
    assert funding_line("Series A", "USD 20.8 million", "2025-01", "X", 0).startswith("A round was reported")
    assert funding_line("", "", "", "", 0).startswith("None found in our web search")
    assert funding_line(None, None, None, None, None) == ""
    assert funding_line(None, None, None, None, float("nan")) == ""


def test_memo_has_the_key_sections_and_no_empty_claims():
    from spinout_scout.present import memo_markdown
    memo = memo_markdown(dict(name="QuantPi", legal="QuantPi GmbH", place="Saarbrücken, Germany",
                              website="https://www.quantpi.com", sector="Enterprise software & AI infrastructure",
                              verdict="Shortlisted", one_liner="Tests business AI systems", what="Sells AI testing.",
                              what_sources=["https://www.quantpi.com"], why_heading="Why it's on the list",
                              why_items=[{"mark": "✓", "text": "A real startup: founded 2020", "url": "https://q/about"}],
                              founded="2020", founded_source="https://q/about", funding="Pre-Seed · EUR 2.5 million · 2021",
                              funding_source="https://news/x", eu_funding="€2.5M", eu_since="2024", eic=True,
                              sources=[("homepage", "https://www.quantpi.com")], checked_on="2026-11-18",
                              today="2026-12-03"))
    for part in ("# QuantPi: first-screen memo", "**Verdict:** Shortlisted", "## Why it's on the list",
                 "- ✓ A real startup: founded 2020 (https://q/about)", "Latest funding round: Pre-Seed",
                 "## Sources", "not an investment recommendation"):
        assert part in memo


def test_why_items_name_a_university_spinoff():
    from spinout_scout.present import why_items
    facts = [{"claim_type": "university_spinoff", "value": "Listed by EPFL ...", "source_url": "https://epfl.example"}]
    _, items = why_items(RES, facts, eic=False)
    assert items[-1] == {"mark": "✓", "text": "Spun out of EPFL (the university's own startup register)",
                         "url": "https://epfl.example", "basis": "record"}


def test_epfl_is_not_named_twice():
    from spinout_scout.present import why_items
    facts = [{"claim_type": "university_spinoff", "value": "Listed by EPFL ...", "source_url": "https://epfl.example"}]
    res = dict(RES, spinout_of="EPFL (lab LESO-PB)")
    _, items = why_items(res, facts, eic=False)
    assert sum("EPFL" in i["text"] for i in items) == 1


def test_ai_conclusions_are_labelled_in_panel_and_memo():
    from spinout_scout.present import AI_READING, AI_READING_NOTE, memo_markdown, why_items
    res = dict(RES, founded_year="", spinout_of="",
               startup_reasons=[{"text": "Young product company.", "sources": ["W1"], "basis": "inferred"}],
               ai_reasons=[{"text": "Sells an AI model.", "sources": ["W1"], "basis": "stated"}])
    _, items = why_items(res, [], False)
    assert [i["basis"] for i in items[:2]] == ["inferred", "stated"]
    memo = memo_markdown(dict(name="X", legal="X GmbH", place="Austria", website="", sector="", verdict="Shortlisted",
                              one_liner="", what="", what_sources=[], why_heading="Why", why_items=items,
                              founded="", founded_source="", funding="", funding_source="", eu_funding="–",
                              eu_since="", eic=False, sources=[], checked_on="2026-12-03", today="2026-12-03"))
    assert f"A real startup: young product company *({AI_READING})*" in memo and AI_READING_NOTE in memo
    assert f"AI is the product: sells an AI model *({AI_READING})*" not in memo


def test_demo_copy_removes_person_names():
    from spinout_scout.demo import public_quote, redact, redact_answer
    assert redact("founded by Jane Roe and John Doe, both engineers") == "founded by [name], both engineers"
    assert redact("Dr. Jane Roe leads research") == "[name] leads research"
    assert redact("It sells AI to Siemens Healthineers.") == "It sells AI to Siemens Healthineers."
    assert public_quote("Prewave was founded in 2017 by Jane Roe, John Doe.") == ""
    assert public_quote("We build AI sprayers for farms.") == "We build AI sprayers for farms."
    res = redact_answer({"startup_reasons": [{"text": "CEO Jane Roe runs it.", "quote": "Jane Roe, CEO"}],
                         "ai_reasons": [], "founded_quote": "Founded 2019 by Jane Roe", "spinout_quote": "",
                         "spinout_of": "EPFL"})
    assert res["startup_reasons"][0] == {"text": "CEO [name] runs it.", "quote": ""}
    assert res["founded_quote"] == "" and res["spinout_of"] == "EPFL"
