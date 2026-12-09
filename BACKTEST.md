# Backtest: would the ranking have spotted future fundraisers?

> Status 9 Dec 2026: **complete and inconclusive.** All 294 companies labelled; labels not yet hand-checked by Jun.
> Full numbers: [`reports/backtest_2026-12-09.md`](reports/backtest_2026-12-09.md). Decisions: D57–D61.

## The question

If an analyst had used a simple, transparent ranking at the end of 2022 (or 2023), using only the EU records public
at that date, would its top picks have raised a venture round in the next 18 months more often than random picks?

## Method (fixed before any outcome was known)

- **Who is in the pool:** every private SME in Germany, Austria or Switzerland that took part in an AI-tagged EU
  project signed by the cutoff, including companies that later closed. 567 companies at end-2022, 639 at end-2023.
  Built from CORDIS only, so nothing from after the cutoff can leak in (code asserts it; tests check it).
- **The ranking under test** (`spinout_scout/backtest/score.py`, version 1, committed before the first label):
  points for a young EU track record, an innovation grant for the company's own product (SME Instrument / EIC),
  a university partner, coordinating an AI project, and the number of AI projects; minus points for more than 10 EU
  projects (looks like an R&D service firm).
- **Compared with:** "EIC Accelerator winner or university-linked first" (a common rule of thumb), "newest first",
  and a fixed random sample of 60 companies (the base rate).
- **Outcome:** an equity round (pre-seed to Series C, or an undisclosed venture round) announced between the month
  after the cutoff and 18 months later, with a public source whose quote our code finds on the page. Grants, loans,
  prizes and acquisitions don't count.
- **Labels:** an AI web search per company lists every round since 2021 with a source and a quote; code re-reads
  each page to verify the quote. 232 companies were labelled through the API (Claude Sonnet), the last 62 by Claude
  Code research agents with the same rules and the same quote check, after the API credit ran out (D61). Labels are
  stored apart from the ranking code, which never opens them.
- **Metrics:** precision@k (share of the top k that raised) and lift@k (precision divided by the base rate),
  with 95% bootstrap intervals.

## Leakage control: could the ranking have "known" the future?

The plan (`docs/backtest-and-quality-plan.md` §1.6) asked for a leakage probe: ask an AI what it already knows about
each company, because an AI that scores companies may remember which ones later raised. That probe isn't needed
here, and this is why:
- **No AI does the scoring.** The ranking is a fixed formula over counts and dates (`score.py`). It never sees a
  company name, website or description, so it has no memory to leak from.
- **Only records dated on or before the cutoff reach the formula.** `features()` refuses to run otherwise, and a
  test checks that a 2024 project is invisible at end-2022.
- **The scoring code never opens the outcomes.** A test reads the source of `universe.py` and `score.py` and fails
  if either imports the label or evaluation code.
- **The formula was committed before the first label existed** (D58), so it can't have been tuned on the outcomes.

What remains is leakage through the data itself: CORDIS is today's download, so a company's SME status and name are
as reported now, not as they were at the cutoff (Limitations 6).

## Result (all 294 companies labelled)

| | End-2022 cutoff (rounds Jan 2023–Jun 2024) | End-2023 cutoff (rounds Jan 2024–Jun 2025) |
|---|---|---|
| Random sample (base rate) | 2 of 60 raised (3%) | 1 of 60 raised (2%) |
| Our ranking, top 50 | 3 of 50 (6%; 95% range 0–14%) | 1 of 50 (2%; 0–6%) |
| "EIC or university" rule, top 50 | 2 of 50 (4%) | 0 of 50 |
| "Newest first", top 50 | 1 of 50 (2%) | 3 of 50 (6%; 0–14%) |

Companies in our ranking's top 50 that raised: Klepsydra Technologies, SynSense and Fixposition (end-2022), and
Cogvis (end-2023; borderline, see Limitations 3).

**What this means in plain English:** in this pool, only about 1 company in 40 raises a venture round in any
18-month window. So a top 50 holds 0–3 such companies, whichever ranking you use, and every interval includes
"no better than random". Over both cutoffs our ranking found 4 of 100 against a base rate of 3 of 120, which looks
like 1.6x but is well within luck. **The backtest cannot tell the methods apart, in either direction.** It is not
evidence that the ranking works, and not evidence that it doesn't.

## Limitations, stated up front

1. **Too few positives.** A pool of EU-project SMEs is mostly established R&D firms, not startups about to raise.
   Telling a 2x lift from luck would need several hundred labelled companies per cutoff or a pool with a higher
   base rate.
2. **Two labelling routes.** 62 companies (13 whose API search had failed, 49 left when the API credit ran out)
   were labelled by Claude Code agents with the same rules, format and quote check. They are marked
   `claude-code-agent` in `backtest/outcomes.db`, so the two routes can be compared. Agents found rounds for 8 of the
   62; spot-checks of Sarcura, Mondaic and Heliatek agreed with them.
3. **Not hand-checked yet.** Every number above is from AI-drafted labels whose quotes were verified by code. Jun's
   hand-check sheet (`backtest/hand_check.csv`, 16 rounds and 60 "none found" companies) is still open. One case to
   look at first: Cogvis's "seven-figure investment" (reported March 2025, inside the window) came from a Raiffeisen
   bank that took a stake, but sources differ on which bank and on the timing (one says autumn 2025, outside it).
4. **"Young" means "new to EU projects", not "young company".** Example: Meteomatics (founded 2012, Series C of
   $22M in January 2025) had its first EU project in 2023, so the score treated it as a newcomer. Company age from a
   dated register would fix this; it is not in CORDIS.
5. **What it does not test.** The live tool's AI shortlist reads today's websites, which would leak the future into
   a past ranking, so it can't be backtested this way. Only the transparent rule over dated EU records is tested.
6. **Data start.** CORDIS covers 2014 onwards, and SME status is as reported today.

## What it cost and what went wrong

Labels cost about **$43** in API fees (Sonnet, about $0.17 per company); the last 62 cost nothing extra. Two lessons worth more than the numbers:
- **"Nothing found" must be checked separately from "found".** The first run stored 122 "no round" answers where
  the search had actually failed (D59). The code now refuses to store an answer unless a search returned results
  and the answer doesn't report a failure, and failed answers are kept in a log to read, not guess about.
- **A ranking rule must be fixed before the labels exist.** It was (D58). Meteomatics is the kind of case that
  tempts you to change the rule afterwards; a change now would need a new version number and a fresh test.

## What would make it conclusive (v2)

- A pool with more startups per company: accelerator cohorts or university spin-off registers with founding dates.
- A dated company register for real company age.
- Jun's hand-check of the positives and a sample of "none found".
