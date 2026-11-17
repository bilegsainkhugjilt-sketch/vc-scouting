# Data-source register

Each source must be marked **Verified** (terms read on the official page, date noted) before we build on it.

| Source | What we take | Access rules | Status | Checked on |
|---|---|---|---|---|
| **CORDIS**: Horizon Europe (2021–27) and Horizon 2020 (2014–20) project files | Companies (SME flag, type, city, country, website), their EU projects, EU contribution, dates, research topics (EuroSciVoc), EIC participation | Free bulk CSV zips: `https://cordis.europa.eu/data/cordis-HORIZONprojects-csv.zip` (38 MB) and `https://cordis.europa.eu/data/cordis-h2020projects-csv.zip` (55 MB), both updated 10 Nov 2026. Licence: European Commission reuse notice (Decision 2011/833/EU; CORDIS legal notice: CC BY 4.0, credit required, changes indicated). Attribution we use: "Source: CORDIS, © European Union, CC BY 4.0". Files hold participant contact-form links but no person names; we don't store contact fields | ✅ **Verified** (EU Open Data Portal metadata + CORDIS legal notice) | 2026-11-14 |
| **EIC Accelerator** | "Selected by the EIC" signal | Accelerator grants **already appear in CORDIS** (topic codes contain `EIC` + `ACCELERATOR`; 151 DACH SMEs found), so no separate source is needed. Per-round PDFs on eic.ec.europa.eu exist as a cross-check (Commission legal notice: CC BY 4.0) | ✅ Verified (via CORDIS) | 2026-11-14 |
| **EPO Open Patent Services (OPS)** | Patent filings by applicant (no inventor names stored) | Registration required. Free up to 4 GB a week. About 10 searches a minute per IP, 1 request a second for family lookups. Over the threshold costs €2,800 a year, so we stay far below it | ✅ Registered and sign-in tested (`scripts/check_keys.py`). Not used for data yet (week 3) | 2026-11-16 |
| **Company websites** | What the company says it does, product stage, founding year, spin-out statements | Respect robots.txt, use an honest client name, fetch slowly, store text locally and show short quotes plus URL. Missing addresses found by domain guessing with name checks (D27) | In use: 152 companies with readable homepages (85 from CORDIS addresses, 67 more found by guessing); robots.txt refusals respected (D24, D27) | 2026-11-17 |
| **Claude API** | Startup check, criteria parsing, judgements, memos | Pay-as-you-go. Web search tool is $10 per 1,000 searches (not planned for MVP) | Pricing checked | 2026-11-14 |

## Rejected sources

| Source | Why not | Checked on |
|---|---|---|
| **EPO Deep Tech Finder** (dtf.epo.org) | No licence or reuse terms stated anywhere on the EPO's FAQ, terms of use or legal notice. The company list comes from Dealroom (a commercial database), and the app blocks automated access (HTTP 403). Republishing it in a public app is not clearly allowed. Fine for manual cross-checks only. v2 option: ask the EPO for written permission | 2026-11-14 |
| Handelsregister (handelsregister.de) | No API or bulk download; terms cap automated use at 60 lookups an hour. Manual spot checks only | 2026-11-14 |
| LinkedIn | Terms forbid scraping; project rule | — |
| Dealroom, PitchBook, Crunchbase | Paid; terms forbid redistribution | — |
| Arbeitsagentur Jobsuche API | Unofficial, undocumented endpoints; v2 at most | 2026-11-14 |
| Startupdetector | Commercial product (and evidence that the registration route is already solved) | 2026-11-14 |
