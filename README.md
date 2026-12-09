# scoured.

*Every startup scoured. Every claim sourced.*

**A first screen of research-backed AI startups in Germany, Austria and Switzerland, for VC analysts.**
scoured. finds young AI companies in EU research grants and university spin-off registers, has an AI analyst
check each one ("is it a real startup? is AI the product?"), and shows the answer in one plain sentence per
reason, each linked to its source. Code re-reads every source the AI quotes; anything that fails is withheld.

![The landing page](docs/screenshots/landing.png)

![The tool: shortlist on the left, the company panel with cited reasons on the right](docs/screenshots/tool.png)

> **Status (Dec 2026):** working on real data. 445 companies tracked, 381 checked, **53 shortlisted**, every
> founding year verified, 99.4% of AI statements matched to their source. Public demo: see
> [docs/deploy.md](docs/deploy.md). Progress: [PROGRESS.md](PROGRESS.md).

## Why this exists

- Deep-tech seed investors want to meet research spin-outs before they announce a funding round.
- The earliest public traces of these companies are EU research grants and university spin-off lists. They are
  official and free, but scattered, hard to search and never tied to an investor's questions.
- Commercial platforms (PitchBook, Dealroom, Harmonic…) cover this partly, cost thousands per seat, and score
  companies as a black box. scoured. is narrower, and it shows its working.

## How it works

1. **Find:** 3,828 startup-like companies in DACH from CORDIS (EU research grants, incl. EIC Accelerator), narrowed
   to 445 that work on AI with a university link, plus AI spin-offs from EPFL's and TU Wien's own registers.
2. **Read:** each company's own website (robots.txt respected), checked to really belong to that company
   (city check plus an identity check).
3. **Check:** Claude answers two questions per company, citing numbered sources. Code verifies every quote
   word for word; a founding year of 2014 or later must be proven on a public page or a university register.
4. **Show:** a shortlist with one-liners, sector and country filters, a company panel ("what it does", "why it's
   on the list", latest verified funding round), a CSV export and a one-page memo download. The AI's own
   conclusions are labelled "AI's reading", so they can't pass for facts the source states. An analyst can
   overrule the AI's verdict with a reason; the AI's verdict stays visible next to the analyst's call.
5. **Prove:** automated data-quality checks with stop thresholds after every step, a quarantine for failed
   records, hand-label sheets, and blind tests by a second AI model
   ([round 1 results](reports/verification/2026-12-03/RESULTS.md)).

6. **Test the ranking on the past:** a backtest scored companies on EU records available at the end of 2022 and
   2023 and checked who raised a round in the next 18 months. Result: **inconclusive**. Only about 1 in 40 of
   these companies raised, too few to tell any ranking from luck. The method, numbers and limitations are in
   [BACKTEST.md](BACKTEST.md).

Every decision and its reason is logged in [DECISIONS.md](DECISIONS.md).

## Run it locally

Requires **Python 3.12** (from python.org).

```bash
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env   # then add your API keys
```

Download the two CORDIS files into `data/raw/cordis/` and unzip each into its own folder (`horizon/`, `h2020/`):
- https://cordis.europa.eu/data/cordis-HORIZONprojects-csv.zip
- https://cordis.europa.eu/data/cordis-h2020projects-csv.zip

Then build the database (about 10 seconds), add the university spin-off register (D53), and start the app:

```bash
.venv\Scripts\python.exe -m spinout_scout.ingest.cordis
.venv\Scripts\python.exe -m spinout_scout.ingest.universities   # EPFL, TU Wien + ETH spin-off lists (free; --skip-eth to skip ETH)
.venv\Scripts\python.exe -m spinout_scout.demo                  # public copy for hosting (free; see docs/deploy.md)
.venv\Scripts\python.exe -m streamlit run app/main.py
```

Fetch company websites (free, respects robots.txt) and run the AI startup check:

```bash
.venv\Scripts\python.exe -m spinout_scout.enrich.website
.venv\Scripts\python.exe -m spinout_scout.check.startup --sample 20 --dry-run   # free: exact token count and cost
.venv\Scripts\python.exe -m spinout_scout.check.startup --sample 20 --run       # paid: calls the Claude API
```

Short one-liners for the app's list (the AI only rewords the verified description; code rejects new numbers or names):

```bash
.venv\Scripts\python.exe -m spinout_scout.check.tagline --dry-run   # free: exact token count and cost
.venv\Scripts\python.exe -m spinout_scout.check.tagline --run       # paid: calls the Claude API
```

Shortlist extras (paid, run after new checks; each step verifies its sources by code):

```bash
.venv\Scripts\python.exe -m spinout_scout.check.age --run        # founding year before "startup: yes" (D48)
.venv\Scripts\python.exe -m spinout_scout.check.funding --run    # latest verified funding round (D50)
.venv\Scripts\python.exe -m spinout_scout.check.sectors --run    # sector tags for the filter (D51)
```

Data quality (runs automatically after every pipeline step; stops on a failed threshold):

```bash
.venv\Scripts\python.exe -m spinout_scout.quality.report    # writes reports/data_quality_<date>.md
.venv\Scripts\python.exe -m spinout_scout.quality.audit     # 30 random records to hand-check
.venv\Scripts\python.exe -m spinout_scout.quality.golden    # golden-set sheet (never overwrites labels)
```

Hand labels (golden set and audit) are entered on the app's **Label data** page (top bar).

Independent check by an outside person or AI model (random sample; the answer key stays separate):

```bash
.venv\Scripts\python.exe -m spinout_scout.quality.verify_pack build              # writes reports/verification/<date>/
.venv\Scripts\python.exe -m spinout_scout.quality.verify_pack score answers.csv  # compares the checker's answers
```

Landing page (the "front door": one static page in `site/`, built from the database, so re-run it after a new check):

```bash
.venv\Scripts\python.exe -m spinout_scout.site                                  # "Open the tool" -> localhost:8501
.venv\Scripts\python.exe -m spinout_scout.site --tool-url https://<hosted-app>   # for the public version
.venv\Scripts\python.exe -m http.server 8600 --directory site                   # preview at http://localhost:8600
```

Logo files (the "scoured." wordmark and the "s." icon) live in `brand/`. They are drawn from the Geist font by `.venv\Scripts\python.exe scripts\make_logo.py` (needs `requirements-dev.txt`); rebuild the landing page afterwards so it picks up new icons.

The two are linked: "Open the tool" on the landing page leads to the app, and the "scoured." brand in the app's top bar leads back. Once both are hosted, set `SCOURED_LANDING_URL` (environment variable) for the app and rebuild the page with `--tool-url`.

Run the tests with `.venv\Scripts\python.exe -m pytest`.
Check that your keys are set and working (prints no secrets) with `.venv\Scripts\python.exe scripts\check_keys.py`.

> **Windows note:** use `python -m streamlit` / `python -m pytest` rather than `streamlit.exe`. If Smart App Control is on, it blocks the small launcher `.exe` files that pip creates, but not Python itself.

## Data and privacy

- Public and official sources only. Each source's access rules are recorded in [docs/data-sources.md](docs/data-sources.md).
- Company-level data only. No people are profiled or scored; the public demo copy contains no person names (D56).
- No LinkedIn data and no bulk lookups of the commercial register.
- Removal requests: contact the author; the company is taken out of the data.

## Data attribution

- University spin-offs: EPFL Startup Compass and TU Wien Informatics spin-offs (public lists, read per robots.txt; company-level data only).

Company and grant data: Source: CORDIS, © European Union, CC BY 4.0 (https://cordis.europa.eu). Changes: filtered, merged and annotated by this project.

Typefaces: Geist and Geist Mono by Vercel, SIL Open Font License 1.1 (`app/static/fonts/Geist-LICENSE.txt`), self-hosted.

## Project docs

- [SPEC.md](SPEC.md): what we're building, scope, plan
- [DECISIONS.md](DECISIONS.md): dated log of key decisions and why
- [PROGRESS.md](PROGRESS.md): what's done and what's next
- [BACKTEST.md](BACKTEST.md): would the ranking have spotted future fundraisers?
