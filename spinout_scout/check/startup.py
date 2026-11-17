"""AI startup check: is this a venture-style startup, and is AI core to its product?

Run from the project folder:
    .venv\\Scripts\\python.exe -m spinout_scout.check.startup --sample 20 --dry-run   # free: exact token count + cost
    .venv\\Scripts\\python.exe -m spinout_scout.check.startup --sample 20 --run       # PAID: calls the Claude API
    .venv\\Scripts\\python.exe -m spinout_scout.check.startup --group newcomers --dry-run   # newcomers + EIC winners

How the transparency rule is enforced:
1. Claude only sees numbered sources: E1, E2, ... (stored CORDIS facts) and W1, W2 (the company's own
   web pages). It must cite source IDs for every reason.
2. Website quotes must be copied word for word. After the answer comes back, this code checks each
   quote really appears in the cited page and each cited ID exists. Reasons that fail are marked
   "unsupported" and shown as such in the app; nothing is silently trusted.
"""
import argparse
import datetime as dt
import json
import random
import re
import sys

import anthropic
from dotenv import load_dotenv

from spinout_scout.db import DEFAULT_DB, ROOT, connect

MODEL = "claude-opus-5-5"
EFFORT = "medium"
# USD per million tokens (input, output), checked 2026-11-14
PRICES = {"claude-opus-5-5": (4.00, 20.00), "claude-sonnet-5-5": (2.00, 10.00), "claude-haiku-5-5": (0.10, 0.50)}
PAGE_CHARS = 3000      # website text sent per page
MAX_GRANTS = 12        # most recent EU grants sent per company

SYSTEM_PROMPT = """You are a VC analyst doing first-pass triage of companies for an early-stage fund that \
invests in research-backed AI startups in Germany, Austria and Switzerland.

For the company in the user message, decide two things, using ONLY the numbered sources provided:

1. is_startup: is this a venture-style startup? That means a young, independent, product-driven company \
aiming to grow fast and plausibly fundable by venture capital. It is NOT: a consultancy, a research or \
engineering services firm, a grant-writing or project-management office, a subsidiary or branch of a larger \
group, a non-profit or association, or an established small business selling services.
2. ai_core: is AI or machine learning central to the company's own product or value proposition? Taking part \
in an EU project that mentions AI is not enough; the company itself must build or sell AI-based products.

Answer "yes", "no" or "unclear" for each. Use "unclear" when the sources do not settle it; never guess.

Rules for reasons:
- Every reason cites source IDs (E1, E2, ... for EU grant facts; W1, W2 for the company's web pages).
- When a reason relies on the website, include a short verbatim quote (max 25 words) copied exactly, \
character for character, from the cited W source. If you cannot quote exactly, leave quote empty.
- Do not use outside knowledge about the company, even if you recognise it.
- founded_year and spinout_of: fill only if a source states them explicitly; otherwise use "unknown" / "".
- Write in English, plainly, as for a busy investor."""

_REASON = {"type": "object", "additionalProperties": False, "required": ["text", "sources", "quote"],
           "properties": {"text": {"type": "string"}, "sources": {"type": "array", "items": {"type": "string"}},
                          "quote": {"type": "string"}}}
SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["what_they_do", "is_startup", "startup_reasons", "ai_core", "ai_reasons", "founded_year",
                 "founded_sources", "spinout_of", "spinout_sources"],
    "properties": {
        "what_they_do": _REASON,
        "is_startup": {"type": "string", "enum": ["yes", "no", "unclear"]},
        "startup_reasons": {"type": "array", "items": _REASON},
        "ai_core": {"type": "string", "enum": ["yes", "no", "unclear"]},
        "ai_reasons": {"type": "array", "items": _REASON},
        "founded_year": {"type": "string"},
        "founded_sources": {"type": "array", "items": {"type": "string"}},
        "spinout_of": {"type": "string"},
        "spinout_sources": {"type": "array", "items": {"type": "string"}},
    },
}


# ---------------------------------------------------------------- building the input
def build_sources(conn, org_id: str) -> dict[str, dict]:
    """Numbered sources for one company: E1.. from CORDIS evidence, W1/W2 from fetched pages."""
    sources: dict[str, dict] = {}
    rows = conn.execute("""
        SELECT evidence_id, claim_type, value, source_url, excerpt FROM evidence WHERE org_id = ?
        ORDER BY CASE claim_type WHEN 'eic_accelerator' THEN 0 WHEN 'eu_grant' THEN 1 ELSE 2 END,
                 value DESC""", (org_id,)).fetchall()
    grants = unis = 0
    for r in rows:
        if r["claim_type"] == "eu_grant":
            grants += 1
            if grants > MAX_GRANTS:
                continue
        if r["claim_type"] == "university_partner":
            unis += 1
            if unis > 5:
                continue
        text = r["value"] + (f" Project title: {r['excerpt']}" if r["claim_type"] == "eu_grant" and r["excerpt"]
                             else "")
        sources[f"E{len([k for k in sources if k[0] == 'E']) + 1}"] = dict(
            kind="cordis", evidence_id=r["evidence_id"], text=text, url=r["source_url"])
    for i, p in enumerate(conn.execute(
            "SELECT kind, url, title, text FROM pages WHERE org_id = ? AND status = 'ok' AND text <> '' "
            "ORDER BY CASE kind WHEN 'home' THEN 0 ELSE 1 END", (org_id,)).fetchall(), start=1):
        sources[f"W{i}"] = dict(kind=f"web_{p['kind']}", text=(p["text"] or "")[:PAGE_CHARS], url=p["url"],
                                title=p["title"])
    return sources


def build_user_message(conn, org_id: str, sources: dict[str, dict]) -> str:
    o = conn.execute("SELECT name, city, country, website FROM organisations WHERE org_id = ?", (org_id,)).fetchone()
    lines = [f"Company: {o['name']} ({o['city']}, {o['country']})", f"Website on record: {o['website'] or 'none'}",
             "", "EU grant facts (from CORDIS):"]
    lines += [f"{k}: {v['text']}" for k, v in sources.items() if k.startswith("E")]
    for k, v in sources.items():
        if k.startswith("W"):
            lines += ["", f"{k}: company web page {v['url']} (title: {v.get('title') or '-'})", "<<<",
                      v["text"], ">>>"]
    if not any(k.startswith("W") for k in sources):
        lines += ["", "No company web pages are available."]
    return "\n".join(lines)


# ---------------------------------------------------------------- checking the answer
def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip().lower()


def validate_reason(reason: dict, sources: dict[str, dict]) -> dict:
    """Mark a reason 'verified' or 'unsupported' (unknown source ID, or quote not found in its W page)."""
    problems = [f"unknown source {s}" for s in reason["sources"] if s not in sources]
    if not reason["sources"]:
        problems.append("no source cited")
    quote = reason.get("quote", "").strip().strip('"„“”')
    if quote:
        pages = [sources[s]["text"] for s in reason["sources"] if s in sources and s.startswith("W")]
        if not any(_norm(quote) in _norm(p) for p in pages):
            problems.append("quote not found in the cited web page")
    return {**reason, "status": "unsupported" if problems else "verified", "problems": problems}


def validate(result: dict, sources: dict[str, dict]) -> dict:
    out = dict(result)
    out["what_they_do"] = validate_reason(result["what_they_do"], sources)
    for key in ("startup_reasons", "ai_reasons"):
        out[key] = [validate_reason(r, sources) for r in result[key]]
    out["founded_sources"] = [s for s in result["founded_sources"] if s in sources]
    if result["founded_year"] != "unknown" and not out["founded_sources"]:
        out["founded_year"] = "unknown"  # a year without a valid source is dropped
    out["spinout_sources"] = [s for s in result["spinout_sources"] if s in sources]
    if result["spinout_of"] and not out["spinout_sources"]:
        out["spinout_of"] = ""
    out["source_map"] = {k: {"url": v["url"], "kind": v["kind"]} for k, v in sources.items()}
    return out


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    price_in, price_out = PRICES[model]
    return input_tokens / 1e6 * price_in + output_tokens / 1e6 * price_out


# ---------------------------------------------------------------- calling Claude
def check_company(client: anthropic.Anthropic, conn, org_id: str, model: str = MODEL) -> dict:
    sources = build_sources(conn, org_id)
    response = client.beta.messages.create(
        model=model,
        max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",  # if Opus declines on safety grounds, the API retries on a fallback model
        system=SYSTEM_PROMPT,
        output_config={"effort": EFFORT, "format": {"type": "json_schema", "schema": SCHEMA}},
        messages=[{"role": "user", "content": build_user_message(conn, org_id, sources)}],
    )
    if response.stop_reason == "refusal":
        raise RuntimeError(f"model declined: {getattr(response.stop_details, 'category', None)}")
    if response.stop_reason == "max_tokens":
        raise RuntimeError("answer was cut off (max_tokens)")
    text = next(b.text for b in response.content if b.type == "text")
    result = validate(json.loads(text), sources)
    usage = response.usage
    record = dict(org_id=org_id, model=response.model, checked_at=dt.datetime.now().isoformat(timespec="seconds"),
                  is_startup=result["is_startup"], ai_core=result["ai_core"],
                  one_line=result["what_they_do"]["text"], result_json=json.dumps(result, ensure_ascii=False),
                  input_tokens=usage.input_tokens, output_tokens=usage.output_tokens,
                  cost_usd=cost_usd(model, usage.input_tokens, usage.output_tokens))
    conn.execute("INSERT OR REPLACE INTO startup_checks VALUES (:org_id, :model, :checked_at, :is_startup, "
                 ":ai_core, :one_line, :result_json, :input_tokens, :output_tokens, :cost_usd)", record)
    conn.commit()
    return record


def pick_sample(conn, n: int, seed: int) -> list[str]:
    """A reproducible random sample of AI seed-list companies whose homepage we could read."""
    ids = [r[0] for r in conn.execute("""
        SELECT DISTINCT c.org_id FROM candidates c JOIN pages p ON p.org_id = c.org_id
        WHERE c.university_linked AND c.recent AND c.ai_tagged AND p.kind = 'home' AND p.status = 'ok'
        ORDER BY c.org_id""")]
    return random.Random(seed).sample(ids, min(n, len(ids)))


def pick_group(conn, group: str) -> list[str]:
    """'newcomers': AI seed-list companies with a readable homepage that are newcomers (first EU project
    2020+) or EIC Accelerator winners and have not been checked yet (DECISIONS D26)."""
    assert group == "newcomers"
    return [r[0] for r in conn.execute("""
        SELECT DISTINCT c.org_id FROM candidates c JOIN pages p ON p.org_id = c.org_id
        WHERE c.university_linked AND c.recent AND c.ai_tagged AND p.kind = 'home' AND p.status = 'ok'
          AND c.org_id NOT IN (SELECT org_id FROM startup_checks)
          AND (c.eic_accelerator OR (SELECT MIN(pr.start_date) FROM participations pa
                                     JOIN projects pr USING (project_id) WHERE pa.org_id = c.org_id) >= '2020')
        ORDER BY c.org_id""")]


def main() -> None:
    ap = argparse.ArgumentParser(description="AI startup check (see module docstring).")
    ap.add_argument("--sample", type=int, default=20, help="random sample size (ignored with --group)")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--group", choices=["newcomers"], help="check a defined group instead of a random sample")
    ap.add_argument("--model", default=MODEL, choices=sorted(PRICES))
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="free: count tokens and estimate cost")
    mode.add_argument("--run", action="store_true", help="PAID: call the Claude API")
    args = ap.parse_args()

    load_dotenv(ROOT / ".env")
    client = anthropic.Anthropic()
    conn = connect(DEFAULT_DB)
    sample = pick_group(conn, args.group) if args.group else pick_sample(conn, args.sample, args.seed)

    if args.dry_run:
        total_in = 0
        for org_id in sample:
            sources = build_sources(conn, org_id)
            count = client.messages.count_tokens(
                model=args.model, system=SYSTEM_PROMPT,
                output_config={"format": {"type": "json_schema", "schema": SCHEMA}},
                messages=[{"role": "user", "content": build_user_message(conn, org_id, sources)}])
            total_in += count.input_tokens
        price_in, price_out = PRICES[args.model]
        low_out, high_out = 1000 * len(sample), 3000 * len(sample)  # answer + thinking, per company
        print(f"{len(sample)} companies, model {args.model}, effort {EFFORT}")
        print(f"Input tokens (exact): {total_in:,}  -> ${total_in / 1e6 * price_in:.2f}")
        print(f"Output tokens (estimate {low_out:,}-{high_out:,}) -> "
              f"${low_out / 1e6 * price_out:.2f}-${high_out / 1e6 * price_out:.2f}")
        print(f"TOTAL estimate: ${total_in / 1e6 * price_in + low_out / 1e6 * price_out:.2f}"
              f"-${total_in / 1e6 * price_in + high_out / 1e6 * price_out:.2f}")
        return

    spent = 0.0
    for i, org_id in enumerate(sample, start=1):
        name = conn.execute("SELECT name FROM organisations WHERE org_id = ?", (org_id,)).fetchone()[0]
        try:
            rec = check_company(client, conn, org_id, args.model)
            spent += rec["cost_usd"]
            print(f"{i:2}/{len(sample)} {name[:45]:45} startup={rec['is_startup']:8} ai_core={rec['ai_core']:8} "
                  f"${rec['cost_usd']:.3f}")
        except (anthropic.APIError, RuntimeError, json.JSONDecodeError) as e:
            print(f"{i:2}/{len(sample)} {name[:45]:45} FAILED: {e}")
    print(f"\nTotal cost: ${spent:.2f}")
    sys.exit(0)


if __name__ == "__main__":
    main()
