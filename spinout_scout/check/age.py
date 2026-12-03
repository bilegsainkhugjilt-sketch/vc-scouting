"""Age check for shortlisted companies (D48): "startup: yes" needs proof the company is young.

    .venv\\Scripts\\python.exe -m spinout_scout.check.age --run     # PAID only for companies without a known year

Why: the blind test (D46) found cogvis on the shortlist although it was founded in 2007; the AI had said
"startup: yes" while noting that no source gave a founding date.

How, for every company the AI shortlisted (startup yes AND AI core yes):
1. If its website already states the founding year (a quote the startup check verified), use that: free.
2. Otherwise Claude searches the web (at most 3 searches) and must give the year, the page and an exact
   quote containing the year. Our own code opens that page (respecting robots.txt) and accepts the year only
   if the quote is really there.
3. The rule: founded YOUNG_FROM or later -> stays a startup; earlier -> "no" (an established company);
   no verifiable year -> "unclear" (we can't confirm it's young).
The outcome is written into the stored check with its own source (R1), and the AI's original answer is kept
as is_startup_ai, so the app, landing page and reports all apply it and anyone can see what changed.
"""
import argparse
import datetime as dt
import json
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
YOUNG_FROM = 2014  # founded in or after this year counts as young (about 12 years: deep tech takes longer)

SYSTEM_PROMPT = """You find the year a small company in Germany, Austria or Switzerland was founded (incorporated).
Use web search. Prefer official sources: company registers (e.g. Handelsregister, Firmenbuch / evi.gv.at,
Zefix / SHAB), the company's own website (Impressum, About), then reputable profiles.
Make sure the source is about THIS company (same name and city); same-named companies exist.

End your answer with exactly these lines:
YEAR: <four-digit year, or NONE>
SOURCE: <the URL of the page that states it, or NONE>
QUOTE: <a short exact quote (max 25 words) copied from that page that contains the year, or NONE>"""


def shortlisted(conn) -> list[dict]:
    rows = conn.execute("""
        SELECT sc.rowid AS rid, o.org_id, o.name, o.city, o.country, sc.result_json
        FROM startup_checks sc JOIN organisations o USING (org_id)
        WHERE sc.checked_at = (SELECT MAX(checked_at) FROM startup_checks s2 WHERE s2.org_id = sc.org_id)
          AND sc.is_startup = 'yes' AND sc.ai_core = 'yes'""").fetchall()
    return [dict(r) | {"res": json.loads(r["result_json"])} for r in rows]


def parse(text: str) -> tuple[str, str, str]:
    def last(tag):
        found = re.findall(rf"{tag}:\s*(.+)", text)
        value = found[-1].strip().strip("<>") if found else ""
        return "" if value.upper() == "NONE" else value
    year = last("YEAR")
    return (year if re.fullmatch(r"(19|20)\d\d", year) else ""), last("SOURCE"), last("QUOTE")


def verify(url: str, quote: str, year: str) -> bool:
    """Our own visit: the quote is on the page and contains the year."""
    if not (url and quote and year and year in quote):
        return False
    try:
        with httpx.Client(headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=20) as client:
            text, _ = page_text(client, url)
    except httpx.HTTPError:
        return False
    return quote_found(quote, ["p"], {"p": {"text": text}})


RETRY_NOTE = ("IMPORTANT: the source must be a public page anyone can open without logging in, because we "
              "re-read it to check the quote. Do NOT use LinkedIn, Tracxn, Crunchbase, PitchBook, Creditsafe or "
              "other login or paywalled sites. Good choices: firmen.wko.at, moneyhouse.ch, zefix.ch, "
              "northdata.com, the company's own website, news articles, university or accelerator pages.")


def search_year(client, c: dict, retry: bool = False, avoid: str = "") -> dict:
    msg = (f"Company: {pretty_name(c['name'])} (legal name: {c['name']})\n"
           f"City: {pretty_name(c['city'])}, {COUNTRY_NAMES.get(c['country'], c['country'])}")
    if retry:
        msg += "\n" + RETRY_NOTE + (f"\nThis page could not be checked, so don't use it: {avoid}" if avoid else "")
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
    year, url, quote = parse("\n".join(b.text for b in content if b.type == "text"))
    return dict(year=year, url=url, quote=quote, verified=verify(url, quote, year), method="web search",
                cost=n_in / 1e6 * p_in + n_out / 1e6 * p_out + searches * SEARCH_PRICE)


def apply(conn, c: dict, found: dict) -> str:
    """Write the age outcome into the stored check; returns the new is_startup."""
    res = c["res"]
    res.setdefault("is_startup_ai", res["is_startup"])
    year = found["year"] if found["verified"] else ""
    if found["verified"] and found["method"] != "website":  # web search or a university register: cite it as R1
        res["source_map"]["R1"] = {"url": found["url"], "kind": "age_source"}
        res["founded_year"], res["founded_sources"], res["founded_quote"] = year, ["R1"], found["quote"]
    if year and int(year) >= YOUNG_FROM:
        new = "yes"
    elif year:
        new = "no"
        sources = res.get("founded_sources") or ["R1"]
        res["startup_reasons"].insert(0, {
            "text": f"Founded in {year}: an established company rather than a young startup "
                    f"(our rule: founded {YOUNG_FROM} or later).",
            "sources": sources, "quote": found["quote"] or res.get("founded_quote", ""), "basis": "stated",
            "status": "verified"})
    else:
        new = "unclear"
    res["is_startup"] = new
    res["age_check"] = dict(year=year, method=found["method"], verified=found["verified"], rule_from=YOUNG_FROM,
                            source=found.get("url", ""),
                            note=("No source we could verify says when it was founded, so we can't confirm "
                                  "it's young." if not year else f"Founded {year}."),
                            checked_at=dt.datetime.now().isoformat(timespec="seconds"))
    conn.execute("UPDATE startup_checks SET is_startup = ?, result_json = ? WHERE rowid = ?",
                 (new, json.dumps(res, ensure_ascii=False), c["rid"]))
    conn.commit()
    return new


FOUNDING_WORDS = re.compile(r"found|gr[üu]nd|establish|incorporat|seit|since", re.I)


def website_year_quote(conn, org_id: str, years: set[str]) -> dict | None:
    """A sentence on the company's own stored web pages that names one of these years next to a founding word
    ("Together they found Ecorobotix in October 2011"). The quote is copied from our stored page, so it is
    checked by construction; the page link goes into the answer as its source."""
    for p in conn.execute("SELECT url, text FROM pages WHERE org_id = ? AND status = 'ok' "
                          "ORDER BY CASE kind WHEN 'about' THEN 0 ELSE 1 END", (org_id,)):
        for line in re.split(r"(?<=[.!?])\s+|\n\s*", p["text"] or ""):
            for y in sorted(years):
                if y in line and FOUNDING_WORDS.search(line):
                    words = line.split()
                    i = next(k for k, w in enumerate(words) if y in w)
                    quote = " ".join(words[max(0, i - 12): i + 6]).strip()
                    if quote_found(quote, ["p"], {"p": {"text": p["text"]}}):
                        return dict(year=y, url=p["url"], quote=quote, verified=True, method="website quote")
    return None


def mentioned_years(res: dict) -> set[str]:
    """Founding years the AI's own reasons mention ("founded in 2011"), sourced or not."""
    text = " ".join(r.get("text", "") for r in res.get("startup_reasons", []) + res.get("ai_reasons", []))
    return set(re.findall(r"(?:founded|established|since|incorporated)[^.]{0,25}?((?:19|20)\d\d)", text, re.I))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true", required=True, help="PAID for companies without a known year")
    ap.add_argument("--retry", action="store_true",
                    help="second try for companies whose year couldn't be verified (a public page this time)")
    ap.add_argument("--org", help="check this one company again with a web search (e.g. after a year conflict)")
    args = ap.parse_args()
    conn = connect(DEFAULT_DB)
    if args.org:  # forced second opinion for one company: its own pages first, then a verified web search
        row = conn.execute("""SELECT sc.rowid AS rid, o.org_id, o.name, o.city, o.country, sc.result_json
            FROM startup_checks sc JOIN organisations o USING (org_id) WHERE sc.org_id = ?
            ORDER BY sc.checked_at DESC LIMIT 1""", (args.org,)).fetchone()
        c = dict(row) | {"res": json.loads(row["result_json"])}
        found = website_year_quote(conn, c["org_id"], mentioned_years(c["res"]))
        if not found:
            load_dotenv(ROOT / ".env")
            found = search_year(anthropic.Anthropic(), c, retry=True)
        new = apply(conn, c, found)
        print(f"  {new:8} {pretty_name(c['name'])[:40]:40} {found['year'] or 'no year'} "
              f"({'verified' if found['verified'] else 'NOT verified'}: {found['url'][:60]})  ${found.get('cost', 0):.3f}")
        return
    if args.retry:
        rows = conn.execute("""SELECT sc.rowid AS rid, o.org_id, o.name, o.city, o.country, sc.result_json
            FROM startup_checks sc JOIN organisations o USING (org_id)
            WHERE sc.checked_at = (SELECT MAX(checked_at) FROM startup_checks s2 WHERE s2.org_id = sc.org_id)
              AND sc.ai_core = 'yes' AND json_extract(sc.result_json, '$.age_check.verified') = 0""").fetchall()
        retry = [dict(r) | {"res": json.loads(r["result_json"])} for r in rows]
        load_dotenv(ROOT / ".env")
        client = anthropic.Anthropic()
        spent = 0.0
        with ThreadPoolExecutor(max_workers=4) as pool:
            founds = pool.map(lambda c: search_year(client, c, retry=True,
                                                    avoid=c["res"]["age_check"].get("source", "")), retry)
            for c, found in zip(retry, founds):
                spent += found["cost"]
                new = apply(conn, c, found)
                how = (f"founded {found['year']} ({'verified' if found['verified'] else 'NOT verified'}: "
                       f"{found['url'][:60]})") if found["year"] else "no year found"
                print(f"  {new:8} {pretty_name(c['name'])[:40]:40} {how}  ${found['cost']:.3f}")
        print(f"\nWeb search cost (second try): ${spent:.2f}")
        return
    todo = [c for c in shortlisted(conn) if "age_check" not in c["res"]]
    # D53: a founding year from a university's own spin-off register counts as verified (no web search needed)
    register = {}
    if conn.execute("SELECT name FROM sqlite_master WHERE name = 'outside_companies'").fetchone():
        for r in conn.execute("SELECT source, ext_id, matched_org_id, year, source_url FROM outside_companies WHERE year"):
            register[r["matched_org_id"] or f"{r['source']}:{r['ext_id']}"] = (str(r["year"]), r["source_url"])
    # a register year is trusted unless the AI's reading names a different founding year: then a web search
    # with a quote we verify ourselves decides (D54: Ecorobotix, register 2016 vs "founded in 2011")
    for c in [c for c in todo if c["org_id"] in register and mentioned_years(c["res"]) - {register[c["org_id"]][0]}]:
        print(f"  conflict {pretty_name(c['name'])[:40]:40} register {register[c['org_id']][0]} vs "
              f"{', '.join(sorted(mentioned_years(c['res'])))}: its own website, else a web search, decides")
        del register[c["org_id"]]
        found = website_year_quote(conn, c["org_id"], mentioned_years(c["res"]))
        if found:
            print(f"  {apply(conn, c, found):8} {pretty_name(c['name'])[:40]:40} founded {found['year']} (website)")
    todo = [c for c in todo if "age_check" not in c["res"]]
    for c in [c for c in todo if c["org_id"] in register]:
        y, url = register[c["org_id"]]
        # no quote: the year comes from the register's structured data, not a sentence on a page we could quote
        new = apply(conn, c, dict(year=y, url=url, quote="", verified=True, method="university register"))
        print(f"  {new:8} {pretty_name(c['name'])[:40]:40} founded {y} (university register)")
    todo = [c for c in todo if c["org_id"] not in register]
    known = [c for c in todo if c["res"].get("founded_year") not in (None, "", "unknown") and c["res"].get("founded_quote")]
    unknown = [c for c in todo if c not in known]
    print(f"{len(todo)} shortlisted: {len(known)} with a verified year on their website, {len(unknown)} to search")
    for c in known:
        y = c["res"]["founded_year"]
        new = apply(conn, c, dict(year=y, url="", quote=c["res"]["founded_quote"], verified=True, method="website"))
        print(f"  {new:8} {pretty_name(c['name'])[:40]:40} founded {y} (website)")
    load_dotenv(ROOT / ".env")
    client = anthropic.Anthropic()
    spent = 0.0
    with ThreadPoolExecutor(max_workers=4) as pool:
        for c, found in zip(unknown, pool.map(lambda c: search_year(client, c), unknown)):
            spent += found["cost"]
            new = apply(conn, c, found)
            how = f"founded {found['year']} ({'verified' if found['verified'] else 'NOT verified'}: {found['url'][:60]})" \
                if found["year"] else "no year found"
            print(f"  {new:8} {pretty_name(c['name'])[:40]:40} {how}  ${found['cost']:.3f}")
    print(f"\nWeb search cost: ${spent:.2f}")


if __name__ == "__main__":
    main()
