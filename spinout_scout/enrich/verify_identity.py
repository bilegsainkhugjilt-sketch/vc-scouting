"""Identity check (D47): is this website really the company in the EU record? Only for sites whose city check
failed (verify_location.py), because "no city on the page" alone is too noisy to throw a site away.

    .venv\\Scripts\\python.exe -m spinout_scout.enrich.verify_identity --dry-run   # free: exact token count
    .venv\\Scripts\\python.exe -m spinout_scout.enrich.verify_identity --run       # PAID

The blind test (D46) showed what wrong sites look like: a same-named company in a different business
(metal coating instead of supercomputing, a US agency instead of a Stuttgart software firm). Claude compares
the EU record (name, city, project titles) with the site's own text and answers same / different / unsure,
quoting the site. Code checks the quote is really on the page. A site is rejected only if BOTH the city check
and this check fail.
"""
import argparse
import datetime as dt
import json
from concurrent.futures import ThreadPoolExecutor

import anthropic
from dotenv import load_dotenv

from spinout_scout.check.startup import PRICES, cost_usd, quote_found
from spinout_scout.db import DEFAULT_DB, ROOT, connect
from spinout_scout.present import COUNTRY_NAMES, pretty_name

MODEL = "claude-opus-5-5"
PAGE_CHARS = 2500

SYSTEM_PROMPT = """You check whether a website belongs to the company described in a record (EU research projects
and/or a university's spin-off register).

Compare the record (company name, city, country, and the EU research projects it took part in) with what the
website says about itself. Same-named companies exist: a website that matches the name but describes a clearly
different business, location or field than the EU projects is a DIFFERENT company. A website can also have moved
on (renamed, acquired) and still be the same company.

Answer:
- "same": the website is this company (name fits AND business/field or location fits)
- "different": the website is another organisation (different business, field or place), or a parked / personal page
- "unsure": the website gives too little to tell

Give one short reason, and a short quote (max 20 words) copied exactly from the website text that shows what
the site's business is. Use only the texts given."""

SCHEMA = {"type": "object", "additionalProperties": False, "required": ["verdict", "reason", "quote"],
          "properties": {"verdict": {"type": "string", "enum": ["same", "different", "unsure"]},
                         "reason": {"type": "string"}, "quote": {"type": "string"}}}

CREATE = """CREATE TABLE IF NOT EXISTS site_identity (
    org_id TEXT PRIMARY KEY, url TEXT NOT NULL, verdict TEXT NOT NULL, reason TEXT, quote TEXT,
    quote_ok INTEGER, model TEXT, cost_usd REAL, checked_at TEXT NOT NULL)"""


def targets(conn) -> list[dict]:
    rows = conn.execute("""
        SELECT sl.org_id, sl.url, o.name, o.city, o.country FROM site_location sl JOIN organisations o USING (org_id)
        WHERE sl.status <> 'ok' AND sl.org_id NOT IN (SELECT org_id FROM site_identity) ORDER BY sl.org_id""").fetchall()
    out = []
    for r in rows:
        projects = [t[0] for t in conn.execute("""SELECT DISTINCT pr.title FROM participations pa
            JOIN projects pr USING (project_id) WHERE pa.org_id = ? ORDER BY pr.start_date DESC LIMIT 5""", (r["org_id"],))]
        pages = conn.execute("SELECT kind, title, text FROM pages WHERE org_id = ? AND status = 'ok' "
                             "ORDER BY CASE kind WHEN 'home' THEN 0 ELSE 1 END", (r["org_id"],)).fetchall()
        web = "\n\n".join(f"[{p['kind']} page] {p['title']}\n{(p['text'] or '')[:PAGE_CHARS]}" for p in pages)
        # D53: for university spin-offs, the register's own description is the record to compare with
        register = None
        if conn.execute("SELECT name FROM sqlite_master WHERE name = 'outside_companies'").fetchone():
            register = conn.execute("""SELECT source, description, sectors, year FROM outside_companies
                WHERE matched_org_id = ? OR source || ':' || ext_id = ?""", (r["org_id"], r["org_id"])).fetchone()
        out.append(dict(org_id=r["org_id"], url=r["url"], name=pretty_name(r["name"]), city=pretty_name(r["city"]),
                        country=COUNTRY_NAMES.get(r["country"], r["country"]), projects=projects, web=web,
                        register=(f"{register['description'] or ''} (sectors: {register['sectors'] or 'n/a'}; "
                                  f"founded {register['year'] or 'not given'})") if register else "",
                        register_uni={"epfl": "EPFL", "tuwien": "TU Wien"}.get(register["source"], "")
                        if register else ""))
    return out


def message(t: dict) -> str:
    projects = "\n".join(f"- {p}" for p in t["projects"]) or "- (none listed)"
    register = f"University spin-off register ({t.get('register_uni') or 'university'}) describes it as: {t['register']}\n" if t.get("register") else ""
    return (f"RECORD\nCompany: {t['name']}\nCity: {t['city'] or 'not given'}, {t['country']}\n{register}"
            f"EU research projects:\n{projects}\n\nWEBSITE {t['url']}\n{t['web']}")


def check_one(client, t: dict, model: str) -> dict:
    r = client.beta.messages.create(
        model=model, max_tokens=4000, system=SYSTEM_PROMPT, betas=["server-side-fallback-2026-07-01"],
        fallbacks="default", output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
        messages=[{"role": "user", "content": message(t)}])
    if r.stop_reason in ("refusal", "max_tokens"):
        raise RuntimeError(r.stop_reason)
    ans = json.loads(next(b.text for b in r.content if b.type == "text"))
    return dict(org_id=t["org_id"], url=t["url"], verdict=ans["verdict"], reason=ans["reason"], quote=ans["quote"],
                quote_ok=int(quote_found(ans["quote"], ["web"], {"web": {"text": t["web"]}})), model=r.model,
                cost_usd=cost_usd(model, r.usage.input_tokens, r.usage.output_tokens),
                checked_at=dt.datetime.now().isoformat(timespec="seconds"), name=t["name"])


def main() -> None:
    ap = argparse.ArgumentParser()
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--run", action="store_true")
    args = ap.parse_args()
    conn = connect(DEFAULT_DB)
    conn.execute(CREATE)
    todo = targets(conn)
    load_dotenv(ROOT / ".env")
    client = anthropic.Anthropic()
    if args.dry_run:
        n_in = sum(client.messages.count_tokens(model=MODEL, system=SYSTEM_PROMPT,
                                                messages=[{"role": "user", "content": message(t)}]).input_tokens
                   for t in todo)
        p_in, p_out = PRICES[MODEL]
        print(f"{len(todo)} sites, {n_in:,} input tokens -> ${n_in / 1e6 * p_in:.2f} + output "
              f"(est. ${len(todo) * 150 / 1e6 * p_out:.2f}-${len(todo) * 600 / 1e6 * p_out:.2f})")
        return
    spent = 0.0
    with ThreadPoolExecutor(max_workers=4) as pool:
        for rec in pool.map(lambda t: check_one(client, t, MODEL), todo):
            spent += rec["cost_usd"]
            conn.execute("INSERT OR REPLACE INTO site_identity VALUES (:org_id, :url, :verdict, :reason, :quote, "
                         ":quote_ok, :model, :cost_usd, :checked_at)", rec)
            conn.commit()
            print(f"{rec['verdict']:9} {rec['name'][:38]:38} {rec['reason'][:90]}", flush=True)
    print(f"\nTotal cost: ${spent:.2f}")


if __name__ == "__main__":
    main()
