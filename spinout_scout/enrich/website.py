"""Polite website reader: fetch each company's homepage and one "about" page as plain text.

Run from the project folder (fetches the AI seed-list companies that have a website in CORDIS):
    .venv\\Scripts\\python.exe -m spinout_scout.enrich.website

Rules we follow (see docs/data-sources.md):
- Read robots.txt first and skip anything it disallows for us.
- Identify ourselves with an honest user agent, wait between requests to the same site,
  fetch at most 2 pages per company, and keep only visible text (no images, no scripts).
- Store the text for the startup check; the app shows only short quoted excerpts with a link.
"""
import argparse
import datetime as dt
import re
import time
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import httpx

from spinout_scout.db import DEFAULT_DB, connect
from spinout_scout.quality.report import enforce

USER_AGENT = "scoured/0.1 (student research prototype; respects robots.txt)"
MAX_CHARS = 6000          # text kept per page
DELAY_SECONDS = 1.5       # pause between two requests to the same site
ABOUT_WORDS = ("about", "über", "ueber", "unternehmen", "company", "who-we-are", "wer-wir-sind", "mission",
               "story", "team")
SKIP_TAGS = {"script", "style", "noscript", "svg", "template", "iframe", "head"}


class _TextAndLinks(HTMLParser):
    """Collects visible text, the <title>, the meta description and all links of an HTML page."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.links, self.title, self.description = [], [], "", ""
        self._skip, self._in_title, self._href, self._link_text = 0, False, None, []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in SKIP_TAGS:
            self._skip += 1
        if tag == "title":
            self._in_title = True
        if tag == "meta" and (a.get("name") or "").lower() == "description":
            self.description = (a.get("content") or "").strip()
        if tag == "a" and a.get("href"):
            self._href, self._link_text = a["href"], []
        if tag in ("p", "div", "li", "br", "h1", "h2", "h3", "h4", "section", "article", "td"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in SKIP_TAGS and self._skip:
            self._skip -= 1
        if tag == "title":
            self._in_title = False
        if tag == "a" and self._href is not None:
            self.links.append((self._href, " ".join(self._link_text).strip()))
            self._href = None

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self._skip:
            return
        self.parts.append(data)
        if self._href is not None:
            self._link_text.append(data.strip())


def html_to_text(html: str) -> tuple[str, str, list[tuple[str, str]]]:
    """Return (title, visible text, links). Text: description first, whitespace tidied, trimmed."""
    p = _TextAndLinks()
    p.feed(html)
    text = re.sub(r"[ \t\r\f\v]+", " ", "".join(p.parts))
    text = re.sub(r"\n\s*\n+", "\n", text).strip()
    if p.description and p.description not in text:
        text = p.description + "\n" + text
    return p.title.strip(), text[:MAX_CHARS], p.links


def find_about_link(base_url: str, links: list[tuple[str, str]]) -> str | None:
    """First same-site link whose address or label looks like an 'about us' page."""
    host = urlparse(base_url).netloc.lower().removeprefix("www.")
    for href, label in links:
        url = urljoin(base_url, href)
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or parsed.netloc.lower().removeprefix("www.") != host:
            continue
        haystack = (parsed.path + " " + label).lower()
        if any(w in haystack for w in ABOUT_WORDS) and parsed.path.rstrip("/") not in ("", "/"):
            return url.split("#")[0]
    return None


def normalise_url(raw: str) -> str:
    raw = raw.strip()
    return raw if raw.startswith(("http://", "https://")) else "https://" + raw


def robots_for(client: httpx.Client, url: str) -> RobotFileParser:
    """Read the site's robots.txt. Missing file = everything allowed; 401/403 = nothing allowed."""
    parts = urlparse(url)
    rp = RobotFileParser()
    try:
        r = client.get(f"{parts.scheme}://{parts.netloc}/robots.txt")
        if r.status_code in (401, 403):
            rp.disallow_all = True
        elif r.status_code == 200:
            rp.parse(r.text.splitlines())
        else:
            rp.allow_all = True
    except httpx.HTTPError:
        rp.allow_all = True  # robots.txt unreachable: treated as no rules, like most crawlers
    return rp


def fetch_company(org_id: str, website: str) -> list[dict]:
    """Fetch homepage + about page for one company. Returns rows for the `pages` table."""
    now = dt.datetime.now().isoformat(timespec="seconds")
    rows = []
    with httpx.Client(headers={"User-Agent": USER_AGENT, "Accept-Language": "en, de;q=0.8"},
                      follow_redirects=True, timeout=20) as client:
        home = normalise_url(website)
        rp = robots_for(client, home)
        targets = [("home", home)]
        for kind, url in targets:
            if not rp.can_fetch(USER_AGENT, url):
                rows.append(dict(org_id=org_id, kind=kind, url=url, status="robots_disallowed",
                                 fetched_at=now, title=None, text=None))
                continue
            try:
                r = client.get(url)
                if r.status_code != 200 or "html" not in r.headers.get("content-type", ""):
                    rows.append(dict(org_id=org_id, kind=kind, url=str(r.url), status=f"http_{r.status_code}",
                                     fetched_at=now, title=None, text=None))
                    continue
                title, text, links = html_to_text(r.text)
                rows.append(dict(org_id=org_id, kind=kind, url=str(r.url), status="ok", fetched_at=now,
                                 title=title, text=text))
                if kind == "home":
                    about = find_about_link(str(r.url), links)
                    if about:
                        targets.append(("about", about))
                        time.sleep(DELAY_SECONDS)
            except httpx.HTTPError as e:
                rows.append(dict(org_id=org_id, kind=kind, url=url, status=f"error: {type(e).__name__}",
                                 fetched_at=now, title=None, text=None))
    return rows


def ai_seed_with_website(conn) -> list[tuple[str, str]]:
    """AI seed-list companies with a website: found and name-checked by us (find_website.py, search_website.py)
    first, else the one in CORDIS (which is sometimes out of date)."""
    return conn.execute("""
        SELECT o.org_id, COALESCE(w.url, NULLIF(o.website, ''))
        FROM candidates c JOIN organisations o USING (org_id) LEFT JOIN websites w USING (org_id)
        WHERE c.university_linked AND c.recent AND c.ai_tagged AND (o.website <> '' OR w.url IS NOT NULL)
          AND COALESCE(w.url, NULLIF(o.website, '')) NOT IN (SELECT url FROM site_rejected r WHERE r.org_id = o.org_id)
        ORDER BY o.org_id""").fetchall()


def main() -> None:
    ap = argparse.ArgumentParser(description="Fetch company websites (homepage + about page).")
    ap.add_argument("--refetch", action="store_true", help="fetch again even if already stored")
    args = ap.parse_args()
    conn = connect(DEFAULT_DB)
    # done = we already have a readable homepage; companies whose site failed get another try (D42)
    done = {r[0] for r in conn.execute("SELECT DISTINCT org_id FROM pages WHERE kind = 'home' AND status = 'ok'")}
    todo = [(o, w) for o, w in ai_seed_with_website(conn) if args.refetch or o not in done]
    print(f"Fetching {len(todo)} company websites (parallel across different sites, polite per site)...")
    with ThreadPoolExecutor(max_workers=8) as pool:  # 8 *different* sites at once, never 8 hits on one
        for rows in pool.map(lambda t: fetch_company(*t), todo):
            for row in rows:
                conn.execute("INSERT OR REPLACE INTO pages VALUES (:org_id, :kind, :url, :status, :fetched_at, "
                             ":title, :text)", row)
            conn.commit()
    stats = conn.execute("SELECT kind, status, COUNT(*) FROM pages GROUP BY kind, "
                         "CASE WHEN status LIKE 'error%' THEN 'error' ELSE status END ORDER BY 1, 3 DESC").fetchall()
    for kind, status, n in stats:
        print(f"  {kind:6} {status:22} {n}")
    enforce(conn, "website fetch")


if __name__ == "__main__":
    main()
