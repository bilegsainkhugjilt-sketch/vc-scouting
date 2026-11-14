"""SQLite database: schema and connection helper.

Everything the app knows lives in one file, data/spinout_scout.db. The key idea is the
`evidence` table: every fact we show about a company is a row there, with the URL it
came from and the date we retrieved it. The AI steps later may only cite these rows.
"""
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "data" / "spinout_scout.db"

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
    is_eic_accelerator INTEGER DEFAULT 0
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
    retrieved_at TEXT NOT NULL,       -- date the source file was published / fetched
    excerpt      TEXT                 -- short supporting text, if any
);
CREATE INDEX IF NOT EXISTS idx_evidence_org ON evidence(org_id);
CREATE INDEX IF NOT EXISTS idx_part_org ON participations(org_id);
"""


def connect(path: Path | str = DEFAULT_DB) -> sqlite3.Connection:
    """Open the database (creating the file and tables if needed)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn
