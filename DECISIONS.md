# Decision log

Newest first. Each entry records what was decided, the alternatives, and why. This file is meant to be read in interviews.

---

## 2026-12-10: A fast public web app

### D66. Back to the brand's look, with more blue and a fuller "How it works"
- **Why (Jun, same day):** D65's clean redesign looked "very plain and AI-ish"; Jun likes the giant "scoured." wordmark on the black first screen, and asked for a bit more of the brand's blue. Also: the one place that can have more words is "How it works".
- **Now:** the front page is the D38/D43/D44 design again: black first screen with the giant wordmark (letters rise in, wave on hover, blue full stop), Berlin clock, a floating "Open the tool" card, white sections, big funnel numbers, dark/light tiles, a black "How it works" strip. Kept from D65: few words elsewhere (one statement instead of two text columns), the live product preview from real shortlisted companies, the corrected numbers, content visible without JavaScript.
- **Blue as the action colour:** the "Open the tool" card, the selected row in the preview, the source links, the last funnel number, the step numbers, tile hover. In the tool: the selected company, the active verdict and country filters, the memo button, the overrule choice, source links on hover. Verdict colours (green/red/amber) stay as they are.
- **"How it works":** four steps (Find, Read, Check, Shortlist) with two or three sentences each: where the companies come from, what is read and what isn't (no LinkedIn), what the AI is asked and how code checks its quotes, what the shortlist gives you.
- **GitHub link:** still off by default; `python -m spinout_scout.site --github` adds it once the privacy sweep is done (the repository itself is already public).
- **Shorter first screen (Jun):** the black first screen no longer fills the whole window; it is as tall as its content, so the empty band between the top labels and the wordmark is gone and the next section starts on the first screen.

### D65. A front page with few words: the product shows itself
- **Why (Jun):** the old front page was "full of words": small text clusters in each corner, a giant half-visible wordmark, captions under every number. No one reads that; Harmonic's site shows one sentence, one button and the product. The words belong in the reports.
- **Now:** one promise ("Every startup scoured. Every claim sourced."), one line on who it's for, two buttons, then a **live preview built from six real shortlisted companies** that steps through them and shows why each is on the list, with source links. Then the funnel in four numbers (3,829 DACH companies in EU research → 580 research-backed AI → 381 checked → 53 worth a call), three steps of one sentence each, two proof points, one closing button. Same monochrome brand (Geist, one blue full stop), light and dark.
- **Honesty fixes caught while building:**
  - The first count read 367, because the slim public copy holds only the tracked companies. It now carries the real count (3,829) in a small `meta` table.
  - A "0 founder names" tile promised more than a pattern-based redaction can guarantee. It now says what's true: company-level data only, no founder profiles, names in quotes redacted.
  - "Matched their source word for word" became "passed our source check", since not every statement is a quote.
- **Robustness:** content is visible by default and the entrance animations switch on only for a person looking at the page, so link previews (LinkedIn), search engines and printouts never see a blank hero.
- **GitHub link:** the builder takes `--github <url>`; it stays off until the privacy sweep and the repository going public (week 3).
- **Hosting:** one static site on Cloudflare Pages (`docs/deploy.md`); Streamlit Community Cloud is no longer needed.
- **German version:** not now. DACH venture work runs in English, the content (one-liners, reasons, quotes) is English, and a translated UI around English content looks less finished. A German front page is cheap later if wanted.

### D64. The public tool becomes a static web app; Streamlit stays as the back office
- **Why (Jun's test):** clicking through the Streamlit app felt "blocky": every click re-runs the page on the server and redraws it, so nothing slides or fades. Free Streamlit hosting also puts the app to sleep, so the first visitor waits about a minute. The goal is that a VC analyst is impressed in the first 30 seconds, and neither problem can be polished away.
- **How:** the Python engine is unchanged. A new export (`spinout_scout/export.py`) writes everything the app shows into one file, `site/data/companies.json`, and a hand-written web page (`site/app/`: HTML, CSS, plain JavaScript, no framework) displays it: a sortable table, filters, search, a company panel that slides in, keyboard moves (`/`, ↑↓, Esc), light/dark, CSV, the first-screen memo and "Overrule the AI" (kept in the visitor's browser only).
- **Same words, same privacy:** the export reads the public demo copy (D56: person names redacted, no web pages), and the company logic now lives in one shared module (`spinout_scout/companies.py`) used by both Streamlit and the export, so the two can't drift apart.
- **Trade-off:** the public page is a snapshot (re-export after each pipeline run), and the code is JavaScript rather than Python. In one sentence: the Python engine produces the data, the website shows it.
- **Small fix found while building:** the table shows "Unconfirmed" or "None found" instead of a whole sentence about the funding search; the panel keeps the full sentence.

## 2026-12-09: Finishing the backtest

### D63. ETH Zurich as the third university register
- **Source:** ETH's official list of ventures with the ETH Spin-off or ETH Start-up label (732 rows: name, label, year, website, department). The page loads its table from a public JSON file, which we read directly (one request). entrepreneurship.ethz.ch has no robots.txt.
- **Two traps found before importing:**
  - **The year is the label year, not the founding year.** Ascento is listed under 2026 but was founded around 2018. So the year is used only as a rough first filter (2014 or later) and is never stored or shown as a founding year; the age check (web search, quote verified) decides, as for TU Wien.
  - **"ETH Start-up" is not a spin-off.** It means founded by ETH people, usually without an ETH licence. The panel says "An ETH Zurich start-up, founded by ETH people" for those and "Spun out of ETH Zurich" only for the Spin-off label.
- **Filter (free):** 400 labelled 2014 or later with a website and a Swiss/DACH legal form (Inc., Ltd, Pte etc. dropped as incorporated abroad). The list has no descriptions, so each homepage was read (robots.txt respected, 8 different sites at a time) and kept if it describes AI work: **138 kept, 120 new, 18 already in the tool** (they gain the ETH fact). Pages are kept, so the checks don't fetch them again.
- **Paid checks (pending Jun's OK):** startup check on the 120, exact input count $1.81, total $4.21–9.01 on Opus; then age, funding, sectors, one-liners and identity for the ones shortlisted.

### D62. Analysts can overrule the AI; label accuracy is reported with honest ranges; ETH Zurich is reachable again
- **Override button (pitch v2 item 6):** each company panel has "Overrule the AI": Shortlist / Not a fit / Unclear, plus a short reason. The call replaces the AI's verdict in the list, the headline count, the CSV and the memo. The AI's verdict is never hidden: the panel says "Your call: Not a fit · the AI said Shortlisted", and the reasons are relabelled "The AI's reasons". The CSV has both columns.
  - **Storage:** `data/reviews.db` on this machine (git-ignored, survives database rebuilds; `spinout_scout/reviews.py`). In the hosted demo a call is kept only in the visitor's browser session, so no visitor changes what the next one sees.
  - **It keeps measuring the AI:** the quality report counts how often the analyst overruled it ("Analyst overrides").
  - **Privacy:** the reason field asks for reasons about the company, not people.
  - Tested in the app: overruling QuantPi moved the headline from 53 to 52 and "Back to the AI's verdict" restored it; the test review was removed. Public mode loads without errors.
- **Accuracy against Jun's labels, with ranges:** the golden-set comparison now shows a 95% range (Wilson interval) and lists each disagreement with its direction, counting "AI said no where Jun said yes" separately, because a missed startup is a missed deal. The audit line states the honest bound: 0 errors in 20 records still allows up to 16%; showing "below 5%" with confidence needs about 75 error-free records. 95 tests.
- **ETH Zurich:** its list works again (732 ventures; 433 founded 2014 or later, 404 with a website), served as a public JSON file; entrepreneurship.ethz.ch has no robots.txt. The list has no descriptions, so finding the AI companies means reading their homepages (free), and the new companies then need the AI checks, which run on the API key. Not imported yet. **Correction (9 Dec, later):** Jun's Max plan includes $100 of API credit each month (invoices "API credit (Max)" on 14 Nov and 5 Dec); November's ran out on 4 Dec and December's works (a $0.0002 test on Sonnet and Opus was accepted). So ETH can run on it, with Jun's per-run OK.

### D61. The last 62 backtest labels come from Claude Code agents, not the API
- **Why:** the API credit ran out on 4 Dec, and we believed it would not come back (wrong: Max adds $100 of API credit each month, see D62). Leaving 62 of 294 companies unlabelled would bias the backtest (the missing ones are not random), so they were labelled by six Claude Code research agents (Sonnet, web search) at $0 API cost.
- **Same rules:** the agents got the label prompt's rules word for word, wrote the same `ROUND:` lines, and a new `--import` step in `labels.py` stores them with the same parser and the same quote check (code re-reads each page); answers reporting a failed search are not stored. A test covers it (89 tests).
- **Kept apart:** these rows are marked `claude-code-agent` with cost 0 in `backtest/outcomes.db`, so the two routes can be compared or excluded.
- **Checks:** 8 of the 62 had rounds; 1 quote of 11 failed the check (Volocopter, not counted). My own searches agreed with the agents on Sarcura (€7M seed-plus, Nov 2022), Mondaic (aggregator data only) and Heliatek (no round since 2017). Cogvis (tool top 50, end-2023) is borderline: a bank took a stake, but sources differ on the bank and the date. Flagged for Jun's hand-check, not changed.
- **Result with all 294:** unchanged in substance. Base rate 3% / 2%; tool top 50 found 3 and 1; "newest first" 1 and 3; the rule of thumb 2 and 0. Still inconclusive (`BACKTEST.md`, `reports/backtest_2026-12-09.md`). The 4 Dec partial report is removed (it stays in git history).
- **Leakage:** the plan's leakage probe (asking an AI what it remembers about each company) is not needed, because no AI does the scoring; the reasons are written into `BACKTEST.md`.

## 2026-12-04: Getting ready to go public

### D60. Backtest result: inconclusive, reported as such
- **Re-run of the 132 quarantined companies (Jun approved, ~$16–29):** cost **$12.97**. 70 newly labelled (232 of 294 in total); 13 searches failed and were correctly not stored (the AI wrote SEARCH_FAILED instead of guessing); the last 49 were refused because **the API credit ran out** (the credits ended on 4 Dec anyway).
- **A bug of mine cost a crashed first attempt (~$0.40):** two lines of the D59 fix had been lost in an edit, and no test ran the search function. Added an offline test with a fake API client, so this can't happen silently again (88 tests). Failed answers are now saved to `backtest/failed_answers.jsonl` (git-ignored), so a failure is read, not guessed.
- **Result:** base rate 4% (end-2022) and 2% (end-2023). The tool's top 50 had 3 of 44 and 0 of 45; "newest first" had 1 of 42 and 3 of 49. Every 95% interval includes "no better than random". With ~1 fundraiser per 30 companies, no top 50 can separate the methods.
- **Decision:** publish it as inconclusive in `BACKTEST.md`, with the limitations first, rather than pick the flattering cutoff or retune the score. Retuning after seeing labels would invalidate the test (D58).
- **Learned:** "young" in the score means "new to EU projects", not a young company. Meteomatics (founded 2012, $22M Series C in Jan 2025) scored as a newcomer. v2 needs a dated company register for real age and a pool with more startups in it (accelerator cohorts, spin-off registers).
- **Open:** the 62 unlabelled companies and Jun's hand-check (`backtest/hand_check.csv`, 73 rows).

### D59. Backtest labels: 122 answers said "none found" without having searched
- **What happened:** the main label run (284 companies, $28.76 incl. a retry of 19 network errors) looked fine at first: almost no company raised a round in either window. A spot-check of Meteomatics, which raised a $22M Series C in January 2025, showed why: the web search had failed ("usage limit exceeded"), and the AI answered "ROUND: NONE" as it was told to do when it finds nothing. 122 of 283 stored answers were like that. Most likely cause: the search tool filters results with its own code, a failed code attempt also counts as a search, and our cap was 3 searches per company.
- **Why it matters:** a "none found" from a failed search would have made every method's hit rate look like ~0% and the whole backtest meaningless. The early numbers (base rate 0–2%) are discarded and no report was kept.
- **Fix:** up to 6 searches per company; the code checks that at least one search actually returned results and that the answer doesn't report a failure, and otherwise does not store the company (it is retried on the next run); the prompt asks for "ROUND: SEARCH_FAILED" instead of NONE; 2 parallel workers instead of 4. A test covers the failure wording.
- **Quarantine, not deletion:** the 122 failed answers and the 10 pilot answers (stored before answers were kept, so they can't be checked) moved to `searched_failed` / `rounds_failed` in `backtest/outcomes.db`. 162 good answers remain.
- **Lesson for interviews:** an AI pipeline that is told "say NONE if you find nothing" will also say NONE when its tool breaks. Absence of evidence has to be checked separately from evidence.
- **Status:** retried with Jun's OK; see D60.

### D58. Backtest set-up: the ranking and the label rule are fixed before any label exists
- **Why fix them first:** if the rule were tuned after seeing who raised money, the backtest would measure our hindsight, not the rule. So the score (`spinout_scout/backtest/score.py`, version 1) and the outcome definition were written and committed on 4 Dec, before a single label. Any later change bumps the version and gets reported.
- **What is tested:** a transparent rule over dated EU records only, never today's websites (they leak the future): +3 young (first EU project ≤3 years before the cutoff, +1.5 if ≤5), +2 innovation grant for its own product (SME Instrument / EIC), +1 project with a university, +1 coordinates an AI project, +0–1 for the number of AI projects, −2 for more than 10 EU projects (looks like an R&D service firm). The AI shortlist itself can't be backtested point-in-time; `BACKTEST.md` will say so.
- **Baselines:** the plan's "EIC Accelerator winner or university-linked" rule, "newest first", and a random sample of 60 for the base rate.
- **Universe:** DACH private SMEs with an AI-tagged EU project signed by the cutoff (567 at end-2022, 639 at end-2023), including those that later closed. University-register companies are left out (no dated record). Code asserts no record after the cutoff reaches the features; tests check it.
- **Outcome:** an equity round (pre-seed to Series C, or undisclosed venture round) announced in the 18 months after the cutoff, with a public source whose quote our code finds on the page. Grants, loans, prizes, acquisitions don't count. "Not found" is not "didn't happen". Labels go to a separate file (`backtest/outcomes.db`) the scoring code never opens; Jun hand-checks every positive.
- **Who gets labelled:** each method's top 50 per cutoff plus the random 60: **294 companies** (`backtest/to_label.csv`). One search per company lists all rounds since 2021, so it serves both cutoffs.
- **Cost, counted for free on 4 Dec:** the prompts are 1.89 million tokens in total (counted exactly; mostly the web-search tool's own instructions). With search results and fees, based on the 59 funding searches of D50 ($0.21 each on Opus): **Sonnet ~$35 (range $26–56)**, Opus ~$62 ($46–99), Haiku ~$10 ($8–16). Recommended: Sonnet, after a 10-company pilot (~$1.20) to check the real cost and the quality.
- **Pilot (4 Dec, Jun approved):** 10 companies on Sonnet for **$1.16** ($0.12 each, as estimated). One verified round: Stratifai's seed (Sept 2025), which is after both 18-month windows, so 0 positives in the pilot. Our own spot-checks agree with Storypact (only grants) and Nanodust (nothing found). One borderline case: Ability Neurotech spun out of the Wyss Center in 2025 with a reported $50M "total investment" from a philanthropy-backed nonprofit. That is not clearly a venture equity round, so "none found" is defensible, but it is exactly the kind of case Jun's hand-check has to look at. The definition is NOT changed after seeing this (it was fixed first).
- **Change after the pilot:** the AI's full answer is now stored, so "none found" results can be hand-checked too.
- **Risk stated up front:** these are EU-project SMEs, many of them older R&D firms, so the share that raises a round within 18 months may be low (the pilot found none). If so, each group of 50 holds only a handful of positives and the confidence intervals will be wide. `BACKTEST.md` will report that honestly rather than overclaim.
- **Status:** waiting for Jun's OK on the other 284 (~$33).

### D57. Backtest: the free outcome is too thin, so it waits for Jun's call
- **Question:** can the backtest-lite (plan Part 1) run without paid labels, using an official, dated, free outcome from CORDIS: "won the EIC Accelerator within 18 months after the cutoff"?
- **Finding (counted on 4 Dec):** no. Most EIC Accelerator winners have no earlier EU project, so they aren't in a point-in-time universe.
  - AI universe (DACH private SMEs with an AI-tagged EU project before T): 502 / 567 / 639 companies at end-2021 / 2022 / 2023, with only **4 / 4 / 3** later EIC Accelerator winners.
  - Even all-topic DACH SMEs (2,680–3,369 per cutoff) give only 7–13 winners (base rate 0.2–0.5%).
  - With so few positives, precision and lift would be noise. Reporting them would look rigorous and mean nothing.
- **What a credible version needs:** outcome labels "announced a priced pre-seed/seed/Series A round within 18 months", drafted by web search with quotes verified by code, positives hand-checked by Jun (plan 1.5). To keep cost down, label only the companies the metrics need: each method's top 50 per cutoff plus a random sample for the base rate (~250–300 companies; estimate ~$20–45 on Sonnet with two searches each, to be confirmed by a free dry-run).
- **Status:** not started. The ranking and the backtest are listed in v2 (`docs/pitch.md`); the MVP doesn't depend on them. Jun decides whether to spend on labels.

### D56. A slim public copy of the data, a public mode, and free hosting
- **Why:** the brief's definition of done needs a public link. The working database (~40 MB) can't go online as it is: it holds full copies of company web pages, quarantined records and costs.
- **Public copy (`spinout_scout/demo.py` → `demo/scoured_demo.db`, 3.5 MB):** only the 445 companies the tool lists, their EU records, the latest checked AI answer, one-liners, sectors and funding. No page text: each company's display name is worked out once from its website and stored instead.
- **Privacy pass:** web quotes kept as citation proof sometimes named founders or staff (35+ cases). The public copy drops every quote that talks about people (founders, CEO, team, professor…) and keeps its source link as the proof; names in AI-written text become "[name]". A scan for common first names afterwards found only "Max Planck" (the institute). Two names in the round-1 verification files were replaced too. The private tool on Jun's laptop is unchanged.
- **Public mode:** the app opens the public copy automatically when the working database is missing (as on a hosting server), and then hides the "Label data" page (labels are written to files on Jun's laptop). `SCOURED_DB` / `SCOURED_PUBLIC` override this for testing.
- **Hosting (free):** Streamlit Community Cloud for the tool, Cloudflare Pages (direct upload) for the landing page. The GitHub repository can stay private, so older files in its history never become public. Steps in `docs/deploy.md`; Jun needs his own accounts.
- **The hosted tool never calls the Claude API:** it only shows stored results, so no key goes online and visitors can't create costs.
- **Known limit:** a free Streamlit app sleeps after ~12 hours without visitors; wake it before each demo.

## 2026-12-03 (night): A third source, and two honesty fixes

### D55. The AI's own conclusions are labelled, and may not carry unsourced founding years
- **Why (Jun asked: "did you thoroughly check everything?"):** an honest audit of the 53 shortlisted companies showed the code checks hold (every founding year verified, 99.4% of statements match their sources). It also found that the AI's own conclusions ("inferred" statements) looked the same as facts in the main panel and the memo, and that one such conclusion carried a hard fact.
- **Label:** every statement that is the AI's conclusion rather than a sentence the source states now shows an **"AI's reading"** tag in "Why it's on the list" and in the memo download, with a one-line explanation. "How we checked this" uses the same words. On the shortlist this affects few panels: of the 106 reasons the panels can show first (one per question per company), 105 are stated by the source (Loxo is the exception); most inferred statements sit in "How we checked this", where they were already marked.
- **Rule:** a statement may not claim a founding year ("founded in 2011") that none of its cited sources contains (`unsourced_founding_years` in `check/startup.py`; `quality/founding_claims.py` applies it to older answers). Nothing stored failed it.
- **Correction to D54:** Ecorobotix's "2011" was not background knowledge. Its own About page says "Together they found Ecorobotix in October 2011"; the AI cited the page but gave no quote, and the age check never looked there. The age check now looks for a disputed year on the company's own pages first (free). Ecorobotix is now "not a fit: founded 2011", like cogvis.
- **Cross-check of EPFL's years against the companies' own websites:** of the 37 shortlisted companies dated by EPFL's register, 2 differ by one year (Urbio, Neural Concept), and no shortlisted company states a founding year before 2014. No verdict changed.
- **Still not checked:** no human has labelled any data yet (audit 0/30, golden 0/25), and the 38 university-register companies on the shortlist have not been blind-tested (the round-2 pack is ready).
- **Cost:** $0.

### D54. TU Wien Informatics spin-offs; year conflicts; honest "no funding found"
- **Why:** Jun asked to keep widening coverage while the expiring credits last. EPFL made the list Swiss-heavy, so an Austrian register was the most useful next source.
- **Sources checked:**
  - **TU Wien Informatics spin-off page:** public, robots.txt allows it, 33 companies with website and a short description, but no founding year, status or city. **Used.**
  - **TUM Start-up Wall:** logos only (no company links or data in the page): not machine-readable. Dropped.
  - **KIT:** no public list found. **ETH:** its data service still errors.
- **Import (`ingest/universities.py`, now one reader for several registers):**
  - Kept companies with AI in their description and a real website (not a GitHub page): 7 of 33.
  - **C2RO excluded:** its own website says Montreal, Canada; it's outside our DACH scope. The list gives no location, so this is a written exception (`OUTSIDE_DACH`), not a guess.
  - The reader now withdraws companies that drop off a list; their check results go to quarantine, never silently deleted.
  - emotion3D was already in the EU data; it gained the TU Wien fact and its website.
  - Because the list has no founding year, the age check uses web search with a quote we verify ourselves.
- **Results:** Prewave (founded 2017, verified) and ImageTwin AI (2021, from its website) are shortlisted. CognitiveXR and emotion3D stay "unclear". The same run also checked EU companies whose websites the EPFL matching had filled in: Neural Concept (Series C, verified) and Gridhound joined the shortlist.
- **Fix 1, year conflicts:** EPFL's register says Ecorobotix was founded in 2016, while the AI's reasoning said "founded in 2011" without a quote. A VC would see the contradiction. **New rule:** a register's year is trusted unless the AI's reading names a different founding year; then the company's own website, or else a web search with a quote we verify, decides. (Corrected in D55: the 2011 is on Ecorobotix's own About page, so it is now "not a fit: founded 2011".)
- **Fix 2, funding wording:** "No public funding round found" read like a fact (and was wrong for Ecorobotix, which has raised large rounds). It now says "None found in our web search (a round may still exist: check before the call)", describing what we did, not what is true.
- **Small fix:** companies without a known city showed ", Switzerland"; the place line now shows just the country.
- **Cost:** $2.87 (startup check $0.53, age checks $1.36, identity checks $0.20, sectors and one-liners $0.06, funding $0.73).
- **Now:** 445 tracked, 381 checked, **53 shortlisted**, 60 unclear, 16 verified funding rounds.

## 2026-12-03 (evening): A second source of companies

### D53. University spin-off registers, starting with EPFL
- **Why (Jun):** analysts should be able to pick an industry, but the EU grant data held no AI startups in finance, edtech, retail or similar (checked: 0). Those startups rarely apply for EU research grants.
- **Option chosen:** university spin-off registers. They stay "research-backed" (the niche), they're free and public, and they cover fields EU grants miss. Paid databases (Dealroom, Crunchbase) were rejected: they cost money, have restrictive terms, and are the Harmonic-clone trap.
- **Sources checked:**
  - **EPFL Startup Compass:** public, robots.txt allows it, ~660 startups as structured data with founding year, status, website, sector and lab. **Used.**
  - **ETH Zurich's list:** its own data service returned a server error, so the page is empty even for people. Retry later.
  - **TUM:** the gallery address had moved. Not pursued tonight.
- **Import (`ingest/universities.py`):**
  - Kept startups founded 2014 or later, still incorporated (not stopped, liquidated or acquired), Swiss, with a website and AI in their sectors, keywords or description: **101 of 659**.
  - 13 were already in our EU data and gained the EPFL fact instead of becoming duplicates; some of them join the shown list because EPFL lists them as AI spin-offs.
  - 88 are new.
  - The data lives in `outside_companies`, which survives EU-data rebuilds (the loader puts it back). The EPFL fact is tier 2 (the university's own register).
- **Pipeline on the newcomers:**
  - Website reading (free), startup check on 76 readable sites ($2.41).
  - Age check: **the founding year from EPFL's register counts as verified**, so it cost nothing; no quote is stored, because the year comes from structured data, not a sentence.
  - Sector tags and one-liners ($0.45), funding snapshot for 36 ($7.56: 9 rounds verified, e.g. SmartHelio Seed USD 5M with Y Combinator).
  - City and identity checks ($0.51): one wrong website caught (Fidexpert's domain now belongs to a crypto service).
- **Result:** **440 companies tracked** (was 342), 368 checked, **49 shortlisted** (was 13; 36 from EPFL), 55 unclear, **15 verified funding rounds**. New fields now in the tool include fintech, edtech and cybersecurity AI.
- **Fixed along the way:**
  - The one-liner guard rejected "Swiss", "IT's" and "IDs".
  - The website-withdrawal step could, in theory, have acted on a company's new correct site because of an old verdict; verdicts are now tied to the exact address.
  - "nan" was shown instead of "–" for companies with no EU research.
- **Honest caveat:** the blind test (D45–D46) covered the EU-sourced companies only. The EPFL additions haven't been checked by an outside checker yet; a new verification pack takes one command.

## 2026-12-03: Using the last credits for analyst value

### D49. One rule set for every verdict
The 20 first trial answers (made under the looser rules v1) were checked again under today's rules ($0.68). None became a startup. Every verdict in the tool now comes from the same rules.

### D50. Funding snapshot for the shortlist: "are we early?"
- **What:** `check/funding.py` finds each AI-shortlisted company's most recent equity round (stage, amount, date, investors) by web search.
- **Rules:**
  - Investors are named as organisations only, never people (GDPR).
  - The source must be a public page; our code opens it and keeps the round only if the quote is there.
- **Result for 19 companies:**
  - 6 rounds verified and shown (e.g. Aignostics, Series B, USD 34 million, Oct 2024).
  - 5 found but unconfirmable (paywalled or blocked pages), so not shown.
  - 8 with no public round, shown as "No public funding round found", a hint that they may not have raised yet.
- **Cost:** $4.12 recorded, plus roughly $1 lost when two jobs collided on the database. Fixed: jobs now wait for each other (`busy_timeout`).

### D51. A sector filter instead of a live thesis search
- **What:** every checked company got one or two sectors from a fixed list of eight, made once from its verified description (`check/sectors.py`, $0.96). The tool has an "Any sector" menu, and landing-page tiles show the sector.
- **Why not a live "type your thesis" search:** the API credit expires on 4 Dec. A live AI feature in a public demo would cost money on every visit; precomputed tags cost nothing to use. A free-text thesis search stays on the v2 list.

### D52. Export for analysts
- **"Download list (CSV)"** exports exactly the filtered list (company, legal name, place, verdict, one-liner, sector, verified funding with source, EU funding, website), ready for a CRM or Excel.
- **"Download first-screen memo"** exports a one-page Markdown memo per company, built only from what the panel shows, with every source listed and a "not an investment recommendation" note.
- **Also fixed:** the outlined-button style from D44 had turned the company names in the list into boxed buttons; it now skips them.

## 2026-12-03: Fixing what the blind test found

### D47. Websites must match the company, not just its name
- **City check (free, `enrich/verify_location.py`):** the homepage is read in full, plus its Impressum or contact page, looking for the city from the EU record (also Munich/München and similar spellings). 242 of 301 sites passed.
- **"No city" alone is not proof.** Four of the five shortlisted sites without a city were confirmed correct by the blind checker; their address sits in an image or behind scripts.
- **Identity check, for the 59 that failed (`enrich/verify_identity.py`, $0.68):** Claude compares the EU record (name, city, project titles) with the site's own text: same company, different, or unsure, with a verified quote.
  - 38 same, 6 unsure, 15 different: same-named firms in other businesses, three domains for sale, a personal blog, and the EU record's own typo.
- **A site is rejected only when both checks fail.** `enrich/apply_site_checks.py` moved the 15 verdicts, pages and website records to quarantine and blocked those addresses for good (`site_rejected`).
- **New web search for the 15 ($2.31)**, now also requiring the city on the page: 7 real sites found (e.g. par-tec.com, digital-worx.de, lead-discovery.de). Checked again ($0.29): none is a startup, which matches the blind checker. The other 8 stay "not checked yet" rather than guessed.

### D48. "Startup: yes" needs a verified founding year (2014 or later)
- **Rule (`check/age.py`, `YOUNG_FROM = 2014`):** about 12 years, since deep-tech spin-outs take longer than software startups. Founded earlier: "no" (an established company). No verifiable year: "unclear".
- **How the year is found:**
  - The year comes from the company's own site when the startup check already verified it (7 companies, free).
  - Otherwise Claude searches the web and must give a page and an exact quote with the year. Our own code then opens the page and checks the quote ($1.97).
  - A second try ($1.15) asked for public pages, because LinkedIn, Tracxn and similar sites block us.
- **Outcome for the 19 shortlisted:**
  - 13 confirmed young.
  - 2 removed as established: **cogvis (2007, Austrian business register)** and **SimScale (2012, its own site)**. SimScale is VC-backed, so that one is a rule decision rather than an error.
  - 4 unclear: Gridhound, Multiwave and Klepsydra have young years, but only on register-copy sites we can't read; for StratifAI no year was found.
- **Transparency:** the AI's original answer is kept as `is_startup_ai`, and the year's source is stored as R1, so the panel shows "✕ Not a startup: founded in 2007" with a link to the register.

## 2026-12-03: What the independent check found

### D46. The blind test (D45): 0 unsupported statements, 14 of 15 shortlist decisions agreed, two real weaknesses
- **Result** (another AI model as checker, full write-up in `reports/verification/2026-12-03/RESULTS.md`):
  - 26 of 30 statements fully supported, 4 partly, 0 unsupported. After review, 2 were real wording issues and 2 were checker misreads.
  - The shortlist decision agreed on 14 of 15 companies; 0 rejected companies would have been shortlisted by the checker.
  - Websites were correct for 11 of 15.
- **Real problem 1, a false positive:** cogvis is on the shortlist, but the company register shows it was founded in 2007. The AI said "startup: yes" although its own reasoning noted that no founding date was found.
- **Real problem 2, wrong websites:** free domain guessing matched same-named companies elsewhere (3 of 9 guessed sites in the sample); one EU record has a typo in its web address. The tool answered "unclear" for all four, so none reached the shortlist.
- **Fixes proposed:**
  1. A city or postcode check for websites, with a free re-check of all guessed sites.
  2. An age check (founding year) before "startup: yes", starting with the 19 shortlisted companies.
  3. Statements mixing fact and judgement get labelled "inferred".
- **Interview point:** we tested the tool blind, published the misses, and traced each one to a specific step in the pipeline.

## 2026-12-03: Independent verification pack

### D45. A blind test of the tool by an outside checker (a person or another AI model)
- **Why:** Jun wants to test how credible the tool is by having a different AI model check its output. The same pack works for a human checker.
- **What:** `python -m spinout_scout.quality.verify_pack build` writes `reports/verification/<date>/verification_pack.md`.
  - **Part A**: 30 statements the tool shows, with their quotes, source links and the date we read each page. Question: does the source support it?
  - **Part B**: 15 companies (6 shortlisted, 5 rejected, 4 unclear) **without** our verdicts. The checker judges, using the same definitions the AI used: startup? AI at the core? correct website?
  - The checker returns one CSV block; `... verify_pack score answers.csv` compares it with `answer_key_DO_NOT_SHARE.csv` and lists every disagreement.
- **Fairness:**
  - The sample is random with a fixed seed (2026), so anyone can reproduce it.
  - It's drawn only from the 281 answers made under the current rules.
  - No Part B company appears in Part A, so Part A can't give away a Part B verdict.
  - The checker is told that "couldn't open" beats a guess, and that websites may have changed since we read them.
- **Reading the result honestly:** a second AI model can be wrong too, so every disagreement gets reviewed by hand before anything is counted against the tool. This complements Jun's own hand labels (D33) rather than replacing them.

## 2026-11-25: Refined forms and the wordmark wave

### D44. Form controls that look finished, and a wordmark that waves on hover
- **Forms (Jun: "looks very cheaply made"):** Streamlit's defaults on black showed solid white radio dots, a thick white text-field outline and unstyled text buttons.
  - Yes / No / Unclear are now pill buttons: outlined, with the chosen one filled (ink in light mode, paper in dark mode), the same language as the top-bar tabs.
  - Text fields and lists have a thin outline in a new per-theme `edge` colour, rounded corners, and a soft ring while typing.
  - "Save & next" is a filled button; Previous / Next are outlined; the form sits in a framed card.
  - The rules are shared in `app/ui.py`, so every page gets them.
- **Second pass (same day, Jun: "still looks cheap"):**
  - Answers are now large choice cards with plain wording ("✓ Yes, it does" / "✕ No, it doesn't").
  - The note field has a clearer label and an example, and the pink error box became a calm inline hint.
  - The filled button keeps its colours in every state (hover, focus, busy).
  - On the landing page the wordmark also plays one wave by itself right after the letters rise in.
- **Wordmark wave:** hovering "scoured." sends a wave over its letters, left to right, back to the left, then a short rest, looping while the mouse stays.
  - The keyframes are generated in Python (`wave_keyframes` in `present.py`), so each letter's timing is exact and the loop always ends at rest.
  - On the landing page a few lines of JavaScript let the current loop finish after the mouse leaves, so nothing snaps. The tool's top bar uses the same wave, smaller.
  - It's off for visitors who ask for reduced motion.

## 2026-11-25: Smoothness

### D43. Make the tool and landing page feel calm, not jittery
- **Problem (Jun):** switching pages and clicking companies looked "choppy, like the screen is glitching". The cause: when a redraw takes over half a second, Streamlit fades the whole old page to ~33% opacity ("stale"), then pops the new content in. Every click also redrew the whole page, including the headline and top bar.
- **Fixes:**
  1. Stale elements stay fully visible until they're replaced (CSS on `[data-stale]`).
  2. The flickering "Running..." indicator is hidden.
  3. Filters, list and company panel are a Streamlit **fragment** (`@st.fragment`), so picking a company redraws only that part; the headline and top bar stay still.
  4. Pages fade in softly (0.45 s); hovers on cards, tabs, buttons and links ease over 0.25 s; the selected company card gets a soft shadow.
  5. Landing page: sections and tiles rise softly into view as you scroll (IntersectionObserver), with a slight stagger between the two tile columns.
- **Accessibility:** everything is switched off for visitors whose system asks for reduced motion, and without JavaScript the landing page simply shows everything.

## 2026-11-25: Screening (almost) all 342

### D42. Use the expiring API credit to screen every company we can read
- **Why:** Jun's $100 API credit expires on 4 Dec, so Jun asked to spend it where it adds value. "Every company in the dataset screened" is a far stronger demo claim than "92 of 342".
- **What ran, in order (free steps first):**
  1. Startup check on the 60 unchecked companies that already had a readable homepage: **$2.12**, no new shortlist (older firms, mostly consultancies and established companies, which confirms D26).
  2. Free domain guessing extended to every unchecked company: **72 more websites at $0**.
  3. Check of those 73: **$2.78**, **4 new shortlisted** (Klepsydra, SynSense, Multiwave, Gridhound).
  4. A new web-search finder (`enrich/search_website.py`): Claude searches at most 3 times per company and names the homepage, and our own code visits the site (respecting robots.txt) and accepts it only if the company's name is there. Pilot of 5: $0.75 ($0.15 each). Full run of 111: **$15.77**, 227 searches.
  5. Check of the 76 now readable: **$2.70**, **3 new shortlisted** (Loxo, Bee Produced, cogvis); one-liners for all 210 newly checked: **$0.57**.
- **A mistake caught and fixed:** the first name check rejected 30 sites that were probably correct, because they use a short brand ("IQM" on meetiqm.com for "IQM Germany GmbH"). The new rule (`brand_evidence`) accepts the first distinctive name word in the page title (whole word for names under 5 letters), or all distinctive words on the page plus one in the web address. A free re-check accepted 23 of 30; renamed or unclear sites (e.g. one now titled "Sparxity") stay rejected. A first version of the whole-word check was broken by a lost backslash, and the tests caught it.
- **Result:** **301 of 342 screened, 19 shortlisted** (from 12), 42 unclear, 240 not a fit. The remaining 41 have no readable website: closed, none found, or blocking automated visitors, which we respect. Total API spend to date **$28.20**.
- **Interview point:** free methods first, paid only for what's left, a pilot before every large run, and code (not the AI) decides what counts as found.

## 2026-11-25: One-liners

### D41. ~10-word one-liners for the list, reworded by AI from verified text only
- **Why:** the plain-first list (D40) used the first sentence of each description, and many were still long. Analysts scan names plus one short line.
- **How:** `spinout_scout.check.tagline` sends Claude only the company description that already passed the source check, and asks for one plain line (at most 10 words, start with a verb, no hype, no new facts). Code then rejects any line with a number or a name not found in the description, or more than 12 words; rejected lines go to quarantine and the app keeps the first sentence. A line is used only while the description it was made from is unchanged (`taglines.based_on`).
- **Run (2026-11-25):** free count first (47,887 input tokens; estimate $0.12–0.37 on Sonnet 5.5). Jun approved, then asked to use Opus 5.5 because the API credits expire on 4 Dec. **Actual: $0.25 for 92**, with 91 shown and 1 quarantined: Qruise's "MRI-type devices", because the description says "magnetic resonance", not "MRI". The guard is strict on purpose.
- **Interview point:** the AI is used where it's strong (plain wording), but it's boxed in. It can't add facts, and code, not the model, decides what reaches the screen.

## 2026-11-25: Plain-first tool

### D40. The screen shows answers; the AI's work stays in the background
- **Problem (Jun's feedback):** the tool still felt cluttered: "a VC trying it out won't go out of their way to make sense of it". It asked visitors to learn our vocabulary first: T1/T2 tiers, stated vs inferred, verdict chips, a five-part filter panel, a status strip and three tabs.
- **New layout:**
  - one headline ("12 AI startups worth a first call") and one sentence on where they come from
  - one filter row: search (company *or* topic, e.g. "drug discovery"), country, and Show (Shortlist / Unclear / Not a fit / Not checked yet / All 342)
  - a list where each company is its name, one sentence and its city
  - a company panel: what it does, "Why it's on the list" as up to 3 ticks (each with a source link), and 3 key numbers
  - everything else (all reasons with quotes, stated/inferred, source tiers, EU records) behind one "How we checked this" link
- **Type:** one font (Geist) in normal capitalisation; the typewriter font (Geist Mono) only for numbers; bigger body text.
- **Nothing new is claimed:** the ticks are built (`why_items` in `present.py`) only from parts of the AI answer that passed verification (founding year, spin-out parent, first reason) and from EU records (EIC win, university partner). Rejected companies get "Why it's not on the list" with ✕, unclear ones a "?".
- **Removed from the main view:** the EIC/newcomer checkboxes, the sort menu and the "Advanced" seed-list switches. The list is always sorted shortlist first, then EIC winners and the newest companies.
- **Next, needs Jun's OK (paid):** the list's one-liners are the first sentence of the AI description, and some are still long. A small AI run could rewrite each verified description as a ~10-word line; it rewords only, with no new facts.

## 2026-11-25: Logo

### D39. Two logos from one font: the "scoured." wordmark and the "s." icon
- **Wordmark "scoured."** (full stop in blue) for headers, the landing page, CV and slides.
- **The "s." icon**: a white "s" with the blue square full stop, on a black rounded tile. It's used for browser-tab icons (tool and landing page), phone home screens, avatars (`brand/s-mark-512.png` for LinkedIn and GitHub) and the clickable logo in the app's top bar, which leads to the landing page. In dark mode the top-bar icon flips to a white tile with a black "s".
- **Why:** the wordmark can't be read at 16 pixels, so tiny spaces need a compact mark. "s." is the wordmark cut to its first letter and its full stop, so the two clearly belong together. The blue square is Geist's own full stop: it stands for the end of a claim, the "sourced" in scoured.
- **Alternatives Jun saw:** the full stop alone (too abstract without the name) and a raised "footnote" dot (clever, but harder to explain).
- **How it's made:** no design tool. `scripts/make_logo.py` reads the real "s" and "." shapes from the Geist font at weight 500 and writes them as vector paths (SVG), plus PNG and ICO icons. The files look the same on every computer, and the logo matches the site's type exactly. Geist's licence (SIL Open Font License) allows use in logos. Dev-only libraries: fonttools and brotli (`requirements-dev.txt`).

## 2026-11-25: Monochrome tool

### D38. The tool goes black and white, like the landing page
- **What:** the blue accent is gone. Highlights are ink (black) in light mode and paper (white) in dark mode: the selected company, the "12 shortlisted" chip, "yes" verdicts, buttons and Streamlit's own checkboxes, radio buttons and tabs. The only colour left is the blue full stop in "scoured.". The dotted background is gone too.
- **Why:** Jun compared both looks side by side (a temporary `?look=mono` preview) and chose monochrome. The tool and the landing page now read as one product, and a calm look suits a tool sold on care and transparency.
- **The cost, stated honestly:** blue made shortlisted companies jump out a little faster when scanning. To keep them distinct with a single accent colour, "yes" badges are filled and "no" badges are outlined, so they differ by shape, not by colour.
- **How it's built:** the accent is a variable in each palette (`accent`, `on_accent` in `app/ui.py`), not a hard-coded blue. Streamlit's own widgets take `primaryColor` (ink) from `.streamlit/config.toml`, and a small dark-mode stylesheet flips them to white on black.
- **Also:** the tool now shows each company's own spelling ("QuantPi GmbH", not "Quantpi GmbH"), using the same helper as the landing page (`full_name` in `present.py`).

## 2026-11-24: Landing page

### D37. A static landing page, built from the database, in the monochrome studio style
- **What:** `site/index.html`, the "front door" a CV or LinkedIn link opens:
  - a black first screen with a giant "scoured." wordmark (the full stop is the one blue accent)
  - the problem in one sentence
  - the funnel 3,825 → 342 → 92 → **12**, plus "470 of 471 AI statements passed the source check"
  - the 12 shortlisted startups as a two-column grid of tiles, in place of photos
  - "how it works" (Read, Judge, Prove), and one floating "Open the tool" card
  - The style comes from unanim.studio (black, white and grey, lots of space, big type), with our free Geist font instead of their paid "Saans".
- **Why a separate static page, not a Streamlit page:**
  - Free Streamlit hosting puts apps to sleep, and a recruiter's first click would hit a "wake this app up" screen. A static page loads instantly from any free host (GitHub Pages, Netlify, Cloudflare Pages).
  - Streamlit can't do full-width layouts and type animation well.
  - It separates marketing (first impression, 10 seconds) from product (the analyst tool, which stays clear and dense).
- **Why generated, not hand-written:** every number and company comes from the database when `python -m spinout_scout.site` runs, after the quality gate passes, so the page can't drift from the data or show made-up figures. Company names take their real spelling from the company's own pages ("EnliteAI", "ki:elements") instead of CORDIS's capitals (`brand_name` in `present.py`).
- **Honesty on the page:** the descriptions are labelled as AI summaries of each company's own website (linked on every tile), the backtest is marked "in progress", and the page says "a first screen, not an investment recommendation".
- **Follow-up:** the tool went monochrome to match the next day (D38).

## 2026-11-24: New name

### D36. The project is renamed "scoured." (was "Spin-out Scout")
- **Why rename:** "Spin-out Scout" was long, and "scout" is the most crowded word in VC tooling.
- **Tagline:** *Every startup scoured. Every claim sourced.* "Scoured" is an anagram of "sourced", so the name carries the tool's main difference from Harmonic, Specter and the rest: every claim links to its source.
- **Alternatives checked by web search (2026-11-24):**
  - *Sourcery*: taken by an AI code-review startup.
  - *Scour* / *scour.ai*: crowded (a US data-search company, Scour AI, the old Scour.com, a Munich startup).
  - *scour.vc*: one letter from Scout VC (an Austin seed fund), and ".vc" makes it sound like a fund.
  - *Scout Up*: too close to ScoutAI, which sells "AI-powered startup discovery" to investors, the same pitch as ours.
  - *ScourUp*: free, but "scour up" isn't a natural phrase and gets misheard. Second choice.
  - *scoured.*: no conflict found. **Chosen.**
- **Written lowercase with a full stop:** "scoured." The full stop is blue in the app, the same colour as the logo square.
- **What changed:** the app's top bar, browser-tab titles and texts, the website reader's user agent (`scoured/0.1`), README, SPEC.
- **What didn't change:** the Python package is still called `spinout_scout`, and the database is still `spinout_scout.db`. Users never see these, and renaming them would touch every import for no benefit. The GitHub repo stays `vc-scouting` for now; it can be renamed before it goes public (GitHub redirects the old address).

---

## 2026-11-18: The 72-company check

### D35. Checking the newcomers works: 12 shortlisted, 99.8% of statements verified
- **Run:** 72 newcomers and EIC winners with a readable website. Claude Opus 5.5, effort medium, rules v2.
  - Approved by Jun at ~$2.25; **actual $2.63** (314,622 input and 68,824 output tokens), inside the worst-case $5.49.
  - 4 companies were checked in parallel to cut the wait (same cost).
  - No failed calls. The quality gate passed both before and after.
- **Verdicts:** **12 shortlisted** (startup AND AI core), 15 unclear, 45 rejected.
  - Shortlist: Aignostics, Apheris, EnliteAI, KI Elements, Onlim, PharmAI Discovery, Qruise, QuantPi, SimScale, StratifAI, Swisens, Synthara.
  - Compare the first trial (D26): 0 of 20. Targeting newcomers was the right fix.
- **Quality under the strict rules:** 470/471 statements verified (**99.8%**, threshold 95%); 1 reason quarantined.
  - Reasons split 190 *stated* (source says it, usually quoted) and 176 *inferred* (Claude's judgement).
  - 25 founding years and 7 spin-out parents survived the quote check.
- **Judgements that look right at a glance (to be measured properly by the golden set):**
  - Kiutra and Black Semiconductor: startups, but AI isn't their product (cryogenics, graphene photonics).
  - Volocopter: not an early-stage startup.
  - Enamine Germany and Canfield Scientific: branches of larger groups.
- **Open:** accuracy is not proven until Jun's golden-set labels exist. 15 of the 25 golden companies were in this run, so Jun should label them without looking at their verdicts.

---

## 2026-11-18: Analyst-first layout

### D34. Redesign the main page around an analyst's questions, not a landing page
- **Feedback from Jun:** the landing page felt cluttered and bombarded with information; it was hard to tell what was where. It has to be understandable for VC analysts.
- **Diagnosis:**
  - A marketing-style hero and big tiles pushed the work below the fold.
  - Internal jargon was everywhere: "seed list", "AI-tagged", "T1/T2", "stated/inferred".
  - Sorting by EU funding put consultancies at the top.
  - Cards didn't say what a company does.
  - The profile was one long scroll.
  - Filters were scattered.
- **New structure:**
  - **Title and status strip** in plain words: tracked · checked by AI · shortlisted · not yet checked · rejected.
  - **"How to read this" panel** explaining sources, verdicts and tiers in one place.
  - **Left filter panel:**
    - **Show:** Shortlisted / Unclear / Not yet checked / Rejected / All, each with its count. The default is the first non-empty group, in that order, so rejected companies are hidden by default.
    - **Country** and **Signals:** EIC winner, and newcomer (first EU project 2020+).
    - **Sort.** "Recommended" orders by verdict, then EIC winners, then newer companies.
    - **Advanced** (seed-list rules) at the bottom.
  - **List rows** show the one-line "what they do" (or "not yet checked"), the city, EU funding, years in EU research and the verdict.
  - **Company panel with three tabs:**
    - **Summary:** verdicts, what they do, a key-facts grid, and a short EU-records summary.
    - **Why:** the AI's reasons with quotes and the integrity line.
    - **Sources:** web pages read, and the EU records.
- **One plain verdict per company:** Shortlisted (startup AND AI core), Rejected (at least one clear "no"), Unclear, Not yet checked.
- **Known gap:** "Shortlisted" stays empty until the 72-company check runs (~$2.25, needs Jun's OK). The page then defaults to "Unclear", honestly showing where the AI is unsure.

---

## 2026-11-17: Hand labels

### D33. Hand labels stay human; the minimum is 15 companies and 20 audit rows; a labelling page makes it quicker
- **Question from Jun:** "Do I really have to do it myself?"
- **Answer:** Yes. If Claude labelled the golden set, the same AI family would be grading its own homework. Shared blind spots would inflate the accuracy number, and a sharp interviewer would see it.
- **To keep the effort reasonable:**
  - The minimums drop from 25 companies and 30 audit rows to **15 and 20**. More is welcome; the report only counts complete rows and shows "pending" with progress until the minimum is reached.
  - The new **"Label data" page** (`app/pages/label.py`):
    - one item at a time, with links to the website, a guessed Impressum page, the EU record and a web search;
    - buttons and boxes for each answer, checked against the rules (a source link is required for any yes/no; "no" in the audit needs a note);
    - saved straight into the same CSV files, so Excel still works.
  - The page **never shows the AI's verdicts**, so the labels stay independent.
- **Cost of the smaller set:** wider uncertainty around the accuracy figure. The report states the sample size next to every number.
- **Engineering note:** the shared look (colours, fonts, light/dark switch, top bar) moved to `app/ui.py`, so both pages use one design.

---

## 2026-11-17: Data-quality layer built (week 3)

### D32. The 95% quote threshold applies to answers made under the current rules; legacy answers are reported separately
- **What happened:** The first quality run under the new rules FAILED: 90.6% quote pass rate against a 95% threshold. Re-checking the 20 trial answers quarantined 12 statements: 10 founding years and 2 spin-out claims.
- **Why:** The trial prompt never asked for a quote behind a founding year, so those answers *cannot* pass the new check.
- **Decision:**
  - Every answer records which rule version produced it. The pass-rate threshold applies to rule version 2 (17 Nov) onwards.
  - Older answers appear on their own report line ("legacy"). Their failed parts **stay quarantined**, so nothing unverified is shown.
  - Re-running the 20 under the new rules (~$0.65) would bring them into the gated rate.
- **Why not lower the threshold or delete the old answers:** lowering it would weaken the rule for everyone; deleting would hide a real finding. Scoping by rule version keeps both the rule and the history honest.

### D31. How the data-quality layer works (implements D28)
- **Every fact** carries a source type, a tier and an `as_of` date. For CORDIS that is the grant signature date, otherwise the project start date. Older database files are upgraded in place, so nothing is lost.
- **Conflicts:** when CORDIS rows for the same organisation disagree (name, country, city, website), all values are kept in `conflicts` and the most frequent is shown. First run: **0 conflicts**, because CORDIS is internally consistent per organisation ID.
- **AI answers:**
  - Each reason is marked `stated` (a source says it) or `inferred` (Claude's judgement). The verdicts themselves are always labelled "AI judgement".
  - Quotes must be in the original language, and may now come from CORDIS text as well as websites.
  - A founding year needs a verbatim quote containing that year; a spin-out claim needs a verbatim quote.
  - Failures go to `quarantine` and never appear in the app.
- **Checks on every run** (`spinout_scout/quality/report.py`): verified-source rate, future dates, country codes, quote pass rate, unsourced output claims, implausible founding years, duplicates, page text, freshness, conflicts, quarantine, golden set, audit.
  - The loader, website reader, website finder and AI check all call the gate. The AI check calls it **before** spending money as well as after.
  - A failed threshold exits with code 1. The report goes to `reports/data_quality_<date>.md`.
- **First real report:** 100% of 12,619 facts fully sourced; 0 future dates; 0 unsourced output claims. Possible duplicates: **0.26%**, listed for review (e.g. "Cybergrid GmbH" vs "Cybergrid GmbH & Co KG"). They are not auto-merged, because a GmbH and a GmbH & Co KG can be legally separate.
- **Golden set:** 25 companies with a fixed random seed: 10 from the trial (mostly established firms) and 15 from the newcomer group (likely startups, plus edge cases such as German branches of foreign companies). Jun labels them in `golden/golden_set.csv`.
- **Audit:** `reports/audit_<date>.csv` holds 30 random records, half CORDIS facts and half AI statements. Jun marks each correct or not.

---

## 2026-11-17: Backtesting and data quality

### D30. Order of work: quality layer first, ranking next, backtest after; memos simplified; 72-company run on hold
- **Decision:**
  1. Build the data-quality layer (Part 2) next, including Jun's 25-company golden set.
  2. Then the point-in-time-safe ranking.
  3. Then the backtest-lite.
  4. The memo becomes one simple cited template instead of a polished feature.
  5. The approved-in-principle 72-company startup check (~$2.25) waits until the quality layer exists, so its results land straight in the new format (tiers, `as_of`, quarantine).
- **Why:** Quality first means every later number, including the backtest, rests on checked data. The memo is the easiest feature to simplify without weakening the core promise.
- **Time:** The full brief would take ~40–60 hours. With ~25–40 hours left before January, the plan is resized (SPEC §11).

### D29. Backtest-lite instead of the full backtest brief
- **What stays from Jun's brief:**
  - point-in-time data with `as_of < T` enforced by a test
  - a universe with no survivorship bias
  - outcome labels with dated public sources, kept in a table the scoring code can't read
  - a leakage probe and masked scoring
  - lift@k, precision@k and recall@k with bootstrap 95% CIs
  - random, heuristic and recency baselines
  - robustness checks, error analysis, reproducible snapshots
  - `BACKTEST.md` with limitations
- **What changes:**
  - **Universe:** CORDIS participants as of T, not new Handelsregister registrations, because there is no bulk register access (D2).
  - **Cutoffs:** 2 instead of 3+, with a third if time allows.
  - **Ablation and archived web pages:** optional.
- **Labels:** drafted with Claude web search (~$15–35, Jun approves). Jun hand-checks every positive and 30 negatives per cutoff.
- **Main limitation, stated up front:** the backtest measures the tool within its real coverage, companies that took part in EU research, not the whole startup market.
- **Interview angle:** "I didn't just build a ranking; I tested whether it would have worked in the past, against baselines, with confidence intervals, and controlled for the model already knowing the winners."

### D28. Adopt strict data-quality rules (Jun's brief, adapted to DACH)
- **Decision:** Implement Part 2 of Jun's "Backtesting and data quality" brief in full:
  - source tier, `as_of` and `retrieved_at` on every fact
  - "unknown beats a guess"
  - a quarantine table
  - conflicts kept and flagged
  - automated schema, logic, uniqueness, freshness and source-integrity checks
  - quote verification that quarantines on failure
  - an `inferred` flag
  - original German quotes kept
  - output citation checks
  - a 25-company golden set
  - 30-record manual audits with an error target below 5%
  - thresholds that stop a run
  - a data quality report per run
- **Adaptations:** Scope DACH, not Germany only (Jun confirmed on 2026-11-17). Tier 1 = CORDIS and EPO instead of the Handelsregister (D2).
- **Already in place:** quote verification (116/116 in the trial), "unclear" over guessing, sourceless founding years dropped (D25).
- **Full plan:** `docs/backtest-and-quality-plan.md`.

---

## 2026-11-17: Finding websites

### D27. Free domain guessing first, with strict name checks; web search only for the rest
- **Problem:** 123 newcomer and EIC-winner companies had no website in CORDIS (D26).
- **Method (free):** Turn each name into likely domains (name plus the country domain, .com, .ai, .io, .eu, .tech; umlauts both ways). A guess is accepted only if:
  - the domain exists,
  - robots.txt allows us,
  - the page contains the full company name,
  - it is not a parked "domain for sale" page,
  - and any redirect still lands on an address carrying the company's name.

  Names made only of generic words ("Data Solutions GmbH") are not guessed.
- **Result:** 71 found in 2.5 minutes. 2 were wrong because of redirects: "Cyber One" landed on an award page of the same name, and emotion3D's domain forwards to another company. That led to the redirect rule, a test, and their removal, leaving **69 websites**. Pages were then fetched for all of them, so **152 companies** now have readable homepages (from 85).
- **Interesting signal:** the list now includes recognisable AI and deep-tech startups (Aignostics, Apheris, Kiutra, Synthara, Qruise, QuantPi, Spiki, Black Semiconductor, Tune Insight).
- **Still missing:** 54 companies. Claude web search remains the option for them (D18). A 5-company pilot would measure its real cost before any wider use.

## 2026-11-16: AI startup check (week 2, step 2)

### D26. Trial finding: the check works, but our sample missed the startups
- **Trial:** 20 randomly chosen AI seed-list companies that have a website in CORDIS. Claude Opus 5.5, effort medium. Cost **$0.63** (82,354 input and 14,944 output tokens); the estimate was $0.73–1.53.
- **Integrity:** **116 of 116** reasons passed verification, including **89 word-for-word website quotes**. No invented quote or source.
- **Verdicts:** 0 of 20 were "startup with AI at the core"; 17 were not startups and 3 unclear. Where sources gave a founding year, it was 1983–2009. Spot checks agreed: Cyberbotics has sold the same product since 1998; JCMwave sells physics simulation, not AI.
- **Why:** Having a website listed in CORDIS selects *older* firms. Of the 125 "newcomers" (first EU project in 2020 or later), the group most likely to be startups, only 8 list a website, and the trial included just 2.
- **Next:** Find websites for the newcomers and the EIC Accelerator winners, then check those. Try free domain guessing first and Claude web search only for the misses (decision D18). For interviews: *the AI check proved the seed list wrong, so we changed the seed list rather than the AI.*

### D25. Startup check design: numbered sources, verified quotes, fixed answer format
- **How it works:** For each company, Claude gets numbered sources: E1… (stored CORDIS facts) and W1, W2 (its homepage and about page, up to 3,000 characters each). It returns a fixed JSON format (structured outputs):
  - `is_startup` and `ai_core` (yes / no / unclear)
  - a one-line "what they do"
  - reasons citing source IDs
  - founding year and spin-out parent, only when a source states them.
- **Verification in code:** every cited ID must exist, and every website quote must appear word for word (ignoring spacing and case) in the cited page. Failures are marked "unsupported" and shown with ⚠ in the app. A founding year or spin-out claim without a valid source is dropped.
- **Model settings:** Claude Opus 5.5 (the project default, D5) at effort `medium`. Server-side refusal fallback is switched on, so if Opus declines on safety grounds the API retries on a fallback model. Outside knowledge about the company is forbidden in the prompt.
- **Cost control:** a free `--dry-run` uses Anthropic's token counter to give the exact input size and a cost range before any paid run. Jun approves each paid run. Results go into `startup_checks` with tokens and cost, and are kept when CORDIS is rebuilt.
- **Option:** Run Sonnet 5.5 on the same 20 companies (about $0.37–0.77) to see whether a cheaper model agrees, before the full run.

### D24. Website reader: robots.txt first, homepage plus one "about" page, text only
- **Decision:** Fetch at most 2 pages per company: the homepage and the first same-site link that looks like an "about" page. Use an honest user agent, 1.5 seconds between requests to the same site, and 8 different sites in parallel. Keep visible text only (6,000 characters at most).
- **Results:** 98 companies had a website in CORDIS. We fetched 85 homepages and 71 about pages in 49 seconds. 3 sites were skipped because robots.txt disallows us. 9 didn't respond, possibly because the company no longer exists.
- **Privacy:** The text stays in the local database (not in Git) and feeds the check. The app shows only short quotes with links. Founder names that appear on a company's own site are not extracted or profiled.

---

## 2026-11-14: Front-end design

### D23. Light/dark theme switch; white top bar in light mode
- **Decision:** A sun/moon switch in the top bar lets the viewer pick light or dark. The choice is kept in the page address (`?theme=dark`), so a refresh or a shared link opens in the same theme. In light mode the top bar is white with a hairline border.
- **How:** Every colour is a named CSS variable, with one palette for light and one for dark (`THEMES` in `app/main.py`). Switching changes only which palette is written to the page. Streamlit's own controls (inputs, menus, switches) are restyled from the same variables.
- **Why:** Some viewers, and some demo rooms, suit dark better, and others light. Variables also mean any future colour change is made in one place.

### D22. White canvas and more whitespace (adjusts D20)
- **Feedback from Jun:** the dark version felt too cluttered, and Jun wanted a white background.
- **Change:**
  - The colour blocking is kept, adapted to white: a solid black top bar; electric-blue, black and light-grey tiles; a blue selected card; and a light-grey profile block.
  - About 1.5× more spacing between sections and inside cards.
  - Cards show only city, EU funding and an EIC tag.
  - Each source section shows 5 entries, with "show more" for the rest.
  - University names in sources are no longer in ALL CAPS.
- **Why:** In a 2-minute demo, the eye should land on one company and its reasons, not on a wall of tags and numbers.

### D21. Font: Geist (free, self-hosted) instead of TWK Everett
- **Context:** Jun's reference site (a Webflow site for DeepBook) uses TWK Everett, a commercial font from the Weltkern foundry that needs a paid web licence. That site loads it under its own licence.
- **Decision:** Use Geist and Geist Mono by Vercel (SIL Open Font License 1.1), the closest free match. The files live in `app/static/fonts/`, with the licence next to them, and Streamlit serves them itself.
- **Why:** Copying licensed font files from someone else's site would be a licence violation. Self-hosting rather than using a font CDN means visitors' IP addresses go to no third party (a Munich court ruled in 2022 that embedding Google Fonts breaches GDPR).
- **Option:** Switch to TWK Everett later if Jun buys a web licence. It's a one-line change.

### D20. Visual direction: futuristic dark with colour blocking (replaces the "research memo" light style)
- **Path:** Three mockups were compared (analyst terminal, research memo, modern dashboard). Jun first picked the research memo, then pointed to a futuristic fintech site as the target feel.
- **What we kept from the memo idea:** the company profile reads as a short memo whose sentences carry numbered footnotes linked to sources. The transparency rule stays visible in the design.
- **The look:** a black canvas with a faint dot grid, solid colour-block tiles (electric blue, off-white, dark), tight Geist headlines, Geist Mono for numbers and labels, and the selected company card as a solid blue block. Inspired by the reference site's style, but without its logo, wording or artwork.
- **Engineering notes:** the presentation helpers (`spinout_scout/present.py`: name casing, € formatting, footnote ranges, memo sentences) are tested separately. All text from the data is HTML-escaped before display, because it comes from an outside source.

---

## 2026-11-14: Week 2, step 1 (database + first page)

### D19. The app sends no usage statistics
- **Decision:** Turn off Streamlit's default anonymous usage tracking (`.streamlit/config.toml`).
- **Why:** Privacy by default. The app has no reason to report usage to a third party.

### D18. Only 98 of 342 AI candidates have a website in CORDIS, so the startup check must find websites first
- **Finding:** The `organizationURL` field in CORDIS is mostly empty.
- **Implication:** The startup check needs a reliable way to find each company's official website before it can read it.
- **Options (to decide at the start of step 2):**
  - Claude's web search tool: about $10 per 1,000 searches, so ~$2.50 for the ~244 missing websites, plus tokens.
  - Guessing domains from company names: free but unreliable.
  - Running the check on the 98 with websites first.

### D17. Database design: one SQLite file with an `evidence` table
- **Decision:** Tables for organisations, projects, participations, candidates (the seed list with its flags) and evidence. Every fact shown in the app is an evidence row: one plain sentence, the source URL (the CORDIS project page) and the retrieval date.
- **Why:** This is the transparency rule from SPEC §5 made concrete. Later AI steps may only cite evidence IDs, so "no invented facts" can be checked mechanically.
- **Also:** We only load projects that involve a DACH startup-like company (6,288 projects, 33 MB) rather than all of CORDIS, so the database stays small enough to deploy.

---

## 2026-11-14: Week 1 findings

### D16. Demo focus: research-backed AI startups in DACH, any sector (replaces D14)
- **Decision:** The demo thesis targets startups whose **core technology is AI**, whatever sector they apply it to (industry, health, climate…). The sector becomes a filter inside the thesis.
- **Alternatives:**
  - Industrial AI & robotics (D14): similar size, narrower story.
  - Several unrelated sectors at once: rejected, because a demo needs one sharp thesis, a quality check of ~100 companies is manageable by hand, and adding sectors later is just a filter (a v2 point).
- **Why:**
  - Same pool size as D14 (337 candidates, 21 EIC Accelerator winners).
  - It matches the AI-transformation roles Jun is applying for.
  - It targets a gap. Generic AI startup lists are well covered by commercial databases; AI startups *with research behind them* (EU grants, university partners, patents) are not.
- **Consequence:** The startup check also asks "Is AI core to the product, or a side feature?". A company gets the AI tag if any one of its EU projects mentions machine learning, so that question is needed.

### D15. Pinned library versions; pyarrow held at 25.0.1; launch tools via `python -m`
- **Finding:** Smart App Control also blocked part of pyarrow 26.0.1 (a brand-new release with no reputation yet), plus the small `streamlit.exe` launcher that pip creates. pyarrow 25.0.1 and `python -m streamlit` both run.
- **Decision:** Pin exact versions in `requirements.txt`, hold pyarrow at 25.0.1, and always start tools as `python -m streamlit` / `python -m pytest`.
- **Why:** Pinning makes the setup reproducible, on this laptop and on Streamlit Cloud. Working with the security control is better than switching it off.

### D13. Python 3.12 from python.org, not uv's build
- **Finding:** Windows Smart App Control is on and blocked uv's Python 3.12, because that build isn't digitally signed. The python.org builds are signed and run fine.
- **Decision:** Install the official python.org 3.12 (via winget). Keep uv for fast package installs. We won't touch the security setting.
- **Interview angle:** a real "works on my machine" lesson. Pinning versions matters, and so does respecting the security controls on the machine.

### D12. Pipeline adds a "startup check" before ranking
- **Finding:** CORDIS's SME flag is self-declared. A random sample of 15 DACH "SMEs" included engineering consultancies, a fruit farm and a foreign subsidiary, alongside real spin-outs like EXTOLL.
- **Decision:** Before ranking, Claude labels each company "venture-style startup / not", with cited reasons from its website and CORDIS. Analysts can override the label.
- **Why:** Without it, the shortlist would be full of companies no VC would call. This is also a realistic picture of analyst work: most of sourcing is filtering out noise.

### D11. CORDIS is the backbone; EIC Accelerator comes from CORDIS too
- **Finding:** CORDIS bulk CSVs are free and current (updated 10 Nov 2026) under the European Commission reuse notice (CC BY 4.0). They contain organisation type, SME flag, country, website, EU contribution and topics. EIC Accelerator grants appear in CORDIS too: 151 DACH SMEs.
- **Decision:** CORDIS provides both the seed list and the grant evidence. The per-round EIC PDFs are only a cross-check.
- **Seed list:** DACH, SME, private for-profit, worked with a university from its own country, project from 2021 on. That gives 1,211 companies.

### D10. Dropped the EPO Deep Tech Finder as a source
- **Finding:** No licence or reuse terms are stated on any EPO page about it. Its company list comes from Dealroom (a commercial database), and the app blocks automated access.
- **Why dropped:** We can't show that republishing it in a public app is allowed. "Respect each source's terms" beats convenience. It's still fine for manual cross-checks, and asking the EPO for permission is a v2 idea.

### D14. Recommended demo sector: Industrial AI & robotics (*superseded by D16*)
- **Data:** DACH candidate pool per sector: Industrial AI & robotics 343 (33 EIC Accelerator), Climate & energy hardware 224 (8), Semiconductors, quantum & photonics 170 (11), Medtech 62 (11). Script: `scripts/explore_sector_counts.py`.
- **Why:** The largest pool and the strongest EIC signal, so it is most likely to leave 100+ real startups after the startup check. Fallback: add semiconductors, quantum & photonics.

---

## 2026-11-14: Kickoff decisions

### D9. Public demo shows pre-computed results; live runs need a password
- **Decision:** The public link shows stored shortlists and memos. Running a new thesis needs a password.
- **Why:** A public app connected to a paid API lets anyone spend my credit. Pre-computed results also make the demo fast and reliable.

### D8. No inventor names stored; company-level data only
- **Decision:** From patents we keep the applicant, title, dates and number, but not inventor names. No founder profiles.
- **Why:** GDPR. Inventor and founder names are personal data, and the use case doesn't need them. Data minimisation is the principle here, and it's an easy one to defend.

### D7. Python 3.12 for the project, not the installed 3.15
- **Decision:** Run the project on Python 3.12 in its own virtual environment.
- **Why:** 3.15 is very new. Libraries like Streamlit and pandas may not ship ready-made packages for it yet, and Streamlit Community Cloud only offers a fixed set of versions. 3.12 is mature and widely supported.
- **Open:** install method (`uv` or python.org), see SPEC §12.

### D6. Stack: Python + SQLite + Streamlit + Claude API, hosted on Streamlit Community Cloud
- **Alternatives considered:**
  - A Next.js/React web app: nicer UI, but much more code, and Jun doesn't read JavaScript.
  - n8n workflows: good for scheduled monitoring, weak for an interactive UI.
  - Postgres: unnecessary at this size.
- **Why:** Cheapest (€0 hosting), fastest to a clickable demo, and all in one language Jun can read.

### D5. Default AI model: Claude Opus 5.5, with the cheaper-model decision left to Jun
- **Why:** Start with the most capable model so memo quality isn't the bottleneck. Then compare Sonnet and Haiku on five real memos before deciding where cheaper is good enough.
- **Expected cost:** about $15–25 a month on Opus, $5–12 on Sonnet. Spending cap in the Anthropic Console.

### D4. Transparency is the core feature: an evidence table plus mandatory citations
- **Decision:** Every fact is stored with its source URL and retrieval date. The AI may only cite stored evidence, and uncited factual sentences are flagged.
- **Why:** This is the gap against black-box scores in commercial tools and against "just ask ChatGPT". It also enforces the project rule "no invented facts".

### D3. Concept chosen: Spin-out Scout (thesis → shortlist → first-screen memo)
- **Alternatives:**
  - Berlin signal digest: weakest. Press coverage arrives too late, and the job API is unofficial.
  - Inbound memo from a URL or deck: smallest, but easy to dismiss as "ChatGPT does this", and it covers screening, not sourcing.
- **Why:** Narrow niche, one workflow done end to end, and transparent. That covers all three ways a student project can stand out. The inbound memo becomes a cheap v2, because the memo writer is shared.

### D2. Rejected: discovering Berlin startups via the Handelsregister
- **Finding:** The register portal has no API or bulk download. Its terms cap automated use at 60 lookups an hour and it blocks IPs that go over. Startupdetector already sells "new German registrations → startup shortlist".
- **Why rejected:** It's both against the terms at scale and already commercialised. Grants and patents are open, official and often earlier signals.

### D1. Niche: European university spin-outs (DACH first), for VC analysts in general
- **Alternatives:**
  - Mongolia/Central Asia: real personal edge, but too few startups for a convincing demo.
  - Berlin pre-seed: crowded, and the key data source is blocked (see D2).
- **Why:** Open, structured data exists (CORDIS, EPO, EIC). Spin-outs show up in grant and patent records before they raise. And the deep-tech funds investing in them are a clear user group.
