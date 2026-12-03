"""Location check for company websites (D47): does the site show the company's city?

    .venv\\Scripts\\python.exe -m spinout_scout.enrich.verify_location   # free: visits the sites again

Why: the blind test (D46) found websites that matched the company's NAME but belonged to a different
company with the same name elsewhere (a "ParTec" metal-coating firm instead of ParTec AG in Munich).
German, Austrian and Swiss companies must publish their address (Impressum), so the real site almost
always shows the city. We read the homepage in full plus its Impressum / contact page (respecting
robots.txt) and look for the city from the EU record, including common spellings (Munich / München).
Results go to the `site_location` table: ok, no_city (the site never mentions the city) or unreachable.
"""
import datetime as dt
import re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlparse

import httpx

from spinout_scout.db import DEFAULT_DB, connect
from spinout_scout.enrich.find_website import _ascii, squash
from spinout_scout.enrich.website import USER_AGENT, _TextAndLinks, robots_for

LEGAL_WORDS = ("impressum", "imprint", "legal-notice", "legal notice", "mentions-legales", "mentions légales",
               "kontakt", "contact", "about", "ueber-uns", "uber-uns", "über uns")
# English or French names for cities whose EU record spells them in German (or the other way round)
ALIASES = {"munchen": ["munich", "muenchen"], "wien": ["vienna"], "koln": ["cologne", "koeln"],
           "zurich": ["zuerich"], "geneve": ["geneva", "genf"], "nurnberg": ["nuremberg", "nuernberg"],
           "braunschweig": ["brunswick"], "hannover": ["hanover"], "luzern": ["lucerne"], "basel": ["bale"],
           "bern": ["berne"], "dusseldorf": ["duesseldorf"], "saarbrucken": ["saarbruecken"],
           "gottingen": ["goettingen"], "tubingen": ["tuebingen"], "lubeck": ["luebeck"], "wurzburg": ["wuerzburg"]}
SMALL_WORDS = {"am", "an", "der", "die", "bei", "im", "in", "ob", "sur", "les", "la", "le", "de", "sankt", "st",
               "bad", "plan", "neu", "alt"}

CREATE = """CREATE TABLE IF NOT EXISTS site_location (
    org_id     TEXT PRIMARY KEY,
    url        TEXT NOT NULL,
    status     TEXT NOT NULL,     -- ok / no_city / unreachable
    matched    TEXT,              -- which city spelling was found, and on which page
    checked_at TEXT NOT NULL
)"""


def city_keys(city: str) -> list[str]:
    """'Munchen' -> ['munchen', 'munich', 'muenchen']; 'Renens Vd' -> ['renens'];
    'Frankfurt am Main' -> ['frankfurtammain', 'frankfurt']; 'Plan-Les-Ouates' -> ['planlesouates']."""
    keys = []
    for umlaut_e in (False, True):
        plain = _ascii(re.sub(r"\(.*?\)", " ", (city or "").lower()), umlaut_e)
        words = re.findall(r"[a-z]+", plain)
        words = [w for w in words if len(w) > 2 or w in ("am", "an")]  # drops canton codes like 'VD', 'ZH'
        if not words:
            continue
        keys.append("".join(words))
        first = words[0]
        if len(first) >= 5 and first not in SMALL_WORDS:
            keys.append(first)
    for k in list(keys):
        keys += ALIASES.get(k, [])
    return list(dict.fromkeys(k for k in keys if len(k) >= 4))


def city_found(city: str, text: str) -> str | None:
    page = squash(text)
    return next((k for k in city_keys(city) if k in page), None)


def page_text(client: httpx.Client, url: str) -> tuple[str, list[tuple[str, str]]]:
    """Full visible text (not cut short like the page reader's copy) and the links of one page."""
    if not robots_for(client, url).can_fetch(USER_AGENT, url):
        return "", []
    r = client.get(url)
    if r.status_code != 200 or "html" not in r.headers.get("content-type", ""):
        return "", []
    p = _TextAndLinks()
    p.feed(r.text)
    return p.title + " " + "".join(p.parts), p.links


def legal_links(base_url: str, links: list[tuple[str, str]], limit: int = 2) -> list[str]:
    """Same-site links that look like an Impressum, legal notice or contact page (Impressum first)."""
    host = urlparse(base_url).netloc.lower().removeprefix("www.")
    found = []
    for rank_word in LEGAL_WORDS:
        for href, label in links:
            url = urljoin(base_url, href).split("#")[0]
            parsed = urlparse(url)
            if parsed.scheme not in ("http", "https") or parsed.netloc.lower().removeprefix("www.") != host:
                continue
            if rank_word in (parsed.path + " " + label).lower() and url not in found:
                found.append(url)
        if len(found) >= limit:
            break
    return found[:limit]


def check_site(org_id: str, url: str, city: str) -> dict:
    now = dt.datetime.now().isoformat(timespec="seconds")
    rec = dict(org_id=org_id, url=url, status="unreachable", matched=None, checked_at=now)
    try:
        with httpx.Client(headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=20) as client:
            text, links = page_text(client, url)
            if not text:
                return rec
            hit = city_found(city, text)
            if hit:
                return rec | dict(status="ok", matched=f"'{hit}' on the homepage")
            for extra in legal_links(url, links):
                more, _ = page_text(client, extra)
                hit = city_found(city, more)
                if hit:
                    return rec | dict(status="ok", matched=f"'{hit}' on {extra}")
            return rec | dict(status="no_city")
    except httpx.HTTPError:
        return rec


def main() -> None:
    conn = connect(DEFAULT_DB)
    conn.execute(CREATE)
    todo = conn.execute("""
        SELECT o.org_id, p.url, o.city FROM startup_checks sc JOIN organisations o USING (org_id)
        JOIN pages p ON p.org_id = o.org_id AND p.kind = 'home' AND p.status = 'ok'
        GROUP BY o.org_id ORDER BY o.org_id""").fetchall()
    print(f"Checking the city on {len(todo)} company websites (free; robots.txt respected)...")
    with ThreadPoolExecutor(max_workers=8) as pool:
        for rec in pool.map(lambda t: check_site(*t), todo):
            conn.execute("INSERT OR REPLACE INTO site_location VALUES (:org_id, :url, :status, :matched, :checked_at)", rec)
    conn.commit()
    for status, n in conn.execute("SELECT status, COUNT(*) FROM site_location GROUP BY status"):
        print(f"  {status:12} {n}")


if __name__ == "__main__":
    main()
