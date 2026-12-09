# Talking about scoured.

Material for the demo video, the CV, LinkedIn and conversations with VCs. Numbers as of 4 Dec 2026; update them
from the landing page before using them.

---

## 1. Two-minute demo video script

Record the screen at 1440×900, light theme, browser zoom 100%. Wake the hosted tool first. Speak slowly; the
times are a guide, not a stopwatch.

| Time | On screen | Say |
|---|---|---|
| 0:00–0:12 | Landing page, wordmark animates | "Deep-tech investors want to meet research spin-outs before they raise. The earliest traces are EU research grants and university spin-off lists: public, but scattered and impossible to search by thesis." |
| 0:12–0:25 | Scroll to the funnel numbers | "scoured. starts from 3,828 startup-like companies in Germany, Austria and Switzerland in EU grant data, adds the AI spin-offs from EPFL's and TU Wien's registers, and keeps 445 research-backed AI companies." |
| 0:25–0:35 | Click "Open the tool" | "An AI analyst read every company's website and answered two questions: is it a real startup, and is AI the product? 53 made the shortlist." |
| 0:35–0:55 | Click Prewave (or QuantPi) | "Each company gets a plain answer. What it does. Why it's on the list: founded 2017, spun out of TU Wien, AI is the core product. Every line has a source link: I can check it in one click." |
| 0:55–1:10 | Open "How we checked this" | "Behind that: every reason, the exact quote from the source, and whether the source states it or it's the AI's own reading. Code re-reads every page the AI quotes. If the quote isn't there, the claim is withheld." |
| 1:10–1:25 | Sector filter → "Health & life sciences"; then the funding line | "Analysts can filter by sector and country. For shortlisted companies the tool also looked up the latest funding round, and it says honestly when it couldn't confirm one." |
| 1:25–1:40 | Click "Download first-screen memo", show the file | "One click gives a first-screen memo for the investment team, with every source listed. And the whole list exports to CSV for the CRM." |
| 1:40–1:55 | Back to the landing page: the line under the funnel numbers | "I tested it: a second AI model checked a blind sample and found no unsupported statements in 30, and agreed with 14 of 15 shortlist decisions. The one miss led to a new rule: startups must prove they're young." |
| 1:55–2:00 | Wordmark | "scoured. Every startup scoured, every claim sourced." |

Tips: keep the mouse still while talking; cut pauses afterwards. If something on screen differs from the
script, say what's on screen.

## 2. CV and LinkedIn

**CV (projects section, 3 lines):**

> **scoured.: AI deal-sourcing tool for VC analysts** (personal project, Nov 2026–Jan 2027) · Python, SQLite, Claude API, Streamlit
> Built a tool that screens 445 research-backed AI companies in DACH from EU grant data and university spin-off registers; an AI analyst checks each, and code verifies every quoted source (99.4% of 2,558 statements verified, blind-tested by a second model).
> Shortlists 53 startups with cited reasons, verified funding rounds and one-click first-screen memos; [link].

**LinkedIn (featured project / post, ~4 lines):**

> I built scoured., a first-screen tool for VC analysts looking for research-backed AI startups in Germany, Austria and Switzerland.
> It starts from public EU research grants and university spin-off registers, has an AI analyst check whether each company is a real startup with AI at its core, and shows every reason with a link to its source. Code re-reads every quote; anything unproven is withheld.
> 445 companies screened, 53 shortlisted, each with a one-click memo. Built with Python and the Claude API, for €0 hosting.
> Try it: [link] · Feedback from investors very welcome.

**One sentence (for intros and emails):**

> "I built a small tool that finds research-backed AI startups in DACH from EU grants and university registers, and shows a VC analyst exactly why each one made the list, with a source for every claim."

## 3. What v2 would add

Ordered by what investors are most likely to ask for:

1. **Thesis search:** type a fund's thesis in plain words ("seed, B2B AI for industry, DACH, university-backed")
   and get a ranked list with the reasons per criterion. The "Thesis search · soon" button marks the spot.
2. **More sources:** ETH Zurich, TUM, KIT and other university registers; EPO patent filings; accelerator
   cohorts (e.g. UnternehmerTUM, Venture Kick). More sources, same verification.
3. **Weekly signal monitor:** re-check sources every week and send a digest of new spin-offs and changes
   (a new EU grant, a new website, a funding round). This is where "before they raise" really pays off.
4. **A conclusive backtest:** a first version is done ([`BACKTEST.md`](../BACKTEST.md)). It scored companies on
   EU records available at a past date and checked who raised in the next 18 months. Result: inconclusive. Only
   ~1 in 40 EU-project SMEs raised, too few to tell any ranking from luck. v2 needs a pool with more startups in
   it (accelerator cohorts, spin-off registers) and real founding dates.
5. **CRM export:** push shortlisted companies into Affinity, HubSpot or Attio instead of a CSV.
6. **Team review:** v1 already has an "Overrule the AI" button per company (the AI's verdict stays visible, and
   the quality report counts overrides). v2 makes it shared: several analysts, who changed what, and the
   overrides feeding an accuracy dashboard.
7. **More of Europe:** the Nordics or France use the same EU grant data, so they are mostly a configuration change.

## 4. Questions you'll be asked (short answers)

- **"Why not just ask ChatGPT?"** It can't see a curated universe of 445 companies, it doesn't re-read its
  sources, and it mixes facts with guesses. Here code checks every quote, and the AI's own conclusions are labelled.
- **"How do you know it's right?"** Automated checks on every run (quote pass rate, duplicates, unsourced
  claims), a quarantine for failures, a blind test by a second model, and hand labels (golden set and audit).
  Be honest about what's still open (see PROGRESS.md).
- **"Why not Harmonic or Dealroom?"** Not competing on breadth. This is narrower (research-backed AI in DACH),
  free, and transparent about why each company is there.
- **"What did it cost?"** About $97 in API credits in total: ~$54 for the tool's checks, ~$43 for the backtest labels; hosting €0.
- **"Does the ranking actually work?"** I don't know yet, and I can show why. I fixed the rule before looking at outcomes, labelled 294 companies, and found only ~1 in 40 raised within 18 months. That is too few to beat luck by a measurable margin. I reported it as inconclusive instead of picking the flattering year ([`BACKTEST.md`](../BACKTEST.md)).
- **"What would you do differently?"** Start from the verification rules earlier: the blind test found two
  real problems (same-name websites, an old company marked as a startup), and both became permanent checks.
