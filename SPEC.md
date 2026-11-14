# SPEC: Spin-out Scout

> Status: **draft v1, 2026-11-14.** Agreed concept, not yet built. Items marked **[OPEN]** still need a decision.

## 1. One-line pitch

Type an investment thesis and get a ranked shortlist of European university spin-outs that fit it. Every match shows *why* it fits, every fact links to an official source, and a one-page first-screen memo is one click away.

## 2. The problem

- Analysts at deep-tech seed funds want to meet spin-outs **before** a funding round is announced.
- The earliest public traces of a spin-out are usually **EU research grants and patent filings**, not press coverage.
- Those traces exist in official databases (CORDIS, EPO), but they are scattered, awkward to search and never tied to a fund's thesis.
- Commercial platforms (Dealroom, PitchBook, Harmonic) cover this partly, cost thousands per seat and score companies as a black box.

## 3. Who it is for

**Primary user:** an analyst or associate at an early-stage deep-tech fund investing in European research spin-outs. Typical examples are High-Tech Gründerfonds, UVC Partners and university-linked funds.

**The job it does:** "Give me a defensible first list of spin-outs that fit our thesis, and enough cited facts on each to decide whether to take a first call."

**Secondary user (demo audience):** VC and venture-builder hiring managers watching a 2-minute demo.

## 4. Core workflow (the MVP)

1. **Write the thesis.** Plain-language text, e.g. *"Pre-seed/seed university spin-outs in DACH working on industrial AI or robotics, ideally with EU grant funding and at least one patent filing."*
2. **Turn it into criteria.** The tool converts the thesis into a visible, editable checklist:
   - **Hard filters:** geography, founding year, entity type. These run as plain database queries, with no AI.
   - **Soft criteria:** sector fit, technology depth, university link, early traction signals. The AI judges these.
3. **Get a shortlist.** A ranked table. Each row shows the overall score, plus a met / partly met / not met mark for every criterion with the evidence behind it.
4. **Drill down.** A company page lists all stored facts (grants, patents, website statements), each with its source link and retrieval date.
5. **Write the memo.** A one-page first-screen memo with these sections:
   - What they do
   - Why it fits the thesis
   - Evidence (grants, patents, team-level signals)
   - Open questions for the first call
   - Red flags and unknowns

   Every sentence that states a fact cites an evidence ID.
6. **Export.** Download the shortlist (CSV) and memos (Markdown or PDF).

## 5. The transparency rule (core design principle)

- All facts live in an **evidence table**. Each row holds: company, claim type, value, source URL, source name, retrieval date and a short excerpt.
- The AI may only **reason over evidence it is given**. Every factual statement it writes must reference an evidence ID.
- A validation step **rejects or flags** any memo sentence that states a fact without a valid evidence ID. The UI shows "unsupported" rather than hiding the problem.
- The score is a **visible weighted sum of per-criterion judgements**, not one opaque number.

This is the main thing that separates the project from a ChatGPT prompt, and it is the main interview story.

## 6. Data sources (MVP)

Full register with access rules and verification status: [`docs/data-sources.md`](docs/data-sources.md).

| Source | Used for | Access | Cost |
|---|---|---|---|
| EPO Deep Tech Finder | Seed list of spin-outs with university links | Free web tool, CSV export. **Reuse terms still to verify** | €0 |
| CORDIS (EU research projects) | EU grants per organisation: project, amount, dates | Open bulk download (EU Open Data Portal) | €0 |
| EIC Accelerator results | "Selected by the EIC" signal | Official lists on EIC pages | €0 |
| EPO Open Patent Services (OPS) | Patent filings per applicant | Free after registration, ≤4 GB a week, ~10 searches a minute | €0 |
| Company websites | What they do, product status | Polite fetching that respects robots.txt | €0 |
| Claude API | Criteria parsing, per-criterion judgements, memo writing | Pay-as-you-go | see §9 |

**Fallback if the Deep Tech Finder can't be reused:** build the seed list from CORDIS participants that are SMEs, cross-referenced with EPO applicants. It is smaller but fully open.

**Not used, on purpose:** LinkedIn (its terms forbid it), Handelsregister bulk lookups (capped at 60 an hour, no bulk access), paid databases.

## 7. MVP scope

**In scope:**
- One demo slice of 200–500 spin-outs from **one region and one or two sectors**.
  - Region: DACH, proposed.
  - Sector: **[OPEN]**, see §12.
- Free-text thesis → editable criteria → ranked, explained shortlist.
- Company detail page with cited evidence.
- First-screen memo with citations and validation.
- CSV and Markdown export.
- Public demo: pre-computed results anyone can browse, plus a password-protected live mode so strangers can't spend API credit.
- One-command local setup.

**Out of scope for the MVP (these become the v2 list):**
- Coverage of all of Europe or all sectors.
- Weekly monitoring and alerts (the "signal monitor"; could use n8n in v2).
- Inbound mode: pasting any URL or deck.
- CRM or pipeline tracking, user accounts, collaboration.
- Founder profiles or any people-level scoring.
- Web traffic, hiring and GitHub signals.
- Mobile layout.

## 8. Privacy and GDPR

- We store **company-level** data.
- Patent records contain inventor names, which are personal data. **We do not store inventor names.** We store only the applicant (company or university), title, dates and the patent number or link.
- Founder names appear only if the company's own website publishes them, and only as plain text in evidence excerpts. No profiles, no scoring of people.
- Everything comes from public, official or company-published sources, with the source logged.
- The README states what we collect, why, and how to request removal.

## 9. Stack and running costs

| Part | Choice | Why |
|---|---|---|
| Language | Python 3.12 | Jun can read it. Every library we need supports it (the installed 3.15 is too new for some, see DECISIONS) |
| Storage | SQLite (one file) | No server, free, easy to inspect, enough for thousands of companies |
| UI | Streamlit | Fastest way to a clickable web app in pure Python. Free public hosting |
| AI | Claude API via the official `anthropic` Python SDK | Strong at structured, cited reasoning |
| Hosting | Streamlit Community Cloud (free) from a public GitHub repo | Gives the public demo link |

**Monthly cost estimate** (prices checked 2026-11-14, per million tokens, input / output):

| | Opus 5.5 ($4 / $20) | Sonnet 5.5 ($2 / $10) | Haiku 5.5 ($0.10 / $0.50) |
|---|---|---|---|
| One memo (~15k tokens in, ~2.5k out) | ~$0.11 | ~$0.06 | ~$0.003 |
| Scoring 50 pre-filtered companies | ~$1.10 | ~$0.55 | ~$0.03 |
| **Typical month (dev + demos)** | **~$15–25** | **~$5–12** | **<$1** |

- **Default model:** Claude Opus 5.5.
- **[OPEN]** Jun decides whether to switch some steps, e.g. bulk scoring, to a cheaper model after comparing outputs on five real memos.
- **Spending cap:** set a monthly limit in the Anthropic Console. Proposed: $20.
- **Hosting and data:** €0.

## 10. Definition of done (early January 2027)

- [ ] Works end to end on real data for one real thesis.
- [ ] Every shortlisted company shows its sources and per-criterion reasons.
- [ ] Every memo fact cites evidence; unsupported claims are flagged.
- [ ] Public demo link works, and local setup is one command.
- [ ] README with screenshots, the "why this exists" story, and the privacy note.
- [ ] 2-minute demo video script.
- [ ] 3–4 line CV/LinkedIn description.
- [ ] v2 list for VC conversations.
- [ ] Tested by at least one real VC analyst, with feedback written down.

## 11. Week-by-week plan

Budget: 4–8 hours a week, about 40 hours in total. Each week ends with something Jun can run and look at.

| Week | Dates | Goal | You can see… | Hours |
|---|---|---|---|---|
| 1 | 16–22 Nov | **Verify and set up.** Check the Deep Tech Finder terms, download CORDIS, register for EPO OPS, collect EIC lists. Pick the demo sector. Set up Python 3.12 and an Anthropic account (with Jun's OK) | The data-source register filled in and raw files downloaded | 4–6 |
| 2 | 23–29 Nov | **Company database.** Load and merge the sources into SQLite, de-duplicate names, build the evidence table | A Streamlit page listing the companies with filters | 5–7 |
| 3 | 30 Nov–6 Dec | **Enrichment.** Attach CORDIS grants, EPO patents and website summaries to each company as evidence rows | A company page with cited facts | 5–7 |
| 4 | 7–13 Dec | **Thesis → shortlist.** Turn the thesis into editable criteria, run hard filters in SQL and soft criteria with Claude, produce a weighted score | A ranked shortlist with "why it matched" | 6–8 |
| 5 | 14–20 Dec | **Memos.** Cited memo generation, a validation check for unsupported claims, export | A one-page memo per company | 5–7 |
| 6 | 21–27 Dec | **Light week (holidays).** Send the demo to 1–2 analysts, log feedback, fix the worst issues | Written feedback notes | 2–4 |
| 7 | 28 Dec–3 Jan | **Ship.** Deploy to Streamlit Cloud, add demo mode and a password for live runs, take README screenshots | A public link | 4–6 |
| 8 | 4–10 Jan | **Pitch pack.** Demo video script, CV/LinkedIn text, v2 list, buffer | Demo-ready | 3–5 |

**If we fall behind, cut in this order:** PDF export → website summaries → EIC signal → second sector. Never cut the evidence and citation system.

## 12. Open decisions

1. **[OPEN] Demo sector.** Candidates: industrial AI/robotics, climate/energy hardware, medtech, semiconductors/quantum. Decide in week 1 based on which has the most DACH spin-outs in the data.
2. **[OPEN] Anthropic API account and spending cap.** Needs Jun's approval: a paid, pay-as-you-go service.
3. **[OPEN] Model mix.** Opus 5.5 by default. Jun decides after comparing output quality.
4. **[OPEN] Python 3.12 install method.** Either `uv` (recommended: one tool that manages Python versions and packages) or the python.org installer.
5. **[OPEN] Bachelor thesis link.** Not linked for now. Revisit in January.
