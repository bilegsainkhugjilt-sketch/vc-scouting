"""SQLite database: schema and connection helper.

Everything the app knows lives in one file, data/spinout_scout.db. The key idea is the
`evidence` table: every fact we show about a company is a row there, with the URL it
came from and the date we retrieved it. The AI steps later may only cite these rows.
"""
import os
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "data" / "spinout_scout.db"
DEMO_DB = ROOT / "demo" / "scoured_demo.db"  # slim public copy (spinout_scout/demo.py, D56)


def app_db() -> Path:
    """The database the app shows: $SCOURED_DB if set, else the working database, else the public demo copy."""
    if os.environ.get("SCOURED_DB"):
        return Path(os.environ["SCOURED_DB"])
    return DEFAULT_DB if DEFAULT_DB.exists() else DEMO_DB


def is_public() -> bool:
    """Public mode (D56): the hosted demo. On when running from the demo copy, or with SCOURED_PUBLIC=1."""
    return os.environ.get("SCOURED_PUBLIC") == "1" or app_db() == DEMO_DB

SCHEMA = """
-- Companies and other organisations that appear in EU projects
CREATE TABLE IF NOT EXISTS organisations (
    org_id        TEXT PRIMARY KEY,   -- CORDIS organisationID
    name          TEXT NOT NULL,
    short_name    TEXT,
    country       TEXT,               -- ISO code, e.g. DE
    city          TEXT,
    website       TEXT,
    is_sme        INTEGER,            -- 1 = self-declared SME
    activity_type TEXT                -- PRC company, HES university, REC research org, ...
);

-- EU-funded research projects
CREATE TABLE IF NOT EXISTS projects (
    project_id     TEXT PRIMARY KEY,  -- CORDIS project id
    acronym        TEXT,
    title          TEXT,
    programme      TEXT,              -- H2020 or HORIZON
    start_date     TEXT,
    end_date       TEXT,
    funding_scheme TEXT,
    topics         TEXT,
    objective      TEXT,
    is_ai          INTEGER DEFAULT 0, -- 1 = research topics mention AI / ML (see AI_KEYWORDS)
    is_eic_accelerator INTEGER DEFAULT 0,
    signature_date TEXT               -- when the EU grant was signed (our as_of for its facts)
);

-- Who took part in which project, and how much EU money they received
CREATE TABLE IF NOT EXISTS participations (
    project_id      TEXT,
    org_id          TEXT,
    role            TEXT,             -- coordinator / participant / ...
    ec_contribution REAL,             -- EUR
    PRIMARY KEY (project_id, org_id)
);

-- The seed list: DACH startup-like companies and the flags that put them there
CREATE TABLE IF NOT EXISTS candidates (
    org_id              TEXT PRIMARY KEY,
    university_linked   INTEGER,      -- worked with a same-country university
    recent              INTEGER,      -- has a project starting 2021 or later
    ai_tagged           INTEGER,      -- has at least one AI-tagged project
    eic_accelerator     INTEGER,      -- has an EIC Accelerator grant
    n_projects          INTEGER,
    total_ec_contribution REAL
);

-- Every fact we can show or cite, with its source
CREATE TABLE IF NOT EXISTS evidence (
    evidence_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    org_id       TEXT NOT NULL,
    claim_type   TEXT NOT NULL,       -- eu_grant, eic_accelerator, university_partner, ...
    value        TEXT NOT NULL,       -- the fact, in one plain sentence
    source_name  TEXT NOT NULL,       -- e.g. "CORDIS"
    source_url   TEXT NOT NULL,
    retrieved_at TEXT NOT NULL,       -- date we fetched the source
    excerpt      TEXT,                -- short supporting text, if any
    source_type  TEXT,                -- e.g. cordis_project
    source_tier  INTEGER,             -- 1 official records ... 5 LLM-extracted (docs/backtest-and-quality-plan.md)
    as_of        TEXT                 -- date the fact first became public (backtests may only use as_of < cutoff)
);
CREATE INDEX IF NOT EXISTS idx_evidence_org ON evidence(org_id);
CREATE INDEX IF NOT EXISTS idx_part_org ON participations(org_id);

-- Company web pages we fetched (homepage + one "about" page), as plain text
CREATE TABLE IF NOT EXISTS pages (
    org_id     TEXT NOT NULL,
    kind       TEXT NOT NULL,         -- home / about
    url        TEXT NOT NULL,         -- final URL after redirects
    status     TEXT NOT NULL,         -- ok / robots_disallowed / http_404 / error: ...
    fetched_at TEXT NOT NULL,
    title      TEXT,
    text       TEXT,                  -- visible text, trimmed
    PRIMARY KEY (org_id, kind)
);

-- Websites we found ourselves (CORDIS often has none). Kept apart from CORDIS data, which is rebuilt.
CREATE TABLE IF NOT EXISTS websites (
    org_id   TEXT PRIMARY KEY,
    url      TEXT NOT NULL,
    method   TEXT NOT NULL,           -- guess / search
    matched  TEXT,                    -- why we accepted it (e.g. the name found on the page)
    found_at TEXT NOT NULL
);

-- AI startup check results (paid API calls: kept when CORDIS data is rebuilt)
CREATE TABLE IF NOT EXISTS startup_checks (
    org_id        TEXT NOT NULL,
    model         TEXT NOT NULL,
    checked_at    TEXT NOT NULL,
    is_startup    TEXT,               -- yes / no / unclear
    ai_core       TEXT,               -- yes / no / unclear
    one_line      TEXT,               -- what the company does
    result_json   TEXT,               -- full answer incl. reasons and our validation marks
    input_tokens  INTEGER,
    output_tokens INTEGER,
    cost_usd      REAL,
    PRIMARY KEY (org_id, model)
);

-- When two sources disagree about a company, every value is kept and the conflict flagged
CREATE TABLE IF NOT EXISTS conflicts (
    org_id       TEXT NOT NULL,
    field        TEXT NOT NULL,       -- name / country / city / website ...
    chosen       TEXT,                -- the value we display (highest tier; then most frequent)
    alternatives TEXT NOT NULL,       -- JSON list of every value seen, with counts and sources
    detected_at  TEXT NOT NULL,
    PRIMARY KEY (org_id, field)
);

-- Short plain-English one-liners for the app's list (D41): an AI rewording of the verified description.
-- based_on keeps the description it was made from; if that changes, the app ignores the old one-liner.
CREATE TABLE IF NOT EXISTS taglines (
    org_id        TEXT PRIMARY KEY,
    tagline       TEXT NOT NULL,
    based_on      TEXT NOT NULL,
    model         TEXT NOT NULL,
    made_at       TEXT NOT NULL,
    input_tokens  INTEGER,
    output_tokens INTEGER,
    cost_usd      REAL
);

-- Website checks (D47): does the site show the company's city, and is it the same company as the EU record?
CREATE TABLE IF NOT EXISTS site_location (
    org_id TEXT PRIMARY KEY, url TEXT NOT NULL, status TEXT NOT NULL, matched TEXT, checked_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS site_identity (
    org_id TEXT PRIMARY KEY, url TEXT NOT NULL, verdict TEXT NOT NULL, reason TEXT, quote TEXT,
    quote_ok INTEGER, model TEXT, cost_usd REAL, checked_at TEXT NOT NULL);
-- Latest equity round per shortlisted company (D50): shown only when its quote was verified on the source page.
CREATE TABLE IF NOT EXISTS funding (
    org_id TEXT PRIMARY KEY, round TEXT, amount TEXT, date TEXT, investors TEXT, source_url TEXT, quote TEXT,
    verified INTEGER NOT NULL, cost_usd REAL, checked_at TEXT NOT NULL);
-- Sector tags (D51) from a fixed list, made from the verified description (based_on).
CREATE TABLE IF NOT EXISTS sectors (
    org_id TEXT PRIMARY KEY, sectors TEXT NOT NULL, based_on TEXT NOT NULL, model TEXT, cost_usd REAL,
    tagged_at TEXT NOT NULL);
-- Web addresses proven to belong to someone else: never used again for that company.
CREATE TABLE IF NOT EXISTS site_rejected (
    org_id TEXT NOT NULL, url TEXT NOT NULL, reason TEXT NOT NULL, rejected_at TEXT NOT NULL,
    PRIMARY KEY (org_id, url));

-- Records that failed a check. They never reach rankings, memos or the app.
CREATE TABLE IF NOT EXISTS quarantine (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    source_table   TEXT NOT NULL,     -- where the record came from, e.g. startup_checks
    record_key     TEXT NOT NULL,     -- e.g. the company id
    reason         TEXT NOT NULL,     -- why it failed
    payload        TEXT,              -- the rejected record as JSON, for review
    quarantined_at TEXT NOT NULL
);
"""

CORDIS_TABLES = ("organisations", "projects", "participations", "candidates")

# Columns added after the first version. Older database files get them on connect (no data is lost).
MIGRATIONS = {
    "projects": [("signature_date", "TEXT")],
    "evidence": [("source_type", "TEXT"), ("source_tier", "INTEGER"), ("as_of", "TEXT")],
}

# Source tiers (docs/backtest-and-quality-plan.md §2.2)
TIER_OFFICIAL, TIER_COMPANY, TIER_PRESS, TIER_AGGREGATOR, TIER_LLM = 1, 2, 3, 4, 5


def _migrate(conn: sqlite3.Connection) -> None:
    for table, columns in MIGRATIONS.items():
        existing = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
        for name, sqltype in columns:
            if name not in existing:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {sqltype}")
    conn.commit()


def connect(path: Path | str = DEFAULT_DB) -> sqlite3.Connection:
    """Open the database (creating the file and tables if needed, and upgrading older files)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    _migrate(conn)
    return conn
