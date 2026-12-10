# Data quality report, 2026-12-10 09:57

**Overall: PASS** (0 failed, 2 pending)

## Checks

| Check | Status | Value | Threshold |
|---|---|---|---|
| Facts with a verified source (URL, type, tier, retrieved_at, as_of) | PASS | 100.0% (12,864/12,864) | ≥ 98% |
| Dates in the future | PASS | 0 | 0 |
| Candidates with a country outside DACH | PASS | 0 | 0 |
| Quote-verification pass rate (AI statements) | PASS | 99.4% (2542/2558) | ≥ 95% |
| Unsourced claims shown in outputs | PASS | 0 | 0 |
| Implausible founding years | PASS | 0 | 0 |
| Possible duplicate companies (for review, not auto-merged) | PASS | 0.45% (18/4042) | ≤ 1% |
| Fetched pages without stored text | INFO | 2 | 0 |
| Web pages older than 90 days | PASS | 0 |  |
| Open conflicts (all values kept, most frequent shown) | INFO | 0 |  |
| Quarantined records | INFO | 159 |  |
| Golden set | PENDING | 0/15 companies labelled | minimum 15 |
| Manual audit error rate | PENDING | 0/20 records checked in audit_2026-11-17.csv | < 5% |
| Analyst overrides | INFO | no reviews yet | reported |

## Record counts

| Table | Rows |
|---|---|
| organisations | 29,982 |
| candidates | 4,042 |
| evidence | 12,864 |
| pages | 939 |
| websites | 211 |
| startup_checks | 381 |
| conflicts | 0 |
| quarantine | 159 |

## Completeness (AI seed list)

| Field | Share |
|---|---|
| website (CORDIS or found) | 93% |
| readable homepage | 86% |
| AI startup check | 66% |

## Details

- **Possible duplicate companies (for review, not auto-merged):** CYBERGRID GMBH = CYBERGRID GMBH & CO KG; KIELER MEERESFARM GMBH = KIELER MEERESFARM GMBH & CO KG; EUTEMA GMBH = EUTEMA RESEARCH SERVICES GMBH; ATE ANTRIEBSTECHNIK UND ENTWICKLUNGS GMBH = ATE ANTRIEBSTECHNIK UND ENTWICKLUNGS GMBH & CO.KG; UBIMET GMBH = UBIMET GMBH; NANOSURF AG = NANOSURF GMBH; PICOQUANT INNOVATIONS GMBH = PicoQuant GmbH; G.TEC MEDICAL ENGINEERING GMBH = GUGER TECHNOLOGIES OG; EUROPEAN RISK & RESILIENCE INSTITUTE (EU-VRI) EWIV = EUROPEAN RISK & RESILIENCE INSTITUTE (EU-VRI) EWIV
- **Fetched pages without stored text:** a page that is JavaScript-only yields no text; it is simply not used as a source
- **Open conflicts (all values kept, most frequent shown):** {}
- **Quarantined records:** {"startup_reasons": 6, "name not in the description": 13, "founded_year": 4, "ai_reasons": 3, "address did not appear in the search results": 1, "page doesn't show the company name": 25, "address not in the visible search results, and only one name check passed": 6, "no website found": 15, "site not reachable (ConnectError)": 9, "site answered 403": 7, "robots.txt disallows us": 5, "site not reachable (ReadTimeout)": 1, "website belongs to a different organisation (city check and identity check both failed, D47)": 54, "site doesn't show the city Zug (no_city)": 1, "site doesn't show the city Dubendorf (no_city)": 1, "what_they_do": 1, "spinout_of": 2, "no longer on the TU Wien Informatics spin-offs list we use": 4, "15 words (max 12)": 1}
- **Analyst overrides:** the 'Overrule the AI' button in the company panel
