"""The one-liner guard: the AI may reword the verified description, never add to it."""
from spinout_scout.check.tagline import tagline_problems

DESC = ("QuantPi sells a software platform that tests and validates enterprise AI systems (LLMs, RAG pipelines) "
        "before and after deployment. It reports risk with 95% confidence intervals.")


def test_a_faithful_rewording_passes():
    assert tagline_problems("Tests whether a company's AI systems are safe", DESC) == []
    assert tagline_problems("Tests enterprise AI and LLMs before deployment", DESC) == []


def test_new_numbers_names_and_long_lines_are_caught():
    assert tagline_problems("Tests AI for 500 enterprise customers", DESC) == ["number not in the description: 500"]
    assert tagline_problems("Tests AI systems for Siemens and Bosch", DESC) == [
        "name not in the description: Siemens", "name not in the description: Bosch"]
    long = "Tests and validates enterprise AI systems before and after deployment with confidence and rigour"
    assert tagline_problems(long, DESC) == ["14 words (max 12)"]
    assert tagline_problems("", DESC) == ["empty"]


def test_numbers_that_are_in_the_description_are_fine():
    assert tagline_problems("Reports AI risk with 95% confidence", DESC) == []


def test_compounds_with_an_allowed_acronym_pass():
    assert tagline_problems("Runs EU-funded research projects", "Coordinates research projects.") == []
    assert tagline_problems("Runs Siemens-backed projects", "Coordinates research projects.") == [
        "name not in the description: Siemens-backed"]


def test_plurals_possessives_and_country_adjectives():
    desc = "A Zurich company that sells loyalty cards to shops in Switzerland and prints secure IDs."
    assert tagline_problems("Sells digital loyalty cards to Swiss shops", desc) == []
    assert tagline_problems("Shrinks IT's environmental footprint", "Green IT consulting.") == []
    assert tagline_problems("Makes anti-counterfeit printing for IDs", desc) == []
    assert tagline_problems("Sells loyalty cards to Swiss shops", "Sells loyalty cards.") == ["name not in the description: Swiss"]
