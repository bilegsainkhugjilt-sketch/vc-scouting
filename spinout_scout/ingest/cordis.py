"""Load the CORDIS bulk CSV files into SQLite and build the seed list.

Run from the project folder:
    .venv\\Scripts\\python.exe -m spinout_scout.ingest.cordis

What it does, in order:
1. Finds every EU project with at least one startup-like company from DE/AT/CH
   (SME flag = true, activity type PRC = private for-profit).
2. Stores those projects, everyone who took part in them (so we can see university
   partners) and their research topics.
3. Builds the `candidates` table: one row per DACH startup-like company, with flags.
4. Writes `evidence` rows: one plain-sentence fact per grant, EIC win and university
   partner, each with a link to the CORDIS project page.

Source: CORDIS, (c) European Union, CC BY 4.0. Files: data/raw/cordis/{horizon,h2020}/
"""
import argparse
import csv
import datetime as dt
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from spinout_scout.db import CORDIS_TABLES, DEFAULT_DB, ROOT, TIER_OFFICIAL, connect
from spinout_scout.quality.report import enforce

csv.field_size_limit(10**9)

DACH = {"DE", "AT", "CH"}
PROGRAMMES = {"horizon": "HORIZON", "h2020": "H2020"}
# A project counts as "AI" if any of its EuroSciVoc research topics contains one of these.
AI_KEYWORDS = ["artificial intelligence", "machine learning", "neural network", "computer vision",
               "natural language processing", "deep learning", "data science"]
PROJECT_URL = "https://cordis.europa.eu/project/id/{}"
ROLE_LABELS = {"coordinator": "Coordinator", "participant": "Participant",
               "associatedPartner": "Associated partner", "thirdParty": "Third party",
               "internationalPartner": "International partner", "partner": "Partner"}


def parse_eur(text: str) -> float | None:
    """CORDIS writes amounts with a decimal comma: '2073781,25' -> 2073781.25."""
    text = (text or "").strip()
    if not text:
        return None
    try:
        return float(text.replace(",", "."))
    except ValueError:
        return None


def is_startup_like(row: dict) -> bool:
    return row["country"] in DACH and row["SME"] == "true" and row["activityType"] == "PRC"


def read_rows(path: Path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f, delimiter=";")


def load(conn, cordis_dir: Path) -> None:
    # Pass 1: which projects involve a DACH startup-like company?
    relevant = set()
    for folder in PROGRAMMES:
        for r in read_rows(cordis_dir / folder / "organization.csv"):
            if is_startup_like(r):
                relevant.add(r["projectID"])

    # Pass 2: everyone who took part in those projects. The same organisation appears once per project,
    # and its details can differ between rows (spelling, city, website): we keep every variant.
    variants = defaultdict(lambda: defaultdict(Counter))  # org_id -> field -> value -> count
    for folder in PROGRAMMES:
        for r in read_rows(cordis_dir / folder / "organization.csv"):
            if r["projectID"] not in relevant:
                continue
            for field, col in (("name", "name"), ("country", "country"), ("city", "city"),
                               ("website", "organizationURL")):
                if (r[col] or "").strip():
                    variants[r["organisationID"]][field][r[col].strip()] += 1
            conn.execute(
                "INSERT OR IGNORE INTO organisations VALUES (?,?,?,?,?,?,?,?)",
                (r["organisationID"], r["name"], r["shortName"], r["country"], r["city"],
                 r["organizationURL"], 1 if r["SME"] == "true" else 0, r["activityType"]))
            conn.execute(
                """INSERT INTO participations VALUES (?,?,?,?)
                   ON CONFLICT(project_id, org_id) DO UPDATE SET
                   ec_contribution = COALESCE(ec_contribution, 0) + COALESCE(excluded.ec_contribution, 0)""",
                (r["projectID"], r["organisationID"], r["role"], parse_eur(r["ecContribution"])))

    # Projects and their topics
    for folder, programme in PROGRAMMES.items():
        for r in read_rows(cordis_dir / folder / "project.csv"):
            if r["id"] not in relevant:
                continue
            codes = (r["topics"] + " " + r["masterCall"]).upper()
            eic_acc = 1 if "EIC" in codes and "ACCELERATOR" in codes else 0
            conn.execute(
                "INSERT OR IGNORE INTO projects (project_id, acronym, title, programme, start_date, end_date, "
                "funding_scheme, topics, objective, is_ai, is_eic_accelerator, signature_date) "
                "VALUES (?,?,?,?,?,?,?,?,?,0,?,?)",
                (r["id"], r["acronym"], r["title"], programme, r["startDate"], r["endDate"],
                 r["fundingScheme"], r["topics"], r["objective"], eic_acc, r.get("ecSignatureDate") or None))
        for r in read_rows(cordis_dir / folder / "euroSciVoc.csv"):
            if r["projectID"] in relevant:
                path = r["euroSciVocPath"].lower()
                if any(k in path for k in AI_KEYWORDS):
                    conn.execute("UPDATE projects SET is_ai = 1 WHERE project_id = ?", (r["projectID"],))
    record_conflicts(conn, variants)
    conn.commit()


def _same(field: str, value: str) -> str:
    """Normalise a value so trivial differences (case, spaces, 'https://www.') don't count as conflicts."""
    v = " ".join(value.lower().split())
    if field == "website":
        v = re.sub(r"^https?://(www\.)?", "", v).rstrip("/")
    return v


def record_conflicts(conn, variants) -> None:
    """Show the most frequent value per field; log every real disagreement in `conflicts` (never overwrite silently)."""
    conn.execute("DELETE FROM conflicts WHERE field IN ('name', 'country', 'city', 'website')")
    now = dt.datetime.now().isoformat(timespec="seconds")
    for org_id, fields in variants.items():
        for field, counter in fields.items():
            chosen = counter.most_common(1)[0][0]
            conn.execute(f"UPDATE organisations SET {field} = ? WHERE org_id = ?", (chosen, org_id))
            if len({_same(field, v) for v in counter}) > 1:
                alternatives = [{"value": v, "rows": n, "source": "CORDIS", "tier": 1} for v, n in counter.most_common()]
                conn.execute("INSERT OR REPLACE INTO conflicts VALUES (?,?,?,?,?)",
                             (org_id, field, chosen, json.dumps(alternatives, ensure_ascii=False), now))


def build_candidates(conn) -> None:
    """One row per DACH startup-like company, with the flags used by the seed list."""
    conn.execute("DELETE FROM candidates")
    conn.execute(f"""
        INSERT INTO candidates
        SELECT o.org_id,
               MAX(EXISTS (SELECT 1 FROM participations p2 JOIN organisations u ON u.org_id = p2.org_id
                           WHERE p2.project_id = p.project_id AND u.activity_type = 'HES'
                             AND u.country = o.country)),
               MAX(pr.start_date >= '2021'),
               MAX(pr.is_ai),
               MAX(pr.is_eic_accelerator),
               COUNT(DISTINCT p.project_id),
               SUM(COALESCE(p.ec_contribution, 0))
        FROM organisations o
        JOIN participations p ON p.org_id = o.org_id
        JOIN projects pr ON pr.project_id = p.project_id
        WHERE o.country IN ({",".join("'" + c + "'" for c in sorted(DACH))})
          AND o.is_sme = 1 AND o.activity_type = 'PRC'
        GROUP BY o.org_id
    """)
    conn.commit()


def build_evidence(conn, retrieved_at: str) -> None:
    """Turn database facts into cited, plain-sentence evidence rows."""
    conn.execute("DELETE FROM evidence WHERE source_name = 'CORDIS'")
    # Every fact: tier 1 (official EU record), as_of = the date the grant was signed (else its start date):
    # the earliest date the fact could have been known. Backtests may only use facts with as_of < cutoff.
    add = ("INSERT INTO evidence (org_id, claim_type, value, source_name, source_url, retrieved_at, excerpt, "
           "source_type, source_tier, as_of) VALUES (?,?,?,?,?,?,?,'cordis_project',?,?)")
    grants = conn.execute("""
        SELECT c.org_id, pr.project_id, pr.acronym, pr.title, pr.programme, pr.start_date, pr.end_date,
               pr.is_eic_accelerator, pr.objective, p.role, p.ec_contribution,
               COALESCE(pr.signature_date, pr.start_date) AS as_of
        FROM candidates c
        JOIN participations p ON p.org_id = c.org_id
        JOIN projects pr ON pr.project_id = p.project_id
    """).fetchall()
    for g in grants:
        url = PROJECT_URL.format(g["project_id"])
        money = f", EU contribution EUR {g['ec_contribution']:,.0f}" if g["ec_contribution"] else ""
        years = f"{(g['start_date'] or '')[:4]}–{(g['end_date'] or '')[:4]}"
        conn.execute(add, (g["org_id"], "eu_grant",
                           f"{ROLE_LABELS.get(g['role'], g['role'])} in EU project {g['acronym']} ({g['programme']}, {years}){money}.",
                           "CORDIS", url, retrieved_at, (g["title"] or "")[:300], TIER_OFFICIAL, g["as_of"]))
        if g["is_eic_accelerator"]:
            conn.execute(add, (g["org_id"], "eic_accelerator",
                               f"Received EIC Accelerator funding for {g['acronym']} ({years}).",
                               "CORDIS", url, retrieved_at, (g["objective"] or "")[:300], TIER_OFFICIAL,
                               g["as_of"]))

    # University partners: one row per (company, university), citing the EARLIEST shared project
    # (SQLite returns the other columns from the row where MIN() is reached).
    partners = conn.execute("""
        SELECT c.org_id, u.name AS uni, p.project_id, MIN(COALESCE(pr.signature_date, pr.start_date)) AS as_of
        FROM candidates c
        JOIN organisations o ON o.org_id = c.org_id
        JOIN participations p ON p.org_id = c.org_id
        JOIN projects pr ON pr.project_id = p.project_id
        JOIN participations pu ON pu.project_id = p.project_id
        JOIN organisations u ON u.org_id = pu.org_id
        WHERE u.activity_type = 'HES' AND u.country = o.country
        GROUP BY c.org_id, u.org_id
    """).fetchall()
    for r in partners:
        conn.execute(add, (r["org_id"], "university_partner",
                           f"Worked with {r['uni']} on an EU research project.",
                           "CORDIS", PROJECT_URL.format(r["project_id"]), retrieved_at, None, TIER_OFFICIAL,
                           r["as_of"]))
    conn.commit()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cordis-dir", type=Path, default=ROOT / "data" / "raw" / "cordis")
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    args = ap.parse_args()

    zip_file = args.cordis_dir / "horizon.zip"
    retrieved_at = (dt.date.fromtimestamp(zip_file.stat().st_mtime).isoformat()
                    if zip_file.exists() else dt.date.today().isoformat())

    conn = connect(args.db)
    # Rebuild the CORDIS part from the raw files (reproducible), but keep fetched web pages and
    # paid startup-check results, which live in other tables.
    for table in CORDIS_TABLES:
        conn.execute(f"DELETE FROM {table}")
    conn.commit()
    load(conn, args.cordis_dir)
    build_candidates(conn)
    build_evidence(conn, retrieved_at)
    # D53: put the university spin-offs back (they live in outside_companies, which a rebuild keeps)
    if conn.execute("SELECT name FROM sqlite_master WHERE name = 'outside_companies'").fetchone():
        from spinout_scout.ingest.universities import sync
        for source in ("epfl", "tuwien"):
            sync(conn, source)

    q = lambda sql: conn.execute(sql).fetchone()[0]  # noqa: E731
    print(f"Database written to {args.db}")
    print(f"  projects: {q('SELECT COUNT(*) FROM projects')}, organisations: {q('SELECT COUNT(*) FROM organisations')}")
    print(f"  DACH startup-like companies: {q('SELECT COUNT(*) FROM candidates')}")
    print(f"  seed list (university-linked + recent): "
          f"{q('SELECT COUNT(*) FROM candidates WHERE university_linked AND recent')}")
    print(f"  ...of which AI-tagged: "
          f"{q('SELECT COUNT(*) FROM candidates WHERE university_linked AND recent AND ai_tagged')}")
    print(f"  evidence rows: {q('SELECT COUNT(*) FROM evidence')}")
    enforce(conn, "CORDIS load")  # stops with exit code 1 if a quality threshold fails


if __name__ == "__main__":
    main()
