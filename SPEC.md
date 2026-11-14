# SPEC: Spin-out Scout

> Status: **draft v2, 2026-11-14** (updated with week 1 data findings). Agreed concept, not yet built. Items marked **[OPEN]** still need a decision.

## 1. One-line pitch

Type an investment thesis and get a ranked shortlist of research-backed AI startups and university spin-outs (DACH first) that fit it. Every match shows *why* it fits, every fact links to an official source, and a one-page first-screen memo is one click away.

## 2. The problem

- Analysts at deep-tech seed funds want to meet spin-outs **before** a funding round is announced.
- The earliest public traces of a spin-out are usually **EU research grants and patent filings**, not press coverage.
- Those traces exist in official databases (CORDIS, EPO), but they are scattered, awkward to search and never tied to a fund's thesis.
- Commercial platforms (Dealroom, PitchBook, Harmonic) cover this partly, cost thousands per seat and score companies as a black box.

## 3. Who it is for

**Primary user:** an analyst or associate at an early-stage fund investing in **AI and deep-tech startups with research roots** in the DACH region. Typical examples are High-Tech Gründerfonds, UVC Partners and university-linked funds.

**The job it does:** "Give me a defensible first list of spin-outs that fit our thesis, and enough cited facts on each to decide whether to take a first call."

**Secondary user (demo audience):** VC and venture-builder hiring managers watching a 2-minute demo.

## 4. Core workflow (the MVP)

0. **(Behind the scenes) Startup check.** For each company in the seed list, Claude answers two questions with cited reasons:
   - Is it a venture-style startup? This keeps consultancies and subsidiaries off the shortlist.
   - Is AI core to its product, or just a side feature?

   Analysts can see and override both labels.
1. **Write the thesis.** Plain-language text, e.g. *"Pre-seed/seed AI startups in DACH with university roots, applying AI to industry or health, ideally with EU grant funding and at least one patent filing."*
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
| CORDIS (EU research projects, Horizon 2020 + Horizon Europe) | **Seed list** of DACH startup-like companies, plus their EU grants, topics and EIC Accelerator wins | Open bulk CSV, CC BY 4.0 ✅ verified | €0 |
| EPO Open Patent Services (OPS) | Patent filings per applicant | Free after registration, ≤4 GB a week, ~10 searches a minute | €0 |
| Company websites | What they do, founding year, spin-out statements, product status | Polite fetching that respects robots.txt | €0 |
| Claude API | Startup check, criteria parsing, per-criterion judgements, memo writing | Pay-as-you-go | see §9 |

**Seed-list definition (from week 1 data):** an organisation in Germany, Austria or Switzerland that is flagged as an SME, is private for-profit, has worked on an EU project with a university from its own country, and has a project starting in 2021 or later. That gives **1,211 companies** across all sectors.

**Known noise:** a random sample of 15 included consultancies, a fruit farm and foreign subsidiaries next to real spin-outs (e.g. EXTOLL). So the pipeline needs a **startup check** step: Claude classifies each company as "venture-style startup / not" from its website and CORDIS text, with cited reasons, before any ranking.

**Dropped:** the EPO Deep Tech Finder. It states no reuse licence, and its company data comes from Dealroom (see `docs/data-sources.md` and DECISIONS D10).

**Not used, on purpose:** LinkedIn (its terms forbid it), Handelsregister bulk lookups (capped at 60 an hour, no bulk access), paid databases.

## 7. MVP scope

**In scope:**
- One demo slice from **one region and one or two sectors**.
  - Region: DACH (Germany, Austria, Switzerland).
  - Focus: **research-backed AI startups, any sector.** AI is the core technology; it can be applied to industry, health, climate or anything else. Decided 2026-11-14 (DECISIONS D16). Week 1 data: 337 candidates before the startup check, 21 of them EIC Accelerator winners. The sector the AI is applied to becomes a filter inside the thesis.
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
| 1 | 14–22 Nov | **Verify and set up.** ✅ Deep Tech Finder checked (dropped), ✅ CORDIS verified and downloaded, ✅ EIC found inside CORDIS, ✅ sector counts. To do: register for EPO OPS, install Python 3.12, Anthropic account (with Jun's OK) | The data-source register filled in and raw files downloaded | 4–6 |
| 2 | 23–29 Nov | **Company database.** Load CORDIS into SQLite, build the seed list and the evidence table, run a first startup check on the chosen sector | A Streamlit page listing the companies with filters and startup labels | 5–7 |
| 3 | 30 Nov–6 Dec | **Enrichment.** Attach CORDIS grants, EPO patents and website summaries to each company as evidence rows | A company page with cited facts | 5–7 |
| 4 | 7–13 Dec | **Thesis → shortlist.** Turn the thesis into editable criteria, run hard filters in SQL and soft criteria with Claude, produce a weighted score | A ranked shortlist with "why it matched" | 6–8 |
| 5 | 14–20 Dec | **Memos.** Cited memo generation, a validation check for unsupported claims, export | A one-page memo per company | 5–7 |
| 6 | 21–27 Dec | **Light week (holidays).** Send the demo to 1–2 analysts, log feedback, fix the worst issues | Written feedback notes | 2–4 |
| 7 | 28 Dec–3 Jan | **Ship.** Deploy to Streamlit Cloud, add demo mode and a password for live runs, take README screenshots | A public link | 4–6 |
| 8 | 4–10 Jan | **Pitch pack.** Demo video script, CV/LinkedIn text, v2 list, buffer | Demo-ready | 3–5 |

**If we fall behind, cut in this order:** PDF export → patents (EPO OPS) → second sector. Never cut the evidence and citation system.

## 12. Open decisions

1. ~~Demo sector~~ **Resolved 2026-11-14:** research-backed AI startups, any sector (D16). Week 1 counts (DACH candidates / all DACH SMEs / EIC Accelerator):
   - AI as core technology, any sector: 337 / 726 / 21 ← **chosen**
   - Industrial AI & robotics: 343 / 783 / 33
   - Climate & energy hardware: 224 / 597 / 8
   - Semiconductors, quantum & photonics: 170 / 285 / 11
   - Medtech: 62 / 152 / 11

   If the startup check leaves fewer than ~80 real AI startups, loosen the "active since 2021" rule or add robotics.
2. **[OPEN] Anthropic API account and spending cap.** Needs Jun's approval: a paid, pay-as-you-go service.
3. **[OPEN] Model mix.** Opus 5.5 by default. Jun decides after comparing output quality.
4. ~~Python 3.12 install~~ **Resolved 2026-11-14:** python.org 3.12.10 installed, `.venv` created, versions pinned (see DECISIONS D13, D15).
5. **[OPEN] Bachelor thesis link.** Not linked for now. Revisit in January.
