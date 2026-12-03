"""Funding snapshot for shortlisted companies (D50): has it raised money yet, and from whom?

    .venv\\Scripts\\python.exe -m spinout_scout.check.funding --run     # PAID: web search, ~$0.2 per company

The first question a VC asks about a name on a shortlist is "are we early?". For every company the AI judged
"AI at the core" and a startup (including those whose age couldn't be confirmed), Claude searches the web for
its most recent equity round: stage, amount, date and investors (organisations only, no people: GDPR). It must
give the page and an exact quote; our own code opens the page (respecting robots.txt) and keeps the round
only if the quote is there. "No round found" is kept as a result too, but shown as "none found", not "none".
"""
import argparse
import datetime as dt
import re
from concurrent.futures import ThreadPoolExecutor

import anthropic
import httpx
from dotenv import load_dotenv

from spinout_scout.check.startup import PRICES, quote_found
from spinout_scout.db import DEFAULT_DB, ROOT, connect
from spinout_scout.enrich.search_website import SEARCH_PRICE, TOOLS
from spinout_scout.enrich.verify_location import page_text
from spinout_scout.enrich.website import USER_AGENT
from spinout_scout.present import COUNTRY_NAMES, pretty_name

MODEL = "claude-opus-5-5"

SYSTEM_PROMPT = """You research the venture funding of a small company in Germany, Austria or Switzerland for a VC analyst.
Use web search. Find its MOST RECENT equity funding round (pre-seed, seed, Series A, B, ...). Prefer the company's
own press release, reputable news (e.g. EU-Startups, Sifted, TechCrunch, Handelsblatt, Startupticker) or an
investor's announcement. Make sure it is about THIS company (same name and city).

Rules:
- Name investors only as organisations (funds, companies, public programmes). Never name individual people.
- The source must be a public page anyone can open without logging in (not LinkedIn, Crunchbase, PitchBook,
  Tracxn or other paywalled sites), because we re-read it to check your quote.
- EU research grants (Horizon, EIC grants without equity) are not equity rounds.
- If you find no equity round, answer NONE for ROUND. Do not guess.

End your answer with exactly these lines:
ROUND: <e.g. Seed, Series A, or NONE>
AMOUNT: <e.g. EUR 31 million, or unknown>
DATE: <YYYY-MM or YYYY, or unknown>
INVESTORS: <organisations, comma-separated, or unknown>
SOURCE: <URL of the page, or NONE>
QUOTE: <exact quote of max 30 words from that page about this round, or NONE>"""

CREATE = """CREATE TABLE IF NOT EXISTS funding (
    org_id TEXT PRIMARY KEY, round TEXT, amount TEXT, date TEXT, investors TEXT, source_url TEXT, quote TEXT,
    verified INTEGER NOT NULL, cost_usd REAL, checked_at TEXT NOT NULL)"""


def targets(conn) -> list[dict]:
    rows = conn.execute("""
        SELECT o.org_id, o.name, o.city, o.country FROM startup_checks sc JOIN organisations o USING (org_id)
        WHERE sc.checked_at = (SELECT MAX(checked_at) FROM startup_checks s2 WHERE s2.org_id = sc.org_id)
          AND sc.ai_core = 'yes'
          AND (sc.is_startup = 'yes' OR json_extract(sc.result_json, '$.is_startup_ai') = 'yes')
          AND sc.org_id NOT IN (SELECT org_id FROM funding)
        ORDER BY o.org_id""").fetchall()
    return [dict(r) for r in rows]


def parse(text: str) -> dict:
    def last(tag):
        found = re.findall(rf"^{tag}:\s*(.+)$", text, flags=re.M)
        value = found[-1].strip().strip("<>") if found else ""
        return "" if value.upper() in ("NONE", "UNKNOWN") else value
    return dict(round=last("ROUND"), amount=last("AMOUNT"), date=last("DATE"), investors=last("INVESTORS"),
                source_url=last("SOURCE"), quote=last("QUOTE"))


def verify(url: str, quote: str) -> bool:
    if not (url and quote):
        return False
    try:
        with httpx.Client(headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=20) as client:
            text, _ = page_text(client, url)
    except httpx.HTTPError:
        return False
    return quote_found(quote, ["p"], {"p": {"text": text}})


def research(client, c: dict) -> dict:
    msg = (f"Company: {pretty_name(c['name'])} (legal name: {c['name']})\n"
           f"City: {pretty_name(c['city'])}, {COUNTRY_NAMES.get(c['country'], c['country'])}")
    messages = [{"role": "user", "content": msg}]
    content, n_in, n_out, searches = [], 0, 0, 0
    for _ in range(3):
        r = client.beta.messages.create(model=MODEL, max_tokens=16000, system=SYSTEM_PROMPT, tools=TOOLS,
                                        messages=messages, betas=["server-side-fallback-2026-07-01"],
                                        fallbacks="default", output_config={"effort": "medium"})
        content += list(r.content)
        n_in, n_out = n_in + r.usage.input_tokens, n_out + r.usage.output_tokens
        stu = getattr(r.usage, "server_tool_use", None)
        searches += (getattr(stu, "web_search_requests", 0) or 0) if stu else 0
        if r.stop_reason != "pause_turn":
            break
        messages = [messages[0], {"role": "assistant", "content": r.content}]
    p_in, p_out = PRICES[MODEL]
    found = parse("\n".join(b.text for b in content if b.type == "text"))
    found["verified"] = int(bool(found["round"]) and verify(found["source_url"], found["quote"]))
    found["cost_usd"] = n_in / 1e6 * p_in + n_out / 1e6 * p_out + searches * SEARCH_PRICE
    return found | dict(org_id=c["org_id"], checked_at=dt.datetime.now().isoformat(timespec="seconds"))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true", required=True)
    ap.parse_args()
    conn = connect(DEFAULT_DB)
    conn.execute("PRAGMA busy_timeout = 60000")  # wait for other jobs' writes
    conn.execute(CREATE)
    todo = targets(conn)
    print(f"Funding snapshot for {len(todo)} companies (web search, quotes verified by code)")
    load_dotenv(ROOT / ".env")
    client = anthropic.Anthropic()
    spent = 0.0
    with ThreadPoolExecutor(max_workers=4) as pool:
        for c, f in zip(todo, pool.map(lambda c: research(client, c), todo)):
            spent += f["cost_usd"]
            conn.execute("INSERT OR REPLACE INTO funding VALUES (:org_id, :round, :amount, :date, :investors, "
                         ":source_url, :quote, :verified, :cost_usd, :checked_at)", f)
            conn.commit()
            what = (f"{f['round']} · {f['amount'] or 'amount unknown'} · {f['date'] or 'date unknown'} · "
                    f"{(f['investors'] or 'investors unknown')[:50]}") if f["round"] else "no round found"
            mark = "verified" if f["verified"] else ("NOT verified" if f["round"] else "")
            print(f"  {pretty_name(c['name'])[:32]:32} {what}  {mark}  ${f['cost_usd']:.3f}", flush=True)
    print(f"\nWeb search cost: ${spent:.2f}")


if __name__ == "__main__":
    main()
