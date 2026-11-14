# Data-source register

Each source must be marked **Verified** (terms read on the official page, date noted) before we build on it. "Checked" means only seen in secondary sources so far.

| Source | What we take | Access rules (as known) | Status | Checked on |
|---|---|---|---|---|
| **EPO Deep Tech Finder** | List of spin-outs and startups with EPO patent applications; university links | Free web tool with CSV export. Built on EPO data plus Dealroom startup data, so **reuse terms may restrict republishing** | ⚠️ To verify (terms page) | 2026-11-14 (secondary) |
| **CORDIS**: Horizon Europe and Horizon 2020 projects and participants | Grants per organisation: project, role, EU contribution, dates, SME flag | Free bulk downloads (CSV/JSON/XML) via CORDIS and the EU Open Data Portal. Data API needs EU Login | Checked; confirm licence (expected EU reuse policy / CC BY 4.0) | 2026-11-14 |
| **EIC Accelerator results** | Companies selected in each round | Official lists linked from EIC news pages; older ones as PDFs on the Funding & Tenders Portal | Checked; confirm format per round | 2026-11-14 |
| **EPO Open Patent Services (OPS)** | Patent filings by applicant (no inventor names stored) | Registration required. Free up to 4 GB a week. About 10 searches a minute per IP; 1 request a second for family lookups. Over the threshold costs €2,800 a year, so we stay far below it | Checked (EPO fair-use charter) | 2026-11-14 |
| **Company websites** | What the company says it does, product stage | Respect robots.txt, identify the client generically, fetch slowly, store short excerpts plus URL | Rule set; check per site | n/a |
| **Claude API** | Criteria parsing, judgements, memos | Pay-as-you-go. Web search tool is $10 per 1,000 searches if ever used (not planned for MVP) | Pricing checked | 2026-11-14 |

## Rejected sources

| Source | Why not |
|---|---|
| Handelsregister (handelsregister.de) | No API or bulk download; terms cap automated use at 60 lookups an hour. Manual spot checks only |
| LinkedIn | Terms forbid scraping; project rule |
| Dealroom, PitchBook, Crunchbase | Paid; terms forbid redistribution |
| Arbeitsagentur Jobsuche API | Unofficial, undocumented endpoints; v2 at most |
| Startupdetector | Commercial product (and evidence that the registration route is already solved) |
