# Backtest and data-quality plan

> Adapted on 2026-11-17 from Jun's brief "Backtesting and data quality". Scope: **Germany, Austria and Switzerland (DACH)**.
> Agreed changes from the brief: DACH instead of Germany only; no Handelsregister (no bulk access, 60 lookups an hour; DECISIONS D2); a **backtest-lite** sized to the January deadline; data quality (Part 2) implemented first and in full. See DECISIONS D28–D30.

---

## Part 2 first: strict data quality

**Status 2026-11-17:** built (D31–D32). First report PASS. Pending: Jun's golden-set labels and first manual audit.

Built before any further paid run, so every later result lands in the quality-controlled format.

### 2.1 Rules
1. **No fact without a source.** Every stored fact has `source_url`, `source_type`, `source_tier`, `retrieved_at` and `as_of` (the date the information first became public).
2. **Unknown beats a guess.** Missing values stay empty and are shown as "unknown".
3. **Failed records go to quarantine.** A `quarantine` table records the failure reason. Quarantined records never reach rankings, memos or the UI.
4. **Checks run automatically on every pipeline run** and stop the run when a threshold is breached.

### 2.2 Source tiers (adapted)
| Tier | Source type | In this project |
|---|---|---|
| 1 | Official registries and public funding records | CORDIS (EU grants, EIC), EPO patents. *Handelsregister: not used (D2)* |
| 2 | The company's own website or official announcements | Fetched homepages and about pages |
| 3 | Reputable press | Funding news, for backtest labels |
| 4 | Aggregators and directories | Not used for facts |
| 5 | Values extracted by an LLM from tier 1–4 text (never from model memory) | Startup-check verdicts and reasons |

When sources disagree, keep every value, flag the conflict and show the highest-tier value. Report open conflicts on every run.

### 2.3 Automated checks (pytest, plus plain Python checks; pandera only if it earns its place)
- **Schema:** required fields present, correct types, valid dates, URLs and country codes.
- **Logic:** no dates in the future; funding round after founding; amounts positive and plausible. In backtest snapshots, no `as_of` on or after the cutoff.
- **Uniqueness and entity resolution:** one record per company. Match on CORDIS organisation ID first, then website domain, then fuzzy name plus city. Report the duplicate rate and every merge.
- **Freshness (live mode):** flag records not refreshed within 90 days.
- **Source integrity:** the source was reachable when retrieved, and its text is stored so every claim can be re-checked.

### 2.4 LLM extraction controls (largely in place since D25)
- The model extracts; it doesn't "know". It returns each value plus an exact supporting quote.
- **Quote verification in code** ✅ is already built. To add: a mismatch sends the value to quarantine, not just a ⚠ mark.
- Fixed JSON output with "unknown" allowed ✅. Anything the model *infers* rather than finds stated is marked `inferred: true` and shown differently.
- German-language sources: keep the original German quote and verify against it. Translations are display-only.

### 2.5 Output checks
- Every factual sentence in a memo or summary cites a stored, verified source. A checker fails any uncited claim.
- Numbers in outputs must match stored values exactly.

### 2.6 Golden set
- **Jun hand-labels 25 DACH companies** field by field: startup yes/no, AI core yes/no, founding year, spin-out parent, website. Each label gets a source link.
- Every run must reproduce the key fields. It also gives an **accuracy number for the AI check**, and settles Opus versus Sonnet with evidence.

### 2.7 Manual audits
- Each run samples 30 random records for hand-checking. Track the factual error rate per run. **Target below 5%.** A run above target is not used for the backtest or the demo.

### 2.8 Thresholds that stop a run (starting values; changes go in DECISIONS.md)
| Check | Threshold |
|---|---|
| Facts with a verified source | ≥ 98% |
| Quote-verification pass rate | ≥ 95% |
| Duplicate rate after resolution | ≤ 1% |
| Golden-set accuracy on key fields | 100% for facts, reported for judgements |
| Manual-audit error rate | < 5% |
| Unsourced claims in outputs | 0 |

### 2.9 Data quality report
Each run writes `reports/data_quality_<date>.md` with:
- counts and completeness per field
- % of facts with a verified source
- quote pass rate and duplicate rate
- open conflicts
- quarantine counts by reason
- staleness
- golden-set and audit results
- pass or fail against each threshold

---

## Part 1 afterwards: backtest-lite

### 1.1 Question
If an analyst had used the tool on date **T**, would its top-ranked DACH AI companies have raised a priced round more often than chance? And how many days before the public announcement would the tool have flagged them?

### 1.2 Cutoffs and window
- **Two cutoffs, with a third if time allows:** 31 Dec 2022 and 31 Dec 2023; optionally 30 Jun 2024.
- **Outcome window:** 18 months for every cutoff. Each cutoff is reported separately, then summarised.

### 1.3 Point-in-time data
- **Scoring uses only dated CORDIS facts** (project signature or start date before T), plus EPO patents published before T if they're ready.
- **Today's websites are never used** to describe a company at T. Archived snapshots (Wayback Machine) are optional, and only if their terms and coverage check out.
- `as_of < T` is enforced in code, with a test that fails if any later record reaches feature building or scoring.

### 1.4 Universe (no survivorship bias)
- **Every DACH organisation in CORDIS that is an SME, private for-profit, and had an AI-tagged EU project signed before T.** That includes companies that later dissolved or never raised.
- Log the universe size per cutoff.
- **Limitation, stated plainly:** this covers only companies that took part in EU research. That is the tool's actual coverage, not the whole startup market.

### 1.5 Outcome labels
- **Positive:** a priced pre-seed, seed or Series A round announced within the window, with at least one dated public source and URL. The exact definition is fixed before the run.
- **Negative:** no qualifying round found. The sources searched are recorded ("not found" ≠ "didn't happen").
- **Drafting:** Claude web search drafts the labels, verified against the source text (paid; estimated $15–35; Jun approves first).
- **Hand-checking:** Jun checks every positive and 30 negatives per cutoff.
- Labels sit in a separate `outcomes` table that scoring code **cannot read**, enforced by code separation and a test.

### 1.6 Leakage control
- Score from masked features only: no company, founder, product or domain names in scoring prompts.
- **Leakage probe:** ask the model with no context what it knows about each company. Flag recognised ones.
- Report every metric twice: on the full universe, and with flagged companies excluded.
- The LLM never sees labels.

### 1.7 Metrics and baselines
- **Metrics:**
  - base rate
  - precision@k and **lift@k** (headline) for k = 10, 25, 50
  - recall@k
  - median time advantage in days
  - average precision
- **Bootstrap 95% confidence intervals** (1,000 resamples) and sample sizes next to every number.
- **Baselines:**
  - random (1,000 orderings)
  - simple heuristic: EIC winner or university-linked
  - recency: newest first EU project first.

  Where the tool doesn't beat a baseline, the report says so plainly.

### 1.8 Robustness, error analysis, reproducibility
- **Robustness:** stability across cutoffs, and outcome windows of 12 and 24 months. Ablation (one signal group removed at a time) if time allows.
- **Error analysis:** the top 10 false positives and the bottom 10 false negatives per cutoff, each with a reason and a fix.
- **Reproducibility:** frozen snapshots with file hashes, one command to re-run, fixed seeds, and model name, version and prompt hash logged per run.

### 1.9 Output
- **Scripts and snapshots:** a `backtest/` folder.
- **`BACKTEST.md`:**
  - method and universe sizes
  - label definitions
  - metrics with confidence intervals
  - baselines
  - leakage probe
  - robustness
  - error analysis
  - **Limitations**
- **A chart** of precision@k against each baseline.

### What "lite" leaves out of the original brief, and why
| Original | Lite | Why |
|---|---|---|
| Universe from new Handelsregister registrations | CORDIS participants as of T | No bulk register access (D2) |
| 3+ cutoffs | 2, optionally 3 | Time until January |
| Full ablation | If time allows | Time |
| Archived web pages as a core input | Optional | Coverage and terms unchecked; CORDIS dates are already point-in-time |
