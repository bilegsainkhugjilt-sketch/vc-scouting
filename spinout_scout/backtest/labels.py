"""Outcome labels for the backtest (plan 1.5): which companies announced an equity funding round, and when.

    .venv\\Scripts\\python.exe -m spinout_scout.backtest.labels --select       # free: picks who to label
    .venv\\Scripts\\python.exe -m spinout_scout.backtest.labels --dry-run      # free: exact prompt tokens + estimate
    .venv\\Scripts\\python.exe -m spinout_scout.backtest.labels --run          # PAID: web search per company

Definition, fixed before any label exists (D58): a POSITIVE for cutoff T is an equity funding round (pre-seed,
seed, Series A/B/C, or an undisclosed-stage venture round) announced after T and at most 18 months later, with
a public source whose quote our code finds on the page. Grants, loans, prizes, acquisitions and IPOs don't
count. "Not found" is recorded as not found, never as "didn't happen".

Who gets labelled: per cutoff, the top 50 of each ranking (tool, heuristic, recency) plus a fixed random sample
of 60 for the base rate. One search per company lists all rounds since 2021, so it serves both cutoffs.
Labels go to backtest/outcomes.db, a separate file the scoring code never opens.
"""
import argparse
import datetime as dt
import json
import re
import sqlite3
from concurrent.futures import ThreadPoolExecutor

import anthropic
from dotenv import load_dotenv

from spinout_scout.backtest.score import RANKINGS, SCORE_VERSION, random_sample
from spinout_scout.backtest.universe import features
from spinout_scout.check.startup import PRICES
from spinout_scout.db import DEFAULT_DB, ROOT, connect
from spinout_scout.enrich.search_website import SEARCH_PRICE, TOOLS
from spinout_scout.present import COUNTRY_NAMES, pretty_name

CUTOFFS = ("2022-12-31", "2023-12-31")
WINDOW_MONTHS = 18
TOP_K, RANDOM_N = 50, 60
MODEL = "claude-sonnet-5-5"  # extraction from search results; Opus costs about twice as much
OUT_DIR = ROOT / "backtest"
OUTCOMES_DB = OUT_DIR / "outcomes.db"
FAILED_LOG = OUT_DIR / "failed_answers.jsonl"  # git-ignored
SELECTION = OUT_DIR / "to_label.csv"
# measured on the 59 funding searches of D50 (Opus 5.5, up to 3 searches): $0.21 per company on average,
# of which ~$0.03 is search fees; Sonnet costs half per token
OPUS_TOKEN_COST, SEARCH_COST = 0.18, 0.03
# Run of 4 Dec: with 3 searches, 113 of 283 answers came back after "usage limit exceeded" errors (the search
# tool's own filtering code also uses up searches), so they said NONE without having searched. Allow 6, and
# treat any answer without a working search as FAILED: not stored, retried on the next run.
LABEL_TOOLS = [{**TOOLS[0], "max_uses": 6}]
FAILED_TEXT = re.compile(r"limit exceeded|search tool (stopped|failed|was unavailable|is unavailable|returned an "
                         r"error)|never got to search|could(?: not|n.t) (?:complete (?:this|the) )?search|unable to "
                         r"search|search (?:was|is) unavailable|SEARCH_FAILED", re.I)

SYSTEM_PROMPT = """You research the venture funding history of a small company in Germany, Austria or Switzerland.
Use web search. List EVERY equity funding round the company announced from 2021 to today: pre-seed, seed,
Series A, B, C, or a venture round with an undisclosed stage. Make sure each is about THIS company (same name
and country). Prefer the company's or investor's announcement, or reputable news (EU-Startups, Sifted,
TechCrunch, Handelsblatt, Startupticker, Trending Topics, Der Brutkasten).

Rules:
- Equity rounds only. EU or national grants, loans, prizes, acquisitions and IPOs are NOT rounds.
- Name investors only as organisations. Never name individual people.
- Sources must be public pages anyone can open without logging in (not LinkedIn, Crunchbase, PitchBook,
  Tracxn, Dealroom), because we re-read them to check your quote.
- If you find no equity round, say so. Do not guess.
- If web search does not work, end with the single line ROUND: SEARCH_FAILED instead (never ROUND: NONE).

End your answer with one line per round, exactly in this form (or the single line ROUND: NONE):
ROUND: <stage> | <announcement date YYYY-MM> | <amount or unknown> | <source URL> | <exact quote, max 30 words>"""

CREATE = """
CREATE TABLE IF NOT EXISTS searched (org_id TEXT PRIMARY KEY, name TEXT, n_rounds INTEGER, model TEXT,
    cost_usd REAL, searched_at TEXT NOT NULL, answer TEXT);
CREATE TABLE IF NOT EXISTS rounds (org_id TEXT NOT NULL, stage TEXT, date TEXT, amount TEXT, url TEXT, quote TEXT,
    verified INTEGER NOT NULL, found_at TEXT NOT NULL);
"""


def select(conn) -> list[dict]:
    """Companies to label, with the reasons each was picked (fixed seed: re-running gives the same list)."""
    picked: dict[str, set] = {}
    for cutoff in CUTOFFS:
        f = features(conn, cutoff)
        for name, rank in RANKINGS.items():
            for org in rank(f)[:TOP_K]:
                picked.setdefault(org, set()).add(f"{cutoff}:{name}")
        for org in random_sample(f, RANDOM_N):
            picked.setdefault(org, set()).add(f"{cutoff}:random")
    names = dict(conn.execute("SELECT org_id, name FROM organisations"))
    return [{"org_id": o, "name": names[o], "why": " ".join(sorted(w))} for o, w in sorted(picked.items())]


def write_selection(rows: list[dict]) -> None:
    OUT_DIR.mkdir(exist_ok=True)
    with SELECTION.open("w", encoding="utf-8") as fh:
        fh.write(f"# score_version={SCORE_VERSION} cutoffs={','.join(CUTOFFS)} top_k={TOP_K} random_n={RANDOM_N}\n")
        fh.write("org_id,name,picked_by\n")
        for r in rows:
            fh.write(f"{r['org_id']},\"{r['name']}\",{r['why']}\n")


def message(conn, org_id: str) -> str:
    o = conn.execute("SELECT name, city, country, website FROM organisations WHERE org_id = ?", (org_id,)).fetchone()
    return (f"Company: {pretty_name(o['name'])} (legal name: {o['name']})\n"
            f"City: {pretty_name(o['city'])}, {COUNTRY_NAMES.get(o['country'], o['country'])}"
            + (f"\nWebsite on record: {o['website']}" if o["website"] else ""))


def parse(text: str) -> list[dict]:
    out = []
    for line in re.findall(r"^ROUND:\s*(.+)$", text, flags=re.M):
        parts = [p.strip().strip("<>") for p in line.split("|")]
        if len(parts) < 5 or parts[0].upper() == "NONE":
            continue
        stage, date, amount, url, quote = parts[0], parts[1], parts[2], parts[3], "|".join(parts[4:]).strip()
        if re.fullmatch(r"(19|20)\d\d(-\d\d)?", date):
            out.append(dict(stage=stage, date=date, amount=amount, url=url, quote=quote.strip('"“”')))
    return out


def research(client, conn, org_id: str, model: str) -> dict:
    from spinout_scout.check.funding import verify  # re-reads the page (robots.txt respected)
    messages = [{"role": "user", "content": message(conn, org_id)}]
    content, n_in, n_out, searches = [], 0, 0, 0
    for _ in range(3):
        r = client.beta.messages.create(model=model, max_tokens=16000, system=SYSTEM_PROMPT, tools=LABEL_TOOLS,
                                        messages=messages, betas=["server-side-fallback-2026-07-01"],
                                        fallbacks="default", output_config={"effort": "medium"})
        content += list(r.content)
        n_in, n_out = n_in + r.usage.input_tokens, n_out + r.usage.output_tokens
        stu = getattr(r.usage, "server_tool_use", None)
        searches += (getattr(stu, "web_search_requests", 0) or 0) if stu else 0
        if r.stop_reason != "pause_turn":
            break
        messages = [messages[0], {"role": "assistant", "content": r.content}]
    p_in, p_out = PRICES[model]
    results = [b for b in content if b.type == "web_search_tool_result"]
    worked = any(isinstance(b.content, list) and b.content for b in results)  # an error comes back as an object
    errors = sorted({str(getattr(b.content, "error_code", "?")) for b in results if not isinstance(b.content, list)})
    answer ="\n".join(b.text for b in content if b.type == "text")
    rounds = parse(answer)
    for x in rounds:
        x["verified"] = int(verify(x["url"], x["quote"]))
    return dict(org_id=org_id, rounds=rounds, model=model, answer=answer, errors=errors, worked=worked,
                blocks=[b.type for b in content],
                failed=not worked or bool(FAILED_TEXT.search(answer)),
                cost=n_in / 1e6 * p_in + n_out / 1e6 * p_out + searches * SEARCH_PRICE)


def estimate(n: int, model: str) -> tuple[float, float, float]:
    """Low / typical / high cost in USD for n companies. The measured $0.21 per company (Opus) already includes
    the prompt and the search results; other models scale the token part by their input price."""
    scale = PRICES[model][0] / PRICES["claude-opus-5-5"][0]
    per = OPUS_TOKEN_COST * scale + SEARCH_COST
    return n * per * 0.75, n * per, n * per * 1.6  # spread seen in D50: $0.16-0.33 around $0.21


def safe_research(r: dict, model: str) -> dict | None:
    try:
        return research(anthropic.Anthropic(), connect(DEFAULT_DB), r["org_id"], model)
    except anthropic.APIError as e:  # one failed company must not lose the others; re-running retries it
        print(f"  {r['name'][:34]:34} API error, will retry on the next run: {type(e).__name__} "
              f"{getattr(e, 'message', '')[:160]}", flush=True)
        return None


AGENT_MODEL = "claude-code-agent"  # labels written by Claude Code agents on Jun's Max plan: no API cost (D61)


def split_answers(text: str) -> dict[str, str]:
    """Agent output files hold one block per company, each starting with '=== org_id: <id>'."""
    parts = re.split(r"^=== org_id:\s*(\S+)\s*$", text, flags=re.M)
    return {parts[i]: parts[i + 1].strip() for i in range(1, len(parts) - 1, 2)}


def import_answers(texts: list[str], todo: list[dict], out) -> None:
    """Store agent answers with the same rules as --run: same parser, same quote check, failures not stored."""
    from spinout_scout.check.funding import verify  # re-reads the page (robots.txt respected)
    answers = {k: v for t in texts for k, v in split_answers(t).items()}
    stored = failed = 0
    for r in todo:
        answer = answers.get(r["org_id"])
        if answer is None:
            continue
        if FAILED_TEXT.search(answer) or not re.search(r"^ROUND:", answer, flags=re.M):
            failed += 1
            print(f"  {pretty_name(r['name'])[:34]:34} SEARCH FAILED or no ROUND line, not stored", flush=True)
            continue
        rounds = parse(answer)
        now = dt.datetime.now().isoformat(timespec="seconds")
        for x in rounds:
            x["verified"] = int(verify(x["url"], x["quote"]))
            out.execute("INSERT INTO rounds VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (r["org_id"], x["stage"], x["date"], x["amount"], x["url"], x["quote"], x["verified"], now))
        out.execute("INSERT OR REPLACE INTO searched VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (r["org_id"], r["name"], len(rounds), AGENT_MODEL, 0.0, now, answer))
        out.commit()
        stored += 1
        shown = "; ".join(f"{x['stage']} {x['date']}{'' if x['verified'] else ' (unverified)'}" for x in rounds)
        print(f"  {pretty_name(r['name'])[:34]:34} {(shown or 'none found')[:80]}", flush=True)
    print(f"\nStored {stored}, not stored {failed}, still missing {len(todo) - stored - failed}.")


def main() -> None:
    ap = argparse.ArgumentParser()
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--select", action="store_true", help="free: write backtest/to_label.csv")
    mode.add_argument("--dry-run", action="store_true", help="free: exact prompt tokens and a cost estimate")
    mode.add_argument("--run", action="store_true", help="PAID: web search per company")
    mode.add_argument("--import", dest="import_files", nargs="+", metavar="FILE",
                      help="free: store answers written by Claude Code agents in the same ROUND format (D61)")
    ap.add_argument("--model", default=MODEL, choices=sorted(PRICES))
    ap.add_argument("--limit", type=int, help="label only the first N not yet done (a pilot)")
    args = ap.parse_args()
    conn = connect(DEFAULT_DB)
    rows = select(conn)
    if args.select:
        write_selection(rows)
        print(f"{len(rows)} companies to label -> {SELECTION}")
        return
    OUT_DIR.mkdir(exist_ok=True)
    out = sqlite3.connect(OUTCOMES_DB)
    out.executescript(CREATE)
    if "answer" not in {c[1] for c in out.execute("PRAGMA table_info(searched)")}:
        out.execute("ALTER TABLE searched ADD COLUMN answer TEXT")  # pilot rows of 4 Dec have none
    done = {r[0] for r in out.execute("SELECT org_id FROM searched")}
    todo = [r for r in rows if r["org_id"] not in done][:args.limit]
    if args.import_files:
        import_answers([open(p, encoding="utf-8").read() for p in args.import_files], todo, out)
        return
    load_dotenv(ROOT / ".env")
    if args.dry_run:
        client = anthropic.Anthropic()
        prompt = sum(client.messages.count_tokens(model=args.model, system=SYSTEM_PROMPT, tools=LABEL_TOOLS,
                                                  messages=[{"role": "user", "content": message(conn, r["org_id"])}]
                                                  ).input_tokens for r in todo)
        print(f"{len(todo)} companies to label ({len(done)} already done)")
        print(f"Prompt tokens, counted exactly (free): {prompt:,} ({prompt // max(len(todo), 1):,} per company, "
              f"mostly the web-search tool's instructions)")
        print("Estimated total incl. search results and search fees (from the 59 funding searches of D50):")
        for m in sorted(PRICES):
            lo, mid, hi = estimate(len(todo), m)
            print(f"  {m:18} ~${mid:.0f}  (range ${lo:.0f}-${hi:.0f})")
        return
    spent = 0.0
    with ThreadPoolExecutor(max_workers=2) as pool:  # 4 may trip search rate limits
        for r, res in zip(todo, pool.map(lambda r: safe_research(r, args.model), todo)):
            if res is None:
                continue
            if res["failed"]:
                spent += res["cost"]
                print(f"  {pretty_name(r['name'])[:34]:34} SEARCH FAILED {res['errors']}, not stored, will retry"
                      f"  ${res['cost']:.3f}", flush=True)
                with FAILED_LOG.open("a", encoding="utf-8") as fh:  # kept so a failure can be read, not guessed
                    fh.write(json.dumps({k: res[k] for k in ("org_id", "worked", "errors", "blocks", "answer")}) + "\n")
                continue
            now = dt.datetime.now().isoformat(timespec="seconds")
            for x in res["rounds"]:
                out.execute("INSERT INTO rounds VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                            (r["org_id"], x["stage"], x["date"], x["amount"], x["url"], x["quote"], x["verified"], now))
            out.execute("INSERT OR REPLACE INTO searched VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (r["org_id"], r["name"], len(res["rounds"]), res["model"], res["cost"], now, res["answer"]))
            out.commit()
            spent += res["cost"]
            rounds = "; ".join(f"{x['stage']} {x['date']}{'' if x['verified'] else ' (unverified)'}"
                               for x in res["rounds"]) or "none found"
            print(f"  {pretty_name(r['name'])[:34]:34} {rounds[:80]}  ${res['cost']:.3f}", flush=True)
    print(f"\nTotal cost: ${spent:.2f}")


if __name__ == "__main__":
    main()
