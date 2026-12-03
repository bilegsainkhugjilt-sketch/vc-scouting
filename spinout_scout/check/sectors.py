"""Sector tags (D51): one or two sectors per checked company, so an analyst can filter by a fund's focus.

    .venv\\Scripts\\python.exe -m spinout_scout.check.sectors --dry-run   # free: exact token count
    .venv\\Scripts\\python.exe -m spinout_scout.check.sectors --run       # PAID once (~$1.5 for ~300); free to use after

Claude sees only the company's description and AI reasons that already passed the source check, and picks
from a fixed list of sectors (no free text, so the filter stays clean). Tags are stored with the description
they were made from; if that changes, the company is tagged again. Using the filter in the app costs nothing.
"""
import argparse
import datetime as dt
import json
from concurrent.futures import ThreadPoolExecutor

import anthropic
from dotenv import load_dotenv

from spinout_scout.check.startup import PRICES, cost_usd
from spinout_scout.db import DEFAULT_DB, ROOT, connect

MODEL = "claude-opus-5-5"
SECTORS = {
    "health": "Health & life sciences",
    "industry": "Industry, robotics & manufacturing",
    "energy": "Energy & climate",
    "chips": "Chips & computing hardware",
    "quantum": "Quantum & photonics",
    "software": "Enterprise software & AI infrastructure",
    "mobility": "Mobility, aerospace & defence",
    "agrifood": "Agriculture, food & environment",
    "other": "Other",
}

SYSTEM_PROMPT = f"""You tag companies by sector for a venture capital database. Choose ONE sector, or TWO only if the
company clearly sells into both, from this fixed list (use the keys):
{chr(10).join(f'- {k}: {v}' for k, v in SECTORS.items())}

Tag by the market the company sells to and what it builds, using only the description given. Examples: AI for
pathology -> health; grid-optimisation software -> energy; an AI chip -> chips; AI model testing for enterprises
-> software; drone inspection -> industry (or mobility if it's aviation). Use "other" only if nothing fits."""

SCHEMA = {"type": "object", "additionalProperties": False, "required": ["sectors"],
          "properties": {"sectors": {"type": "array", "items": {"type": "string", "enum": list(SECTORS)}}}}
# (the API's schema format doesn't take minItems/maxItems: the one-or-two rule is applied in tag())

CREATE = """CREATE TABLE IF NOT EXISTS sectors (
    org_id TEXT PRIMARY KEY, sectors TEXT NOT NULL, based_on TEXT NOT NULL, model TEXT, cost_usd REAL,
    tagged_at TEXT NOT NULL)"""


def targets(conn) -> list[dict]:
    rows = conn.execute("""
        SELECT sc.org_id, sc.one_line, sc.result_json FROM startup_checks sc
        WHERE sc.checked_at = (SELECT MAX(checked_at) FROM startup_checks s2 WHERE s2.org_id = sc.org_id)
          AND COALESCE(sc.one_line, '') <> ''
          AND NOT EXISTS (SELECT 1 FROM sectors s WHERE s.org_id = sc.org_id AND s.based_on = sc.one_line)""").fetchall()
    out = []
    for r in rows:
        res = json.loads(r["result_json"])
        ai = " ".join(x["text"] for x in res.get("ai_reasons", [])[:2])
        out.append(dict(org_id=r["org_id"], based_on=r["one_line"],
                        text=f"Description: {r['one_line']}\nAbout its use of AI: {ai or 'n/a'}"))
    return out


def tag(client, t: dict) -> dict:
    r = client.messages.create(model=MODEL, max_tokens=2000, system=SYSTEM_PROMPT,
                               output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
                               messages=[{"role": "user", "content": t["text"]}])
    keys = [k for k in json.loads(next(b.text for b in r.content if b.type == "text"))["sectors"] if k in SECTORS][:2]
    return dict(org_id=t["org_id"], sectors=",".join(dict.fromkeys(keys)) or "other", based_on=t["based_on"],
                model=r.model, cost_usd=cost_usd(MODEL, r.usage.input_tokens, r.usage.output_tokens),
                tagged_at=dt.datetime.now().isoformat(timespec="seconds"))


def main() -> None:
    ap = argparse.ArgumentParser()
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--run", action="store_true")
    args = ap.parse_args()
    conn = connect(DEFAULT_DB)
    conn.execute("PRAGMA busy_timeout = 60000")  # wait for other jobs' writes
    conn.execute(CREATE)
    todo = targets(conn)
    load_dotenv(ROOT / ".env")
    client = anthropic.Anthropic()
    if args.dry_run:
        n = sum(client.messages.count_tokens(model=MODEL, system=SYSTEM_PROMPT, messages=[
            {"role": "user", "content": t["text"]}]).input_tokens for t in todo)
        p_in, p_out = PRICES[MODEL]
        print(f"{len(todo)} companies, {n:,} input tokens -> ${n / 1e6 * p_in:.2f} "
              f"+ output ~${len(todo) * 60 / 1e6 * p_out:.2f}-${len(todo) * 300 / 1e6 * p_out:.2f}")
        return
    spent, counts = 0.0, {}
    with ThreadPoolExecutor(max_workers=6) as pool:
        for rec in pool.map(lambda t: tag(client, t), todo):
            spent += rec["cost_usd"]
            for k in rec["sectors"].split(","):
                counts[k] = counts.get(k, 0) + 1
            conn.execute("INSERT OR REPLACE INTO sectors VALUES (:org_id, :sectors, :based_on, :model, :cost_usd, "
                         ":tagged_at)", rec)
    conn.commit()
    for k, n in sorted(counts.items(), key=lambda x: -x[1]):
        print(f"  {SECTORS[k]:42} {n}")
    print(f"\nTotal cost: ${spent:.2f}")


if __name__ == "__main__":
    main()
