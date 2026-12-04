# Backtest: would the ranking have spotted future fundraisers?

> Status 4 Dec 2026: **partial and inconclusive.** 232 of 294 companies labelled, labels not yet hand-checked.
> Full numbers: [`reports/backtest_2026-12-04.md`](reports/backtest_2026-12-04.md). Decisions: D57–D60.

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
- **Labels:** an AI web search per company (Claude Sonnet) lists every round since 2021 with a source and a quote;
  code re-reads each page to verify the quote. Labels are stored apart from the ranking code, which never opens them.
- **Metrics:** precision@k (share of the top k that raised) and lift@k (precision divided by the base rate),
  with 95% bootstrap intervals.

## Result (232 of 294 companies labelled)

| | End-2022 cutoff (rounds Jan 2023–Jun 2024) | End-2023 cutoff (rounds Jan 2024–Jun 2025) |
|---|---|---|
| Random sample (base rate) | 2 of 45 raised (4%) | 1 of 44 raised (2%) |
| Our ranking, top 50 | 3 of 44 (7%; 95% range 0–16%) | 0 of 45 |
| "EIC or university" rule, top 50 | 1 of 39 | 0 of 32 |
| "Newest first", top 50 | 1 of 42 | 3 of 49 (6%; 0–14%) |

**What this means in plain English:** in this pool, only about 1 company in 30 raises a venture round in any
18-month window. So a top 50 holds 0–3 such companies, whichever ranking you use, and every interval includes
"no better than random". **The backtest cannot tell the methods apart, in either direction.** It is not evidence
that the ranking works, and not evidence that it doesn't.

## Limitations, stated up front

1. **Too few positives.** A pool of EU-project SMEs is mostly established R&D firms, not startups about to raise.
   Telling a 2x lift from luck would need several hundred labelled companies per cutoff or a pool with a higher
   base rate.
2. **Incomplete labels.** 62 companies are missing: 13 where the web search failed and the AI correctly reported
   "SEARCH_FAILED" instead of guessing, and 49 left when the API credit ran out on 4 Dec. The missing ones are not a
   random subset (searches seem to fail more often for companies with more news: Sarcura, one of the 13, has raised
   at least two rounds), so they could hold positives.
3. **Not hand-checked yet.** Every number above is from AI-drafted labels whose quotes were verified by code. Jun's
   hand-check sheet (`backtest/hand_check.csv`, 13 rounds and 60 "none found" companies) is still open.
4. **"Young" means "new to EU projects", not "young company".** Example: Meteomatics (founded 2012, Series C of
   $22M in January 2025) had its first EU project in 2023, so the score treated it as a newcomer. Company age from a
   dated register would fix this; it is not in CORDIS.
5. **What it does not test.** The live tool's AI shortlist reads today's websites, which would leak the future into
   a past ranking, so it can't be backtested this way. Only the transparent rule over dated EU records is tested.
6. **Data start.** CORDIS covers 2014 onwards, and SME status is as reported today.

## What it cost and what went wrong

Labels cost about **$43** in API fees (Sonnet, about $0.17 per company). Two lessons worth more than the numbers:
- **"Nothing found" must be checked separately from "found".** The first run stored 122 "no round" answers where
  the search had actually failed (D59). The code now refuses to store an answer unless a search returned results
  and the answer doesn't report a failure, and failed answers are kept in a log to read, not guess about.
- **A ranking rule must be fixed before the labels exist.** It was (D58). Meteomatics is the kind of case that
  tempts you to change the rule afterwards; a change now would need a new version number and a fresh test.

## What would make it conclusive (v2)

- A pool with more startups per company: accelerator cohorts or university spin-off registers with founding dates.
- A dated company register for real company age.
- Finishing the 62 labels and Jun's hand-check.
