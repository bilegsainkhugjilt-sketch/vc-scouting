"""Find official websites with Claude's web search, for companies the free domain guess missed (D42).

    .venv\\Scripts\\python.exe -m spinout_scout.enrich.search_website --limit 5 --run   # PAID pilot
    .venv\\Scripts\\python.exe -m spinout_scout.enrich.search_website --run             # PAID: everyone left

Why it can be trusted:
1. Claude gets the company's name, city, country and its EU project titles, searches the web (at most
   3 searches per company), and names the official homepage, or "NONE" if it isn't sure.
2. Code then visits the page itself (respecting robots.txt) and accepts it only if the page shows the
   company's name or the web address carries it: the same checks as the free finder (find_website.py).
   A shorter brand counts if it's in the page title, or on the page and in the web address
   (brand_evidence). If the address wasn't among the search results we can see (the tool may filter them
   first), the web address must carry the name as well.
3. Everything else goes to quarantine. Accepted sites go to the `websites` table (method "search"); the
   free website reader and the startup check then take over as for any other site.
Cost: tokens plus $10 per 1,000 searches; each company's cost is printed and summed.
"""
import argparse
import datetime as dt
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urlparse

import anthropic
import httpx
from dotenv import load_dotenv

from spinout_scout.check.startup import PRICES
from spinout_scout.db import DEFAULT_DB, ROOT, connect
from spinout_scout.enrich.find_website import brand_evidence, distinctive_tokens, page_matches, squash
from spinout_scout.enrich.verify_location import check_site
from spinout_scout.enrich.website import USER_AGENT, html_to_text, robots_for
from spinout_scout.present import COUNTRY_NAMES, pretty_name
from spinout_scout.quality import quarantine
from spinout_scout.quality.report import enforce

MODEL = "claude-opus-5-5"
MAX_SEARCHES = 3
SEARCH_PRICE = 10.00 / 1000  # USD per web search
TOOLS = [{"type": "web_search_20260209", "name": "web_search", "max_uses": MAX_SEARCHES}]

SYSTEM_PROMPT = """You find the official website of a small company in Germany, Austria or Switzerland \
for a research database. Use web search.

Return the company's own homepage only if you are confident it is this company: the same name (allowing \
for a short brand name or a legal-form change) and a matching city, country or research topic. Directory \
listings, LinkedIn, Crunchbase, news articles, EU project pages and university pages are NOT the company's \
website. If the company seems closed, merged into another firm, or you can't find its own site, say NONE.

End your answer with exactly one line:
WEBSITE: <the homepage URL, or NONE>
REASON: <one short sentence: why this is the company, or why there is none>"""


def target_companies(conn, limit: int | None = None) -> list[dict]:
    """AI seed-list companies, not checked yet, with no readable homepage and no website found so far."""
    rows = conn.execute("""
        SELECT o.org_id, o.name, o.city, o.country FROM candidates c JOIN organisations o USING (org_id)
        WHERE c.university_linked AND c.recent AND c.ai_tagged
          AND o.org_id NOT IN (SELECT org_id FROM startup_checks)
          AND o.org_id NOT IN (SELECT org_id FROM pages WHERE kind = 'home' AND status = 'ok')
          AND o.org_id NOT IN (SELECT org_id FROM websites)
          AND o.org_id NOT IN (SELECT record_key FROM quarantine WHERE source_table = 'websites_search')
        ORDER BY o.org_id""").fetchall()
    out = []
    for r in rows[:limit]:
        titles = [t[0] for t in conn.execute("""
            SELECT DISTINCT pr.title FROM participations pa JOIN projects pr USING (project_id)
            WHERE pa.org_id = ? ORDER BY pr.start_date DESC LIMIT 3""", (r["org_id"],))]
        rejected = [u[0] for u in conn.execute("SELECT url FROM site_rejected WHERE org_id = ?", (r["org_id"],))]
        out.append(dict(org_id=r["org_id"], name=r["name"], city=pretty_name(r["city"]), raw_city=r["city"],
                        country=COUNTRY_NAMES.get(r["country"], r["country"]), titles=titles, rejected=rejected))
    return out


def user_message(c: dict) -> str:
    projects = "; ".join(c["titles"]) or "none listed"
    avoid = ("\nThese addresses are NOT its website (a same-named company or a parked domain): "
             + ", ".join(c["rejected"])) if c.get("rejected") else ""
    return (f"Company: {c['name']}\nCity: {c['city']}, {c['country']}{avoid}\n"
            f"EU research projects it took part in: {projects}")


def host(url: str) -> str:
    return urlparse(url if "//" in url else "https://" + url).netloc.lower().removeprefix("www.")


def parse_answer(text: str) -> tuple[str, str]:
    """('https://example.com', 'reason') or ('', 'reason') from the last WEBSITE/REASON lines."""
    site = re.findall(r"WEBSITE:\s*(\S+)", text)
    reason = re.findall(r"REASON:\s*(.+)", text)
    url = site[-1].strip("<>.,") if site else ""
    return ("" if url.upper() == "NONE" else url), (reason[-1].strip() if reason else "")


def search_urls(content) -> set[str]:
    """Hosts of every page the web search returned (an error result has no list of pages)."""
    hosts = set()
    for block in content:
        if block.type == "web_search_tool_result" and isinstance(block.content, list):
            hosts |= {host(r.url) for r in block.content if getattr(r, "url", None)}
    return hosts


def verify_site(url: str, name: str) -> tuple[str | None, str]:
    """Our own visit: (final URL, why it matches) if the page belongs to the company, else (None, why not)."""
    url = url if "//" in url else "https://" + url
    with httpx.Client(headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=20) as client:
        try:
            if not robots_for(client, url).can_fetch(USER_AGENT, url):
                return None, "robots.txt disallows us"
            r = client.get(url)
        except httpx.HTTPError as e:
            return None, f"site not reachable ({type(e).__name__})"
        if r.status_code != 200 or "html" not in r.headers.get("content-type", ""):
            return None, f"site answered {r.status_code}"
        title, text, _ = html_to_text(r.text)
        why = page_matches(name, title, text) or brand_evidence(name, str(r.url), title, text)
        if why:
            return str(r.url), why
        return None, "page doesn't show the company name"


def find_one(client: anthropic.Anthropic, c: dict, model: str) -> dict:
    messages = [{"role": "user", "content": user_message(c)}]
    content, in_tok, out_tok, searches = [], 0, 0, 0
    for _ in range(3):  # resume up to twice if the server pauses a long search turn
        response = client.beta.messages.create(
            model=model, max_tokens=16000, system=SYSTEM_PROMPT, tools=TOOLS, messages=messages,
            betas=["server-side-fallback-2026-07-01"], fallbacks="default",
            output_config={"effort": "medium"})
        content += list(response.content)
        in_tok += response.usage.input_tokens
        out_tok += response.usage.output_tokens
        stu = getattr(response.usage, "server_tool_use", None)
        searches += (getattr(stu, "web_search_requests", 0) or 0) if stu else 0
        if response.stop_reason != "pause_turn":
            break
        messages = [messages[0], {"role": "assistant", "content": response.content}]
    if response.stop_reason == "refusal":
        raise RuntimeError("model declined")
    price_in, price_out = PRICES[model]
    cost = in_tok / 1e6 * price_in + out_tok / 1e6 * price_out + searches * SEARCH_PRICE
    text = "\n".join(b.text for b in content if b.type == "text")
    url, reason = parse_answer(text)
    rec = dict(c, url=url, reason=reason, searches=searches, input_tokens=in_tok, output_tokens=out_tok, cost=cost)
    if not url:
        rec["result"] = "none"
        return rec
    final, why = verify_site(url, c["name"])
    if final and host(url) not in search_urls(content):
        # The search tool can filter its results before we see them, so an address may be real yet missing
        # from the visible list. Then demand both signals: name on the page AND in the web address.
        if not any(t in squash(host(final)) for t in distinctive_tokens(c["name"])):
            final, why = None, "address not in the visible search results, and only one name check passed"
        else:
            why += "; web address carries the name too (address not in the visible search results)"
    if final and host(final) in {host(u) for u in c.get("rejected", [])}:
        final, why = None, "this address was already proved wrong"
    if final and c.get("raw_city"):  # D47: the real site must also show the company's city
        loc = check_site(c["org_id"], final, c["raw_city"])
        if loc["status"] != "ok":
            final, why = None, f"site doesn't show the city {c['city']} ({loc['status']})"
        else:
            why += f"; city found: {loc['matched']}"
    rec.update(result="found" if final else "rejected", why=why, final_url=final)
    return rec


def main() -> None:
    ap = argparse.ArgumentParser(description="Find websites with Claude web search (see module docstring).")
    ap.add_argument("--limit", type=int, help="only the first N companies (a pilot)")
    ap.add_argument("--model", default=MODEL, choices=sorted(PRICES))
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--run", action="store_true", required=True, help="PAID: calls the Claude API")
    args = ap.parse_args()

    conn = connect(DEFAULT_DB)
    todo = target_companies(conn, args.limit)
    enforce(conn, "pre-flight check before a paid run")
    load_dotenv(ROOT / ".env")
    client = anthropic.Anthropic()
    spent, found, searches = 0.0, 0, 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(find_one, client, c, args.model): c for c in todo}
        for i, fut in enumerate(as_completed(futures), start=1):
            c = futures[fut]
            try:
                rec = fut.result()
            except (anthropic.APIError, RuntimeError) as e:
                print(f"{i:3}/{len(todo)} {c['name'][:45]:45} FAILED: {e}", flush=True)
                continue
            spent += rec["cost"]
            searches += rec["searches"]
            now = dt.datetime.now().isoformat(timespec="seconds")
            if rec["result"] == "found":
                found += 1
                conn.execute("INSERT OR REPLACE INTO websites VALUES (?, ?, 'search', ?, ?)",
                             (c["org_id"], rec["final_url"], f"{rec['why']}; Claude: {rec['reason']}", now))
                line = f"found    {rec['final_url']}"
            elif rec["result"] == "rejected":
                quarantine(conn, "websites_search", c["org_id"], rec["why"], rec)
                line = f"REJECTED {rec['url']} ({rec['why']})"
            else:
                quarantine(conn, "websites_search", c["org_id"], "no website found", rec)
                line = f"none     ({rec['reason'][:70]})"
            conn.commit()
            print(f"{i:3}/{len(todo)} {c['name'][:45]:45} {line}  ${rec['cost']:.3f}", flush=True)
    print(f"\nFound {found} of {len(todo)}. Searches: {searches}. Total cost: ${spent:.2f}"
          f" (average ${spent / max(len(todo), 1):.3f} per company)")
    enforce(conn, "web-search website finder")


if __name__ == "__main__":
    main()
