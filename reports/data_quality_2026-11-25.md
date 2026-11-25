# Data quality report, 2026-11-25 17:21

**Overall: PASS** (0 failed, 2 pending)

## Checks

| Check | Status | Value | Threshold |
|---|---|---|---|
| Facts with a verified source (URL, type, tier, retrieved_at, as_of) | PASS | 100.0% (12,619/12,619) | ≥ 98% |
| Dates in the future | PASS | 0 | 0 |
| Candidates with a country outside DACH | PASS | 0 | 0 |
| Quote-verification pass rate (AI statements) | PASS | 99.4% (1070/1077) | ≥ 95% |
| Legacy AI answers (made before the 17 Nov rules; failed parts quarantined, not gated) | INFO | 20 answers, 12/128 statements quarantined |  |
| Unsourced claims shown in outputs | PASS | 0 | 0 |
| Implausible founding years | PASS | 0 | 0 |
| Possible duplicate companies (for review, not auto-merged) | PASS | 0.37% (14/3825) | ≤ 1% |
| Fetched pages without stored text | INFO | 1 | 0 |
| Web pages older than 90 days | PASS | 0 |  |
| Open conflicts (all values kept, most frequent shown) | INFO | 0 |  |
| Quarantined records | INFO | 21 |  |
| Golden set | PENDING | 0/15 companies labelled | minimum 15 |
| Manual audit error rate | PENDING | 0/20 records checked in audit_2026-11-17.csv | < 5% |

## Record counts

| Table | Rows |
|---|---|
| organisations | 29,769 |
| candidates | 3,825 |
| evidence | 12,619 |
| pages | 429 |
| websites | 145 |
| startup_checks | 189 |
| conflicts | 0 |
| quarantine | 21 |

## Completeness (AI seed list)

| Field | Share |
|---|---|
| website (CORDIS or found) | 70% |
| readable homepage | 66% |
| AI startup check | 55% |

## Details

- **Legacy AI answers (made before the 17 Nov rules; failed parts quarantined, not gated):** re-run them under the current rules (~$0.65 for 20) to include them in the pass rate
- **Possible duplicate companies (for review, not auto-merged):** CYBERGRID GMBH = CYBERGRID GMBH & CO KG; KIELER MEERESFARM GMBH = KIELER MEERESFARM GMBH & CO KG; EUTEMA GMBH = EUTEMA RESEARCH SERVICES GMBH; ATE ANTRIEBSTECHNIK UND ENTWICKLUNGS GMBH = ATE ANTRIEBSTECHNIK UND ENTWICKLUNGS GMBH & CO.KG; UBIMET GMBH = UBIMET GMBH; NANOSURF AG = NANOSURF GMBH; EUROPEAN RISK & RESILIENCE INSTITUTE (EU-VRI) EWIV = EUROPEAN RISK & RESILIENCE INSTITUTE (EU-VRI) EWIV
- **Fetched pages without stored text:** a page that is JavaScript-only yields no text; it is simply not used as a source
- **Open conflicts (all values kept, most frequent shown):** {}
- **Quarantined records:** {"founded_year": 12, "spinout_of": 2, "startup_reasons": 3, "name not in the description": 1, "ai_reasons": 2, "address did not appear in the search results": 1}
