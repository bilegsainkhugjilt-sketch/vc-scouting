# Progress

## Status (2026-11-17)
**Phase:** Weeks 1–2 done, ahead of plan: database, app, website reader and finder, and startup check trial ($0.63). Plan extended on 2026-11-17 with a strict data-quality layer and a backtest-lite (D28–D30). Next: data-quality layer and golden set.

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
- [x] **Week 2, step 2: AI startup check.**
  - Website reader built (D24): 85 homepages and 71 about pages fetched, robots.txt respected.
  - Startup check built with verified quotes (D25), plus 8 tests.
  - Trial on 20 companies with Opus 5.5: **$0.63**, 116/116 statements verified, 0/20 passed (D26).
  - The app shows verdicts, reasons, quotes and an integrity line. New filters: "Checked" and "Startup + AI core".
- [x] **Website finder** (`spinout_scout/enrich/find_website.py`, D27): 69 websites found for free through domain guessing with name checks. 152 companies now have readable homepages.
- [x] **Backtest and data-quality plan agreed** (2026-11-17, D28–D30). Scope stays DACH. Plan: [`docs/backtest-and-quality-plan.md`](docs/backtest-and-quality-plan.md); SPEC §11 re-planned.
- [ ] **Next (week 3): data-quality layer.**
  - Source tier and `as_of` on every fact; a quarantine table; conflict flags.
  - Automated checks with stop thresholds.
  - `reports/data_quality_<date>.md`.
- [ ] **Jun: label the 25-company golden set.** I'll prepare a simple form or table with company, website and sources. Jun fills in: startup yes/no, AI core yes/no, founding year, spin-out parent. About 1–2 hours.
- [ ] Then: startup check on the 72 newcomers and EIC winners (dry run: 291,438 input tokens, ~$2.25 realistic), on hold until the quality layer exists (D30).
- [ ] Later: Claude web search pilot for the 54 companies still without a website (5 companies first, to measure cost).
- [ ] Week 4 onwards: point-in-time-safe ranking → backtest-lite → simple memo (SPEC §11).
- [ ] Optional: Sonnet 5.5 on the same 20 companies to compare quality and cost (~$0.37–0.77).
- [ ] Analyst override button for the labels.
- [x] EPO OPS: account approved 2026-11-16. App `spinout-scout` registered, key and secret in `.env`, and the sign-in is tested OK with `scripts/check_keys.py` (prints no secrets; also checks the Anthropic key for free).

## API spending log
| Date | Run | Model | Companies | Cost |
|---|---|---|---|---|
| 2026-11-16 | Startup check trial (sample seed 42) | claude-opus-5-5 | 20 | $0.63 |

## Upcoming weeks (SPEC §11, revised 2026-11-17)
| Week | Dates | Goal |
|---|---|---|
| 3 | 23–29 Nov | Data-quality layer, golden set (Jun labels 25), then the 72-company check |
| 4 | 30 Nov–6 Dec | Thesis → point-in-time-safe ranking; EPO patents as dated evidence |
| 5 | 7–13 Dec | Backtest-lite build: snapshots, universes, masked scoring, leakage probe, labels (Jun hand-checks) |
| 6 | 14–20 Dec | Backtest results: metrics with CIs, baselines, `BACKTEST.md`; simple cited memo |
| 7 | 21–27 Dec | Light week: analyst feedback |
| 8 | 28 Dec–3 Jan | Deploy, demo mode, repo public |
| 9 | 4–10 Jan | Demo video script, CV/LinkedIn text, v2 list |

## Blockers
- None.

## Notes
- GitHub repo: https://github.com/bilegsainkhugjilt-sketch/vc-scouting (**private**; make it public in week 7 for the demo).
- Before going public, re-read DECISIONS/PROGRESS for anything too personal (e.g. job-search details).
- Commits use Jun's GitHub noreply email (set only for this repo).
- `CLAUDE.md` is git-ignored on purpose (CV details).
- Plain-English log of day 1: "Spin-out Scout: Day 1 explained" (private Claude Doc): https://claude.ai/artifact/FPLTZgYaBWqkJRGvYsdotV
