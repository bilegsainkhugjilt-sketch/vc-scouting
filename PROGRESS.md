# Progress

## Status (2026-11-17)
**Phase:** Weeks 1–3 work done, ahead of plan: database, app, website reader and finder, startup check trial ($0.63), and the data-quality layer (first report PASS). Next: Jun labels the golden set and audit sheet, then the 72-company check, then the ranking.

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
- [x] **Data-quality layer built** (2026-11-17, D31–D32).
  - Tiers and `as_of` dates on all 12,619 facts; conflicts and quarantine tables.
  - Stricter AI rules: stated/inferred marking, quotes for founding years.
  - Automated checks with stop thresholds in every pipeline, including before paid runs.
  - First report **PASS**: `reports/data_quality_2026-11-17.md`. 33 tests passing.
- [x] **Analyst-first redesign of the main page** (2026-11-18, D34): status strip, plain-word filter panel, rows with one-line descriptions, Summary / Why / Sources tabs, and a "How to read this" panel.
- [x] **Renamed to "scoured."** (2026-11-24, D36). Tagline: *Every startup scoured. Every claim sourced.* The internal package name stays `spinout_scout`.
- [x] **Landing page built** (2026-11-24, D37): `site/index.html`, generated from the database by `python -m spinout_scout.site`. Monochrome studio style, giant wordmark, funnel numbers, the 12 shortlisted startups, phone layout. 40 tests passing.
- [x] **Tool goes monochrome** (2026-11-25, D38), matching the landing page; real company spellings in the tool ("QuantPi GmbH"). 41 tests passing.
- [x] Tool and landing page linked both ways (brand in the top bar → landing page; "Open the tool" → app).
- [x] **Logo** (2026-11-25, D39): "scoured." wordmark plus the "s." icon (browser tabs, avatar, clickable top-bar logo → landing page). Files in `brand/`; `brand/s-mark-512.png` is ready as a LinkedIn/GitHub avatar.
- [x] **Plain-first tool** (2026-11-25, D40): one headline, one filter row, one-sentence list, "Why it's on the list" with source links, details behind "How we checked this". 45 tests passing.
- [x] **One-liners for the list** (2026-11-25, D41): 91 of 92 made on Opus 5.5 for $0.25; 1 quarantined (a term not in its description), which keeps its first sentence.
- [x] **Screened (almost) all 342** (2026-11-25, D42): 301 checked, **19 shortlisted**, 42 unclear, 240 not a fit. The last 41 have no readable website (closed, none, or blocking automated visitors). Landing page rebuilt (3,825 → 342 → 301 → 19; 99.4% of AI statements verified).
- [x] **Independent blind check** (2026-12-03, D45–D46): 0 of 30 statements unsupported; shortlist decision agreed on 14 of 15; 1 false positive (cogvis, founded 2007); 4 of 15 websites wrong (same-name matches, all left 'unclear').
- [x] Fix: websites checked for city + identity (D47); 15 wrong ones withdrawn, 7 real sites found and re-checked.
- [x] Fix: age check (D48): 13 shortlisted with verified years; cogvis (2007) and SimScale (2012) removed; 4 unclear.
- [x] **Analyst features** (2026-12-03, D49–D52): verified funding round per shortlisted company, sector filter, CSV export, one-page memo download. 67 tests passing.
- [x] **Second source: EPFL spin-off register** (2026-12-03, D53): 440 tracked, 49 shortlisted (36 from EPFL), 15 verified funding rounds; fintech, edtech and cybersecurity AI now covered.
- [x] **Third source: TU Wien Informatics spin-offs** (2026-12-03 night, D54): 445 tracked, 381 checked, **53 shortlisted**, 60 unclear, 16 verified funding rounds. Prewave and ImageTwin AI added; C2RO excluded (Canada). Year-conflict rule (Ecorobotix) and honest "no funding found" wording. 75 tests passing.
- [x] **Honesty pass** (2026-12-03 night, D55): the AI's own conclusions carry an "AI's reading" label in the panel and memo; statements may not claim unsourced founding years; Ecorobotix corrected to "founded 2011" from its own site; EPFL years cross-checked against the companies' websites (no verdict changes). 77 tests passing. $0.
- [x] **Launch prep** (2026-12-04, D56): public demo copy `demo/scoured_demo.db` (3.5 MB, no website text, no person names), public mode without "Label data", hosting guide `docs/deploy.md` (Streamlit Community Cloud + Cloudflare Pages, free, repo stays private). 78 tests passing.
- [x] **Show-and-tell material** (2026-12-04): README rewritten with screenshots; `docs/pitch.md` with the 2-minute demo script, CV and LinkedIn text, v2 list and short answers to likely questions; blind-test result on the landing page.
- [ ] **Jun: go live** with `docs/deploy.md` (own Streamlit and Cloudflare accounts, ~20 minutes), then paste the link into the CV text.
- [x] **Backtest set-up** (2026-12-04, D58): point-in-time universe and features from EU records, the ranking and two baselines fixed before any label, 294 companies picked for labelling, label step built with a free cost count. 6 new tests.
- [x] **Label pilot** (2026-12-04): 10 companies, $1.16 ($0.12 each, as estimated). 1 verified round found (outside both 18-month windows); spot-checks agree, one borderline case (see D58).
- [x] **Label run** (2026-12-04): 284 companies, $28.76. **Problem found:** in 122 answers the web search failed ("usage limit exceeded") and the AI wrote "none found" without searching. Those, plus the 10 pilot answers that weren't stored, are quarantined (132). Fix: up to 6 searches, failed searches detected and never stored, 2 parallel workers.
- [x] **Backtest result** (2026-12-04, D60): re-run of the quarantined companies ($12.97) until the API credit ran out; 232 of 294 labelled. **Inconclusive:** only ~1 in 30 companies raised in an 18-month window, so no top 50 beats random by a margin we can measure. Written up honestly in [`BACKTEST.md`](BACKTEST.md). 88 tests passing.
- [x] **Backtest complete** (2026-12-09, D61): the last 62 companies labelled by Claude Code research agents (same rules, same quote check, $0 API); all 294 labelled. Still **inconclusive**: base rate 2–3%, tool top 50 found 3 and 1. Leakage section and README step added. 89 tests passing.
- [ ] **Jun: backtest hand-check** (optional): `backtest/hand_check.csv`, 76 rows (16 found rounds, 60 "none found"). Start with Cogvis (borderline date and investor). Fill `ok` with yes/no, then re-run `python -m spinout_scout.backtest.evaluate`.
- [x] **Analyst override + honest accuracy ranges** (2026-12-09, D62): "Overrule the AI" in every company panel (saved locally, session-only in the public demo); golden-set and audit results now show 95% ranges and which way the AI was wrong. 95 tests passing.
- [x] **Fast public website** (2026-12-10, D64, D65): static web app (table, filters, sliding company panel, keyboard, light/dark, CSV, memo, overrule) and a new front page with a live product preview. One command builds both (`python -m spinout_scout.site`); hosting is one static upload (docs/deploy.md). Tested in the browser.
- [x] **Brand look back** (2026-12-10, D66): giant wordmark front page restored, blue as the action colour on the page and in the tool, "How it works" explained in four steps.
- [ ] **Jun:** click through the new site and send feedback; then upload `site/` to Cloudflare Pages.
- [ ] **ETH Zurich** (D62): the list is back (404 companies founded 2014+ with a website). The AI checks for newcomers run on December's $100 Max API credit (~$10–20 on Opus, from the EPFL and TU Wien runs), after a 5-company pilot and Jun's OK. TUM and KIT stay dropped.
- [ ] **Jun:** give the round-2 blind pack (`reports/verification/2026-12-03-round2/`) to the other AI model; it covers the EPFL additions.
- [ ] Optional, before going public: rename the GitHub repo `vc-scouting` → `scoured`.
- [ ] **Jun: hand labels on the "Label data" page** (top bar of the app; D33). Do the **audit first** (at least 20 of 30 statements, ~20–30 min), then the **golden set** (at least 15 of 25 companies, ~45–60 min). Label companies *before* looking at their AI verdicts. Everything saves into `reports/audit_2026-11-17.csv` and `golden/golden_set.csv`.
- [x] **72-company check done** (2026-11-18, D35): $2.63; **12 shortlisted**, 15 unclear, 45 rejected; quote pass rate 99.8% (470/471). Quality report PASS.
- [ ] Later: Claude web search pilot for the 54 companies still without a website (5 companies first, to measure cost).
- [x] Week 4 onwards: point-in-time-safe ranking → backtest-lite (done, inconclusive: D60) → simple memo (done earlier, D49).
- [ ] Optional: Sonnet 5.5 on the same 20 companies to compare quality and cost (~$0.37–0.77).
- [x] EPO OPS: account approved 2026-11-16. App `spinout-scout` registered, key and secret in `.env`, and the sign-in is tested OK with `scripts/check_keys.py` (prints no secrets; also checks the Anthropic key for free).

## API spending log
| Date | Run | Model | Companies | Cost |
|---|---|---|---|---|
| 2026-11-16 | Startup check trial (sample seed 42) | claude-opus-5-5 | 20 | $0.63 |
| 2026-11-18 | Startup check: newcomers + EIC winners (approved ~$2.25) | claude-opus-5-5 | 72 | $2.63 |
| 2026-11-25 | One-liners for the list (approved; Opus at Jun's request, est. $0.25–0.74) | claude-opus-5-5 | 92 | $0.25 |
| 2026-11-25 | Startup check: 60 remaining with a readable homepage (est. ~$2.30) | claude-opus-5-5 | 60 | $2.12 |
| 2026-11-25 | Startup check: 73 with websites found by free guessing (est. ~$2.60) | claude-opus-5-5 | 73 | $2.78 |
| 2026-11-25 | Web-search website finder, pilot (11 searches) | claude-opus-5-5 | 5 | $0.75 |
| 2026-11-25 | Web-search website finder, full run (227 searches; est. ~$17) | claude-opus-5-5 | 111 | $15.77 |
| 2026-11-25 | Startup check: 76 with websites found by web search | claude-opus-5-5 | 76 | $2.70 |
| 2026-11-25 | One-liners for the 210 newly checked | claude-opus-5-5 | 210 | $0.57 |
| 2026-12-03 | Website identity check (D47) | claude-opus-5-5 | 59 | $0.68 |
| 2026-12-03 | Web search for the 15 withdrawn companies (city required) | claude-opus-5-5 | 15 | $2.31 |
| 2026-12-03 | Startup check + one-liners for the 7 found | claude-opus-5-5 | 7 | $0.32 |
| 2026-12-03 | Age check: founding years for the shortlist (D48), two tries | claude-opus-5-5 | 19 | $3.12 |
| 2026-12-03 | Re-check of the 20 legacy answers (D49) + one-liners | claude-opus-5-5 | 20 | $0.74 |
| 2026-12-03 | Funding snapshot (D50; ~$1 more lost in a database collision, not recorded) | claude-opus-5-5 | 19 | $4.12 |
| 2026-12-03 | Sector tags (D51) | claude-opus-5-5 | 292 | $0.96 |
| 2026-12-03 | EPFL newcomers: startup check (D53) | claude-opus-5-5 | 76 | $2.41 |
| 2026-12-03 | EPFL newcomers: sectors + one-liners | claude-opus-5-5 | 76 | $0.45 |
| 2026-12-03 | EPFL newcomers: funding snapshot | claude-opus-5-5 | 36 | $7.56 |
| 2026-12-03 | Website identity checks for the newcomers | claude-opus-5-5 | 54 | $0.51 |
| 2026-12-03 | EPFL identity re-check with the register description | claude-opus-5-5 | 13 | $0.10 |
| 2026-12-03 | TU Wien + newly readable sites: startup check (D54) | claude-opus-5-5 | 14 | $0.53 |
| 2026-12-03 | Age checks incl. second tries and the Ecorobotix conflict | claude-opus-5-5 | 9 | $1.36 |
| 2026-12-03 | Identity checks, sectors, one-liners | claude-opus-5-5 / sonnet-5-5 | 13 | $0.16 |
| 2026-12-03 | Funding snapshot for the new shortlist | claude-opus-5-5 | 4 | $0.73 |
| 2026-12-04 | Backtest labels, pilot (D58; approved ~$1.20) | claude-sonnet-5-5 | 10 | $1.16 |
| 2026-12-04 | Backtest labels, main run + retry of 19 network errors (approved ~$33) | claude-sonnet-5-5 | 284 | $28.76 |
| 2026-12-04 | Backtest labels, re-run of quarantined companies (D60; approved ~$16–29) | claude-sonnet-5-5 | 84 | $12.97 |
| | **Total to date** | | | **$97.14** (+ ~$1.40 unrecorded; ~$15 of the label runs went on answers where the search failed). **API credit used up on 4 Dec.** |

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
- Plain-English log of day 1: "Spin-out Scout: Day 1 explained", written before the rename to scoured. (private Claude Doc): https://claude.ai/artifact/FPLTZgYaBWqkJRGvYsdotV
