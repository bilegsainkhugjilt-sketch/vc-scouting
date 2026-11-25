# Data quality report, 2026-11-25 17:46

**Overall: PASS** (0 failed, 2 pending)

## Checks

| Check | Status | Value | Threshold |
|---|---|---|---|
| Facts with a verified source (URL, type, tier, retrieved_at, as_of) | PASS | 100.0% (12,619/12,619) | ≥ 98% |
| Dates in the future | PASS | 0 | 0 |
| Candidates with a country outside DACH | PASS | 0 | 0 |
| Quote-verification pass rate (AI statements) | PASS | 99.3% (1286/1295) | ≥ 95% |
| Legacy AI answers (made before the 17 Nov rules; failed parts quarantined, not gated) | INFO | 20 answers, 12/128 statements quarantined |  |
| Unsourced claims shown in outputs | PASS | 0 | 0 |
| Implausible founding years | PASS | 0 | 0 |
| Possible duplicate companies (for review, not auto-merged) | PASS | 0.47% (18/3825) | ≤ 1% |
| Fetched pages without stored text | INFO | 2 | 0 |
| Web pages older than 90 days | PASS | 0 |  |
| Open conflicts (all values kept, most frequent shown) | INFO | 0 |  |
| Quarantined records | INFO | 85 |  |
| Golden set | PENDING | 0/15 companies labelled | minimum 15 |
| Manual audit error rate | PENDING | 0/20 records checked in audit_2026-11-17.csv | < 5% |

## Record counts

| Table | Rows |
|---|---|
| organisations | 29,769 |
| candidates | 3,825 |
| evidence | 12,619 |
| pages | 564 |
| websites | 217 |
| startup_checks | 225 |
| conflicts | 0 |
| quarantine | 85 |

## Completeness (AI seed list)

| Field | Share |
|---|---|
| website (CORDIS or found) | 90% |
| readable homepage | 88% |
| AI startup check | 66% |

## Details

- **Legacy AI answers (made before the 17 Nov rules; failed parts quarantined, not gated):** re-run them under the current rules (~$0.65 for 20) to include them in the pass rate
- **Possible duplicate companies (for review, not auto-merged):** CYBERGRID GMBH = CYBERGRID GMBH & CO KG; KIELER MEERESFARM GMBH = KIELER MEERESFARM GMBH & CO KG; EUTEMA GMBH = EUTEMA RESEARCH SERVICES GMBH; ATE ANTRIEBSTECHNIK UND ENTWICKLUNGS GMBH = ATE ANTRIEBSTECHNIK UND ENTWICKLUNGS GMBH & CO.KG; UBIMET GMBH = UBIMET GMBH; NANOSURF AG = NANOSURF GMBH; PICOQUANT INNOVATIONS GMBH = PicoQuant GmbH; G.TEC MEDICAL ENGINEERING GMBH = GUGER TECHNOLOGIES OG; EUROPEAN RISK & RESILIENCE INSTITUTE (EU-VRI) EWIV = EUROPEAN RISK & RESILIENCE INSTITUTE (EU-VRI) EWIV
- **Fetched pages without stored text:** a page that is JavaScript-only yields no text; it is simply not used as a source
- **Open conflicts (all values kept, most frequent shown):** {}
- **Quarantined records:** {"founded_year": 12, "spinout_of": 2, "startup_reasons": 4, "name not in the description": 1, "ai_reasons": 3, "address did not appear in the search results": 1, "page doesn't show the company name": 24, "address not in the visible search results, and only one name check passed": 6, "no website found": 13, "site not reachable (ConnectError)": 8, "site answered 403": 6, "robots.txt disallows us": 4, "site not reachable (ReadTimeout)": 1}
