# Progress

## Status (2026-11-14, end of day 1)
**Phase:** Week 1 done. **Week 2, step 1 done:** the CORDIS database and the first Streamlit page work. No AI calls yet.

## Done
**Week 1: verify and set up**
- Discovery, concept choice (Spin-out Scout), SPEC/DECISIONS/README, repo skeleton.
- Python 3.12.10 (python.org) and a `.venv` with pinned libraries. Windows Smart App Control quirks solved (D13, D15).
- EPO Deep Tech Finder dropped (D10). CORDIS verified (CC BY 4.0) and downloaded (D11). EIC Accelerator found inside CORDIS.
- Demo focus: research-backed AI startups in DACH, any sector (D16).
- GitHub repo created (private) and all commits pushed.

**Week 2, step 1: company database + first page**
- `spinout_scout/db.py`: SQLite schema with an `evidence` table (D17).
- `spinout_scout/ingest/cordis.py`: loads CORDIS and builds the seed list and cited evidence. Results: 3,825 DACH startup-like companies → 1,215 seed list → **342 AI-tagged**, and 12,619 evidence rows.
- `tests/test_cordis_ingest.py`: 4 tests on a tiny fake dataset, all passing.
- `app/main.py`: Streamlit page with filters, a company table, and click-through to cited facts. Checked in the browser.

**Front-end redesign (session 2)**
- New futuristic design with colour-block tiles, card list plus memo-style profile, and Geist fonts self-hosted (D20, D21). Then a white background and more whitespace, after Jun's feedback (D22), and a light/dark switch that the page address remembers (D23).
- `spinout_scout/present.py`: name casing, € amounts, footnote ranges, memo sentences. 6 new tests, 10 in total, all passing.

## Next
- [x] **Jun:** Anthropic API key in `.env` (90-day key `spinout-scout`) and a $20 monthly spending limit set. Claude Code checked: it uses the Max subscription, not the key, and is blocked from reading `.env` (`.claude/settings.local.json`).
- [ ] **Week 2, step 2: AI startup check (next session).**
  1. Decide how to find the missing websites (D18).
  2. Build a polite website reader.
  3. Build the startup check: "real startup? AI core?" with cited reasons.
  4. Trial on 20 companies with websites (~$0.40 on Opus 5.5; optional Sonnet comparison ~$0.20). Jun's OK is needed before any paid run.
  5. Show the labels in the app.
  6. Full run on all 342 (~$6, plus ~$3–5 to search for websites).
- [ ] Show the startup labels in the app, with an analyst override.
- [x] EPO OPS: account approved 2026-11-16. App `spinout-scout` registered, key and secret in `.env`, and the sign-in is tested OK with `scripts/check_keys.py` (prints no secrets; also checks the Anthropic key for free).

## Upcoming weeks (from SPEC §11)
| Week | Dates | Goal |
|---|---|---|
| 2 | 23–29 Nov | Finish the startup check, labels in the app |
| 3 | 30 Nov–6 Dec | Enrichment: patents (EPO OPS) and website facts as evidence |
| 4 | 7–13 Dec | Thesis → criteria → ranked, explained shortlist |
| 5 | 14–20 Dec | Cited first-screen memos plus the unsupported-claim check |
| 6 | 21–27 Dec | Light week: analyst feedback (1–2 people) |
| 7 | 28 Dec–3 Jan | Deploy to Streamlit Cloud, demo mode, make repo public |
| 8 | 4–10 Jan | Demo video script, CV/LinkedIn text, v2 list |

## Blockers
- None.

## Notes
- GitHub repo: https://github.com/bilegsainkhugjilt-sketch/vc-scouting (**private**; make it public in week 7 for the demo).
- Before going public, re-read DECISIONS/PROGRESS for anything too personal (e.g. job-search details).
- Commits use Jun's GitHub noreply email (set only for this repo).
- `CLAUDE.md` is git-ignored on purpose (CV details).
- Plain-English log of day 1: "Spin-out Scout: Day 1 explained" (private Claude Doc): https://claude.ai/artifact/FPLTZgYaBWqkJRGvYsdotV
