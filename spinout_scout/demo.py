"""Slim, shareable copy of the database for the public demo (D56).

    .venv\\Scripts\\python.exe -m spinout_scout.demo      # free; writes demo/scoured_demo.db

The working database (data/spinout_scout.db, ~40 MB, git-ignored) holds things a public demo must not
republish: full copies of company web pages, quarantined records, raw register descriptions and token
counts. The demo copy keeps only what the app shows:
- the company list, its EU records (CORDIS, CC BY 4.0) and the university register facts;
- the latest verified AI answer per company (short quotes for citation, never whole pages);
- one-liners, sectors and funding rounds;
- each company's display name, worked out here from its website once, so no page text has to ship;
- no person names: quotes about people are dropped (their source link stays), names in text become "[name]".
The app opens this file automatically when the working database isn't there (e.g. on Streamlit Cloud)
and then runs in public mode (no "Label data" page).
"""
import json
import re
import sqlite3

from spinout_scout.db import DEFAULT_DB, DEMO_DB
from spinout_scout.present import brand_name, full_name

# Person names (GDPR, company-level data only): web quotes kept as citation proof sometimes name founders or
# staff. The public copy replaces them with "[name]". Two patterns: a title before a name ("Dr. Jane Roe",
# "Prof. Roe") and a role word before names ("CEO Jane Roe", "founded by Jane Roe and John Doe").
_W = r"[A-ZÄÖÜÉÈÀ][\w'’\-]+"
_NAME = rf"{_W}(?:\s+(?:von|van|de|der|di|du|zu)?\s*{_W}){{0,2}}"
_TITLED = re.compile(rf"\b(?:Dr|Prof|Mag|Dipl\.-Ing|Ing)\.\s*(?:(?:Dr|Prof|rer\. nat|med)\.\s*)*{_NAME}")
_ROLE = re.compile(rf"\b(?:CEO|CTO|COO|CFO|CSO|[Cc]o-?[Ff]ounders?|[Ff]ounders?|[Ff]ounded by|[Mm]anaging [Dd]irector|"
                   rf"Geschäftsführer(?:in)?|[Gg]egründet von)[\s:,&]+(?:and |und )?{_NAME}"
                   rf"(?:(?:\s*,\s*|\s+(?:and|und|&)\s+){_NAME})*")


def redact(text: str) -> str:
    """Replace person names in a quote or statement with [name]; keeps the role words."""
    if not text:
        return text
    text = _TITLED.sub("[name]", text)

    def keep_role(m: re.Match) -> str:
        role = re.match(r"\b(?:CEO|CTO|COO|CFO|CSO|[Cc]o-?[Ff]ounders?|[Ff]ounders?|[Ff]ounded by|[Mm]anaging "
                        r"[Dd]irector|Geschäftsführer(?:in)?|[Gg]egründet von)", m.group(0)).group(0)
        return f"{role} [name]"
    return _ROLE.sub(keep_role, text)


# a quote that talks about people is dropped from the public copy (its source link stays as the proof):
# name patterns alone miss phrasings like "founded in 2017 by A, B" or "Gründungsmitgliedern: A, B"
PEOPLE_WORDS = re.compile(r"found|gr[üu]nd|\bCEO|\bCTO|\bCOO|\bCFO|team|professor|\bProf\.|\bDr\.|director|"
                          r"geschäftsführ|brothers|br[üu]der|joined|verantwortet|scientist|engineer|partner|"
                          r"\bby [A-Z]|\bvon [A-Z]|\bwith [A-Z]", re.I)


def public_quote(quote: str) -> str:
    return "" if quote and PEOPLE_WORDS.search(quote) else redact(quote)


def redact_answer(res: dict) -> dict:
    for key in ("startup_reasons", "ai_reasons"):
        for x in res.get(key, []):
            x["text"], x["quote"] = redact(x.get("text", "")), public_quote(x.get("quote", ""))
    if res.get("what_they_do"):
        res["what_they_do"]["text"] = redact(res["what_they_do"].get("text", ""))
        res["what_they_do"]["quote"] = public_quote(res["what_they_do"].get("quote", ""))
    for key in ("founded_quote", "spinout_quote"):
        res[key] = public_quote(res.get(key, ""))
    res["spinout_of"] = redact(res.get("spinout_of", ""))
    return res


# only the companies the app lists: the seed list (university link, recent, AI-tagged)
IDS = "SELECT org_id FROM src.candidates WHERE university_linked AND recent AND ai_tagged"
TABLES = {  # table -> SELECT that fills it (from the working database, attached as 'src')
    "candidates": f"SELECT * FROM src.candidates WHERE org_id IN ({IDS})",
    "organisations": f"SELECT * FROM src.organisations WHERE org_id IN ({IDS})",
    "evidence": f"SELECT * FROM src.evidence WHERE org_id IN ({IDS})",
    "participations": f"SELECT * FROM src.participations WHERE org_id IN ({IDS})",
    "projects": f"""SELECT project_id, acronym, title, programme, start_date, end_date, funding_scheme, is_ai,
                           is_eic_accelerator, signature_date FROM src.projects
                    WHERE project_id IN (SELECT project_id FROM src.participations WHERE org_id IN ({IDS}))""",
    "startup_checks": f"""SELECT org_id, model, checked_at, is_startup, ai_core, one_line, result_json
                          FROM src.startup_checks sc WHERE org_id IN ({IDS}) AND checked_at =
                          (SELECT MAX(checked_at) FROM src.startup_checks s2 WHERE s2.org_id = sc.org_id)""",
    "taglines": f"SELECT org_id, tagline, based_on FROM src.taglines WHERE org_id IN ({IDS})",
    "sectors": f"SELECT org_id, sectors FROM src.sectors WHERE org_id IN ({IDS})",
    "funding": f"""SELECT org_id, round, amount, date, investors, source_url, quote, verified, checked_at
                   FROM src.funding WHERE org_id IN ({IDS})""",
    # the app's query mentions pages; ship the table empty (no copied website text)
    "pages": "SELECT * FROM src.pages WHERE 0",
}


def names(conn) -> list[tuple[str, str, str]]:
    """(org_id, display_name, short_name), computed exactly as the app does with the full page text."""
    rows = conn.execute(f"""
        SELECT o.org_id, o.name, sc.one_line,
               (SELECT GROUP_CONCAT(COALESCE(p.title, '') || ' ' || substr(COALESCE(p.text, ''), 1, 600), ' ')
                  FROM src.pages p WHERE p.org_id = o.org_id) AS own_text
        FROM src.candidates c JOIN src.organisations o USING (org_id)
        LEFT JOIN src.startup_checks sc ON sc.org_id = o.org_id AND sc.checked_at =
             (SELECT MAX(checked_at) FROM src.startup_checks s2 WHERE s2.org_id = o.org_id)
        WHERE c.org_id IN ({IDS})""").fetchall()
    return [(org, full_name(n, line, own), brand_name(n, line, own)) for org, n, line, own in rows]


def build(src=DEFAULT_DB, out=DEMO_DB) -> dict[str, int]:
    out.parent.mkdir(exist_ok=True)
    out.unlink(missing_ok=True)
    conn = sqlite3.connect(out)
    conn.execute("ATTACH DATABASE ? AS src", (str(src),))
    counts = {}
    for table, select in TABLES.items():
        conn.execute(f"CREATE TABLE {table} AS {select}")
        counts[table] = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    rows = conn.execute("SELECT rowid, result_json FROM startup_checks").fetchall()
    conn.executemany("UPDATE startup_checks SET result_json = ? WHERE rowid = ?",
                     [(json.dumps(redact_answer(json.loads(r)), ensure_ascii=False), rid) for rid, r in rows])
    conn.executemany("UPDATE funding SET quote = ? WHERE rowid = ?",
                     [(public_quote(q), rid) for rid, q in conn.execute("SELECT rowid, quote FROM funding").fetchall()])
    # D65: one number the website needs that the slim copy can't count itself (all DACH companies in EU research)
    conn.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)")
    conn.execute("INSERT INTO meta SELECT 'eu_companies', COUNT(*) FROM src.candidates WHERE org_id NOT LIKE '%:%'")
    conn.execute("CREATE TABLE names (org_id TEXT PRIMARY KEY, display_name TEXT, short_name TEXT)")
    conn.executemany("INSERT INTO names VALUES (?, ?, ?)", names(conn))
    for table, col in (("organisations", "org_id"), ("evidence", "org_id"), ("participations", "org_id"),
                       ("startup_checks", "org_id"), ("projects", "project_id")):
        conn.execute(f"CREATE INDEX ix_{table} ON {table} ({col})")
    conn.commit()
    conn.execute("DETACH DATABASE src")
    conn.execute("VACUUM")
    conn.close()
    return counts


def main() -> None:
    counts = build()
    size = DEMO_DB.stat().st_size / 1e6
    print(f"Wrote {DEMO_DB} ({size:.1f} MB): " + ", ".join(f"{t} {n:,}" for t, n in counts.items()))


if __name__ == "__main__":
    main()
