"""Find official websites for companies whose CORDIS record has none (free method: domain guessing).

Run from the project folder:
    .venv\\Scripts\\python.exe -m spinout_scout.enrich.find_website

Who: AI seed-list companies without a CORDIS website that are "newcomers" (first EU project in 2020
or later) or EIC Accelerator winners: the groups most likely to be startups (DECISIONS D26).

How (no API cost):
1. Turn the company name into likely domains: 'Kiutra GmbH' (DE) -> kiutra.de, kiutra.com, kiutra.ai, ...
2. Skip domains that don't exist (DNS lookup) and pages robots.txt disallows for us.
3. Accept a site only if its page contains the company's full name (e.g. 'kiutra' or
   'alpinequantumtechnologies' after removing spaces and punctuation), and it is not a parked
   'domain for sale' page. Names made only of generic words ('Data Solutions GmbH') are skipped:
   too risky to guess, they go to web search instead.
"""
import datetime as dt
import re
import socket
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse

import httpx

from spinout_scout.db import DEFAULT_DB, connect
from spinout_scout.enrich.website import USER_AGENT, html_to_text, robots_for
from spinout_scout.quality.report import enforce

LEGAL_WORDS = {"gmbh", "mbh", "ag", "sa", "sarl", "ug", "kg", "co", "cokg", "se", "ltd", "limited", "ev", "og",
               "kgaa", "inc", "bv", "sas", "srl", "spa", "ohg", "gbr", "plc", "haftungsbeschrankt",
               "haftungsbeschraenkt", "gesellschaft", "fur", "fuer", "und", "and", "the", "der", "die", "das"}
GENERIC_WORDS = {"data", "vision", "systems", "system", "solutions", "solution", "technologies", "technology",
                 "tech", "research", "consulting", "software", "digital", "innovation", "innovations", "group",
                 "services", "service", "engineering", "analytics", "intelligence", "smart", "ai", "labs", "lab",
                 "international", "europe", "european", "global", "network", "networks", "energy", "medical",
                 "robotics", "automation", "industries", "industrie", "institut", "institute", "projekt"}
TLDS = {"DE": ["de", "com", "ai", "io", "eu", "tech"], "AT": ["at", "com", "ai", "io", "eu", "tech"],
        "CH": ["ch", "com", "ai", "io", "swiss", "tech"]}
PARKED_HINTS = ("domain is for sale", "domain kaufen", "this domain may be for sale", "diese domain kaufen",
                "sedo", "parked domain", "domain parking", "buy this domain", "domain steht zum verkauf")


def _ascii(text: str, umlaut_e: bool) -> str:
    if umlaut_e:
        for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
            text = text.replace(a, b).replace(a.upper(), b)
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()


def core_tokens(name: str, umlaut_e: bool = True) -> list[str]:
    """'Alpine Quantum Technologies GmbH' -> ['alpine', 'quantum', 'technologies']."""
    words = re.findall(r"[a-z0-9]+", _ascii(name.lower(), umlaut_e))
    return [w for w in words if w not in LEGAL_WORDS]


def squash(text: str) -> str:
    """Lowercase letters and digits only: used to compare names with page text."""
    return re.sub(r"[^a-z0-9]", "", _ascii((text or "").lower(), True))


def is_guessable(tokens: list[str]) -> bool:
    joined = "".join(tokens)
    return bool(tokens) and len(joined) >= 5 and not all(t in GENERIC_WORDS for t in tokens)


def candidate_domains(name: str, country: str) -> list[str]:
    slugs = []
    for umlaut_e in (True, False):
        tokens = core_tokens(name, umlaut_e)
        if not is_guessable(tokens):
            continue
        joined = "".join(tokens)
        if len(joined) <= 30:
            slugs.append(joined)
        if len(tokens) > 1:
            slugs.append("-".join(tokens))
            if len(tokens[0]) >= 5 and tokens[0] not in GENERIC_WORDS:
                slugs.append(tokens[0])
    slugs = list(dict.fromkeys(slugs))  # unique, keep order
    return [f"{s}.{tld}" for s in slugs for tld in TLDS.get(country, ["com"])]


def page_matches(name: str, title: str, text: str) -> str | None:
    """Return why the page belongs to the company, or None. Requires the full name core on the page."""
    page = squash(title + " " + text[:20000])
    if any(h in (title + " " + text).lower() for h in PARKED_HINTS) or len(text) < 200:
        return None
    for umlaut_e in (True, False):
        joined = "".join(core_tokens(name, umlaut_e))
        if len(joined) >= 5 and joined in page:
            return f"page contains the company name '{joined}'"
    return None


NOT_DISTINCTIVE = GENERIC_WORDS | {"germany", "deutschland", "switzerland", "schweiz", "suisse", "austria",
                                   "osterreich", "oesterreich", "dipl", "phys", "ing", "dr", "prof"}


def distinctive_tokens(name: str) -> list[str]:
    """Name words that identify the company: 'IQM GERMANY GMBH' -> ['iqm'], 'HELMUT HUND GMBH' -> ['helmut', 'hund']."""
    return [t for t in core_tokens(name) if t not in NOT_DISTINCTIVE and len(t) >= 3]


def brand_evidence(name: str, final_url: str, title: str, text: str) -> str | None:
    """A looser but still strict name check for sites found by web search (D42), where the brand is often
    shorter than the legal name ('IQM' for 'IQM Germany GmbH'). Accept when the first distinctive name word
    is in the page title, or when every distinctive word is on the page AND one is in the web address."""
    tokens = distinctive_tokens(name)
    if not tokens or any(h in (title + " " + text).lower() for h in PARKED_HINTS):
        return None
    host = squash(urlparse(final_url).netloc.lower().removeprefix("www."))
    page = squash(title + " " + text[:20000])
    # short names must be a whole word ('AST' in "AST — Flow control", not inside "fastest")
    in_title = (tokens[0] in squash(title) if len(tokens[0]) >= 5 else
                re.search("(?<![a-z0-9])" + re.escape(tokens[0]) + "(?![a-z0-9])", _ascii(title.lower(), True)) is not None)
    if in_title:
        return f"page title carries the name '{tokens[0]}'"
    if all(t in page for t in tokens) and any(t in host for t in tokens):
        return f"page and web address carry the name ({', '.join(tokens)})"
    return None


def same_brand(final_url: str, name: str) -> bool:
    """A guessed domain may redirect elsewhere (an award page, a new owner). Accept only if the final
    web address still carries the company's name, e.g. abberior-instruments.de -> abberior.rocks is fine,
    cyberone.de -> bwcon.de (an award page) is not."""
    host = squash(urlparse(final_url).netloc.lower().removeprefix("www."))
    for umlaut_e in (True, False):
        tokens = core_tokens(name, umlaut_e)
        keys = ["".join(tokens)] + ([tokens[0]] if tokens and len(tokens[0]) >= 5 else [])
        if any(k and k in host for k in keys):
            return True
    return False


def resolves(domain: str) -> bool:
    try:
        socket.getaddrinfo(domain, 443)
        return True
    except (socket.gaierror, UnicodeError):
        return False


def guess_website(org_id: str, name: str, country: str) -> dict | None:
    with httpx.Client(headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=15) as client:
        for domain in candidate_domains(name, country):
            if not resolves(domain):
                continue
            url = f"https://{domain}/"
            try:
                if not robots_for(client, url).can_fetch(USER_AGENT, url):
                    continue
                r = client.get(url)
                if r.status_code != 200 or "html" not in r.headers.get("content-type", ""):
                    continue
                if not same_brand(str(r.url), name):
                    continue  # redirected to someone else's site
                title, text, _ = html_to_text(r.text)
                why = page_matches(name, title, text)
                if why:
                    return dict(org_id=org_id, url=str(r.url), method="guess", matched=why,
                                found_at=dt.datetime.now().isoformat(timespec="seconds"))
            except httpx.HTTPError:
                continue
    return None


def target_companies(conn, everyone: bool = False) -> list[tuple[str, str, str]]:
    """Newcomers (first EU project 2020+) and EIC winners in the AI seed list with no website yet.
    everyone=True (D42): every AI seed-list company we have no readable homepage for, not checked yet."""
    if everyone:
        return conn.execute("""
            SELECT o.org_id, o.name, o.country FROM candidates c JOIN organisations o USING (org_id)
            WHERE c.university_linked AND c.recent AND c.ai_tagged
              AND o.org_id NOT IN (SELECT org_id FROM websites)
              AND o.org_id NOT IN (SELECT org_id FROM startup_checks)
              AND o.org_id NOT IN (SELECT org_id FROM site_rejected)  -- a guess already proved wrong (D47)
              AND o.org_id NOT IN (SELECT org_id FROM pages WHERE kind = 'home' AND status = 'ok')
            ORDER BY o.org_id""").fetchall()
    return conn.execute("""
        SELECT o.org_id, o.name, o.country FROM candidates c JOIN organisations o USING (org_id)
        WHERE c.university_linked AND c.recent AND c.ai_tagged AND o.website = ''
          AND o.org_id NOT IN (SELECT org_id FROM websites)
          AND (c.eic_accelerator OR (SELECT MIN(pr.start_date) FROM participations p
                                     JOIN projects pr USING (project_id) WHERE p.org_id = c.org_id) >= '2020')
        ORDER BY o.org_id""").fetchall()


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser(description="Find websites by domain guessing (free).")
    ap.add_argument("--all", action="store_true", help="every unchecked seed company without a readable homepage")
    conn = connect(DEFAULT_DB)
    todo = target_companies(conn, everyone=ap.parse_args().all)
    guessable = [t for t in todo if is_guessable(core_tokens(t[1]))]
    print(f"{len(todo)} companies without a website; {len(guessable)} have a distinctive enough name to guess.")
    found = 0
    with ThreadPoolExecutor(max_workers=8) as pool:
        for (org_id, name, _), hit in zip(guessable, pool.map(lambda t: guess_website(*t), guessable)):
            if hit:
                found += 1
                conn.execute("INSERT OR REPLACE INTO websites VALUES (:org_id, :url, :method, :matched, :found_at)",
                             hit)
                conn.commit()
                print(f"  found  {name[:50]:50} {hit['url']}")
    print(f"\nFound {found} of {len(guessable)} guessable ({len(todo) - found} still without a website).")
    enforce(conn, "website finder")


if __name__ == "__main__":
    main()
