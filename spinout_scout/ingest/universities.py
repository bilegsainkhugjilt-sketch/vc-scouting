"""Second source of companies (D53): university spin-off lists, starting with EPFL's Startup Compass.

    .venv\\Scripts\\python.exe -m spinout_scout.ingest.universities          # free; re-run after a CORDIS rebuild

Why: EU research grants (CORDIS) miss AI startups that never applied for one, such as fintech, edtech or
consumer AI spin-offs. Universities publish their own spin-off registers; EPFL's lists ~660 companies with
founding year, status, website, sector and lab. That's still "research-backed", the tool's niche.

What it does (company-level data only; descriptions are kept as input for checks, not republished):
1. Reads EPFL's public directory (robots.txt allows it) into `outside_companies` (kept across CORDIS rebuilds).
2. Keeps the relevant ones: founded YOUNG_FROM or later, still incorporated (not stopped, liquidated or
   acquired), based in Switzerland, with a website, and AI in their sectors, keywords or description.
3. Matches them against companies we already have (same name or same website): a match gets an extra cited
   fact ("listed as an EPFL spin-off, founded 2018") instead of a duplicate.
4. New ones join the company list (org_id "epfl:<id>") with that same fact as their first source (tier 2:
   the university's own register). The usual pipeline then reads their websites and checks them.
"""
import datetime as dt
import json
import re

import httpx

from spinout_scout.check.age import YOUNG_FROM
from spinout_scout.db import DEFAULT_DB, TIER_COMPANY, connect
from spinout_scout.enrich.find_website import core_tokens
from spinout_scout.enrich.website import USER_AGENT, robots_for
from spinout_scout.quality.report import enforce

EPFL_PAGE = "https://www.epfl.ch/innovation/startup/discover-our-startups/"
EPFL_APP = "https://vpi-startup-compass.pages.dev/startup-list/"
SOURCE_NAME = "EPFL Startup Compass"
AI_WORDS = re.compile(r"\b(ai|artificial intelligence|machine learning|deep learning|neural networks?|"
                      r"computer vision|natural language processing|nlp|large language models?|llms?)\b", re.I)
KEEP_STATUS = {"Incorporated"}
CH = {"Switzerland", "Unknown", None, ""}

CREATE = """CREATE TABLE IF NOT EXISTS outside_companies (
    source TEXT NOT NULL, ext_id TEXT NOT NULL, name TEXT NOT NULL, year INTEGER, status TEXT, city TEXT,
    country TEXT, website TEXT, sectors TEXT, keywords TEXT, description TEXT, lab TEXT, source_url TEXT,
    retrieved_at TEXT NOT NULL, matched_org_id TEXT, PRIMARY KEY (source, ext_id))"""


def fetch_epfl() -> list[dict]:
    """The directory app ships its data as JSON inside its script bundle; read that, politely."""
    with httpx.Client(headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=30) as c:
        if not robots_for(c, EPFL_APP).can_fetch(USER_AGENT, EPFL_APP):
            raise SystemExit("robots.txt no longer allows reading the EPFL directory: stopping.")
        html = c.get(EPFL_APP).text
        bundle = re.search(r'component-url="([^"]+AgGrid[^"]+\.js)"', html)
        if not bundle:
            raise SystemExit("The EPFL directory changed its layout: the reader needs an update.")
        code = c.get("https://vpi-startup-compass.pages.dev" + bundle.group(1)).text
    start = code.find('[{"Id":')
    rows, _ = json.JSONDecoder().raw_decode(code[start:])
    return rows


def is_relevant(r: dict) -> bool:
    text = " ".join(str(r.get(k) or "") for k in ("Sectors", "Advanced keywords", "Technology Sectors", "Description"))
    return ((r.get("Year") or 0) >= YOUNG_FROM and r.get("Status") in KEEP_STATUS and r.get("Country") in CH
            and bool((r.get("Website") or "").strip()) and bool(AI_WORDS.search(text)))


def host(url: str) -> str:
    return re.sub(r"^https?://(www\.)?", "", (url or "").lower()).split("/")[0]


def match_existing(conn, name: str, website: str) -> str | None:
    """org_id of a company we already have with the same core name or the same website host."""
    key = "".join(core_tokens(name))
    site = host(website)
    for r in conn.execute("SELECT org_id, name, website FROM organisations WHERE org_id NOT LIKE 'epfl:%'"):
        if key and len(key) >= 4 and "".join(core_tokens(r["name"])) == key:
            return r["org_id"]
        if site and host(r["website"]) == site:
            return r["org_id"]
    found = conn.execute("SELECT org_id FROM websites WHERE url LIKE ?", (f"%{site}%",)).fetchone() if site else None
    return found["org_id"] if found else None


def fact(r: dict) -> str:
    lab = f", lab {r['Laboratory']}" if r.get("Laboratory") not in (None, "", "n/a") else ""
    return f"Listed by EPFL as an EPFL spin-off, founded in {r['Year']}{lab} (status: {r['Status'].lower()})."


def sync(conn) -> tuple[int, int, int]:
    """Copy the relevant outside companies into the company list (idempotent). Returns (kept, new, matched)."""
    kept = conn.execute("SELECT * FROM outside_companies WHERE source = 'epfl'").fetchall()
    conn.execute("DELETE FROM evidence WHERE source_name = ?", (SOURCE_NAME,))
    new = matched = 0
    for r in kept:
        text = fact({"Year": r["year"], "Laboratory": r["lab"], "Status": r["status"]})
        org = r["matched_org_id"] or f"epfl:{r['ext_id']}"
        if not r["matched_org_id"]:
            new += 1
            conn.execute("INSERT OR REPLACE INTO organisations VALUES (?, ?, NULL, 'CH', ?, ?, 1, 'PRC')",
                         (org, r["name"], r["city"] if r["city"] not in (None, "Unknown") else "", r["website"]))
            conn.execute("INSERT OR REPLACE INTO candidates VALUES (?, 1, 1, 1, 0, 0, 0)", (org,))
        else:
            matched += 1
            # already in our EU data, maybe outside the list the tool shows (e.g. its EU projects weren't tagged
            # AI): EPFL's register says it's a recent AI spin-off, so it belongs in the list too
            conn.execute("INSERT OR IGNORE INTO candidates VALUES (?, 1, 1, 1, 0, 0, 0)", (org,))
            conn.execute("UPDATE candidates SET university_linked = 1, recent = 1, ai_tagged = 1 WHERE org_id = ?", (org,))
        conn.execute("""INSERT INTO evidence (org_id, claim_type, value, source_name, source_url, retrieved_at,
                        excerpt, source_type, source_tier, as_of) VALUES (?, 'university_spinoff', ?, ?, ?, ?, ?,
                        'university_register', ?, ?)""",
                     (org, text, SOURCE_NAME, EPFL_PAGE, r["retrieved_at"], f"Founded {r['year']}", TIER_COMPANY,
                      r["retrieved_at"]))
    conn.commit()
    return len(kept), new, matched


def main() -> None:
    conn = connect(DEFAULT_DB)
    conn.execute(CREATE)
    rows = fetch_epfl()
    now = dt.date.today().isoformat()
    keep = [r for r in rows if is_relevant(r)]
    conn.execute("DELETE FROM outside_companies WHERE source = 'epfl'")
    for r in keep:
        conn.execute("INSERT INTO outside_companies VALUES ('epfl', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                     (str(r["Id"]), r["Name"].strip(), r["Year"], r["Status"], r.get("City"), r.get("Country"),
                      r["Website"].strip(), r.get("Technology Sectors") or r.get("Sectors"),
                      r.get("Advanced keywords"), r.get("Description"), r.get("Laboratory"), EPFL_PAGE, now,
                      match_existing(conn, r["Name"], r["Website"])))
    kept, new, matched = sync(conn)
    print(f"EPFL directory: {len(rows)} startups; {kept} relevant (founded {YOUNG_FROM}+, incorporated, Swiss, "
          f"website, AI): {new} new to the tool, {matched} already in it (they gain the EPFL fact).")
    enforce(conn, "university spin-off import")


if __name__ == "__main__":
    main()
