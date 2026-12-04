# scoured.

*Every startup scoured. Every claim sourced.*

**Thesis in, explained shortlist out.** An AI tool that helps VC analysts find research-backed AI startups and university spin-outs in Europe (DACH first) that fit an investment thesis. It shows *why* each company matched and links every fact to an official source.

> 🚧 **Status:** in development (MVP target: early January 2027). See [PROGRESS.md](PROGRESS.md).

## Why this exists

- Deep-tech seed investors want to meet research spin-outs before they announce a funding round.
- The earliest public traces of a spin-out are usually EU research grants and patent filings. Those sit in official databases (CORDIS, the European Patent Office) that are hard to search and never tied to a fund's thesis.
- Commercial platforms cover this partly, cost thousands per seat, and score companies as a black box.

scoured. does one analyst job end to end: **thesis → shortlist → first-screen memo**. It is transparent at every step: each score is broken down by criterion, and each claim cites its source.

## How it works (planned)

1. Write a thesis in plain language.
2. The tool turns it into an editable checklist: hard filters (geography, age) and soft criteria (sector fit, technology depth, traction signals).
3. It ranks spin-outs found in open EU data: CORDIS research grants (including EIC Accelerator wins) and EPO patents, after checking that each one is really a startup.
4. For any company, it writes a one-page memo in which every factual sentence cites stored evidence.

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
.venv\Scripts\python.exe -m spinout_scout.ingest.universities   # EPFL + TU Wien spin-off lists (free)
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
- Company-level data only. Inventor names from patents are **not** stored, and no people are profiled or scored.
- No LinkedIn data and no bulk lookups of the commercial register.
- Removal requests: open an issue on this repository.

## Data attribution

- University spin-offs: EPFL Startup Compass (public directory of EPFL startups, read politely per robots.txt; company-level data only).

Company and grant data: Source: CORDIS, © European Union, CC BY 4.0 (https://cordis.europa.eu). Changes: filtered, merged and annotated by this project.

Typefaces: Geist and Geist Mono by Vercel, SIL Open Font License 1.1 (`app/static/fonts/Geist-LICENSE.txt`), self-hosted.

## Project docs

- [SPEC.md](SPEC.md): what we're building, scope, plan
- [DECISIONS.md](DECISIONS.md): dated log of key decisions and why
- [PROGRESS.md](PROGRESS.md): what's done and what's next
