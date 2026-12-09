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
from concurrent.futures import ThreadPoolExecutor, as_completed
import datetime as dt
import json
import random
import re
import sys

import anthropic
from dotenv import load_dotenv

from spinout_scout.db import DEFAULT_DB, ROOT, connect
from spinout_scout.quality import quarantine
from spinout_scout.quality.report import enforce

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
- basis: "stated" if a cited source says it directly; "inferred" if it is your own judgement from the sources.
- quote: a short verbatim quote (max 25 words) copied exactly, character for character, from a cited source, \
in its ORIGINAL language (do not translate German). Required whenever a stated reason relies on a web page. \
If you cannot quote exactly, leave quote empty and use basis "inferred".
- Do not use outside knowledge about the company, even if you recognise it.
- founded_year and spinout_of: fill only if a source states them explicitly, and give the exact sentence that \
states it as founded_quote / spinout_quote (the founding quote must contain the year). Otherwise use \
"unknown" / "" and leave the quote empty.
- Write in English, plainly, as for a busy investor."""

_REASON = {"type": "object", "additionalProperties": False, "required": ["text", "sources", "quote", "basis"],
           "properties": {"text": {"type": "string"}, "sources": {"type": "array", "items": {"type": "string"}},
                          "quote": {"type": "string"},
                          "basis": {"type": "string", "enum": ["stated", "inferred"]}}}
SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["what_they_do", "is_startup", "startup_reasons", "ai_core", "ai_reasons", "founded_year",
                 "founded_sources", "founded_quote", "spinout_of", "spinout_sources", "spinout_quote"],
    "properties": {
        "what_they_do": _REASON,
        "is_startup": {"type": "string", "enum": ["yes", "no", "unclear"]},
        "startup_reasons": {"type": "array", "items": _REASON},
        "ai_core": {"type": "string", "enum": ["yes", "no", "unclear"]},
        "ai_reasons": {"type": "array", "items": _REASON},
        "founded_year": {"type": "string"},
        "founded_sources": {"type": "array", "items": {"type": "string"}},
        "founded_quote": {"type": "string"},
        "spinout_of": {"type": "string"},
        "spinout_sources": {"type": "array", "items": {"type": "string"}},
        "spinout_quote": {"type": "string"},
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


def _clean_quote(q: str) -> str:
    return (q or "").strip().strip('"„“”«»')


def quote_found(quote: str, cited: list[str], sources: dict[str, dict]) -> bool:
    """True if the quote appears word for word (ignoring spacing and case) in one of the cited sources."""
    q = _norm(_clean_quote(quote))
    return bool(q) and any(q in _norm(sources[s]["text"]) for s in cited if s in sources)


# "founded in 2011", "established 2020": a founding year stated inside a reason (D55)
FOUNDING_CLAIM = re.compile(r"\b(?:founded|established|incorporated|set up)\b[^.]{0,20}?\b((?:19|20)\d\d)\b(?!\s+or later)", re.I)  # not our own rule text


def unsourced_founding_years(text: str, source_texts: list[str]) -> list[str]:
    """Founding years a statement claims that appear in none of the given source texts. Catches the AI
    slipping a fact from its own background knowledge into a judgement (Ecorobotix: "founded in 2011")."""
    return [y for y in FOUNDING_CLAIM.findall(text or "") if not any(y in t for t in source_texts)]


def reason_problems(reason: dict, sources: dict[str, dict]) -> list[str]:
    """Why a reason fails verification (empty list = verified)."""
    problems = [f"unknown source {s}" for s in reason["sources"] if s not in sources]
    for y in unsourced_founding_years(reason.get("text", ""), [sources[s]["text"] for s in reason["sources"]
                                                               if s in sources]):
        problems.append(f"founding year {y} is in none of the cited sources")
    if not reason["sources"]:
        problems.append("no source cited")
    if _clean_quote(reason.get("quote")) and not quote_found(reason["quote"], reason["sources"], sources):
        problems.append("quote not found in the cited source")
    if (reason.get("basis") == "stated" and any(s.startswith("W") for s in reason["sources"])
            and not _clean_quote(reason.get("quote"))):
        problems.append("stated web claim without a supporting quote")
    return problems


RULES_VERSION = 2  # 1 = answers produced before the 2026-11-17 rules (no quotes asked for founding years)


def validate(result: dict, sources: dict[str, dict], rules: int = RULES_VERSION) -> tuple[dict, list[dict]]:
    """Split the model's answer into verified content (kept) and failed statements (for quarantine).

    Nothing that fails reaches the app: failed reasons are removed, a failed founding year or spin-out claim
    becomes "unknown". The verdicts (is_startup / ai_core) are judgements and are always marked inferred."""
    clean, failed = dict(result), []
    problems = reason_problems(result["what_they_do"], sources)
    if problems:
        failed.append({"field": "what_they_do", "statement": result["what_they_do"], "problems": problems})
        clean["what_they_do"] = None
    for key in ("startup_reasons", "ai_reasons"):
        kept = []
        for r in result[key]:
            problems = reason_problems(r, sources)
            if problems:
                failed.append({"field": key, "statement": r, "problems": problems})
            else:
                kept.append({**r, "status": "verified"})
        clean[key] = kept
    if result["founded_year"] not in ("", "unknown"):
        ok = (quote_found(result.get("founded_quote", ""), result["founded_sources"], sources)
              and result["founded_year"] in result.get("founded_quote", ""))
        if not ok:
            failed.append({"field": "founded_year", "statement": {k: result.get(k) for k in
                           ("founded_year", "founded_sources", "founded_quote")},
                           "problems": ["founding year not backed by a verbatim quote containing the year"]})
            clean.update(founded_year="unknown", founded_sources=[], founded_quote="")
    if result["spinout_of"]:
        if not quote_found(result.get("spinout_quote", ""), result["spinout_sources"], sources):
            failed.append({"field": "spinout_of", "statement": {k: result.get(k) for k in
                           ("spinout_of", "spinout_sources", "spinout_quote")},
                           "problems": ["spin-out claim not backed by a verbatim quote"]})
            clean.update(spinout_of="", spinout_sources=[], spinout_quote="")
    n_total = 1 + len(result["startup_reasons"]) + len(result["ai_reasons"]) \
        + (result["founded_year"] not in ("", "unknown")) + bool(result["spinout_of"])
    clean["verification"] = {"statements": n_total, "verified": n_total - len(failed), "quarantined": len(failed),
                             "rules": rules}
    clean["verdict_basis"] = "inferred"
    clean["source_map"] = {k: {"url": v["url"], "kind": v["kind"]} for k, v in sources.items()}
    return clean, failed


def store_result(conn, org_id: str, model: str, checked_at: str, clean: dict, failed: list[dict],
                 input_tokens: int, output_tokens: int, cost: float) -> dict:
    """Save the verified answer; put every failed statement in quarantine (replacing earlier entries)."""
    conn.execute("DELETE FROM quarantine WHERE source_table = 'startup_checks' AND record_key = ?", (org_id,))
    for f in failed:
        quarantine(conn, "startup_checks", org_id, f"{f['field']}: {'; '.join(f['problems'])}", f["statement"])
    record = dict(org_id=org_id, model=model, checked_at=checked_at, is_startup=clean["is_startup"],
                  ai_core=clean["ai_core"], one_line=(clean["what_they_do"] or {}).get("text", ""),
                  result_json=json.dumps(clean, ensure_ascii=False), input_tokens=input_tokens,
                  output_tokens=output_tokens, cost_usd=cost)
    conn.execute("INSERT OR REPLACE INTO startup_checks VALUES (:org_id, :model, :checked_at, :is_startup, "
                 ":ai_core, :one_line, :result_json, :input_tokens, :output_tokens, :cost_usd)", record)
    conn.commit()
    return record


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
    clean, failed = validate(json.loads(text), sources)
    usage = response.usage
    return store_result(conn, org_id, response.model, dt.datetime.now().isoformat(timespec="seconds"), clean,
                        failed, usage.input_tokens, usage.output_tokens,
                        cost_usd(model, usage.input_tokens, usage.output_tokens))


def revalidate_stored(conn) -> tuple[int, int]:
    """Apply today's (stricter) rules to answers already paid for: no API call. Older answers have no quotes
    for founding years and no stated/inferred basis, so their founding years go to quarantine and their
    reasons are marked basis 'unrated'. Returns (companies, statements quarantined)."""
    n_q = 0
    rows = conn.execute("SELECT org_id, model, checked_at, result_json, input_tokens, output_tokens, cost_usd "
                        "FROM startup_checks").fetchall()
    for r in rows:
        res = json.loads(r["result_json"])
        if res.get("verification"):
            if "rules" not in res["verification"]:  # re-checked before rule versions were recorded
                res["verification"]["rules"] = 1
                conn.execute("UPDATE startup_checks SET result_json = ? WHERE org_id = ? AND model = ?",
                             (json.dumps(res, ensure_ascii=False), r["org_id"], r["model"]))
                conn.commit()
            continue  # already re-checked
        for key in ("startup_reasons", "ai_reasons"):
            res[key] = [{k: v for k, v in x.items() if k not in ("status", "problems")} | {"basis": x.get("basis", "unrated")}
                        for x in res[key]]
        if res.get("what_they_do"):
            res["what_they_do"] = {k: v for k, v in res["what_they_do"].items() if k not in ("status", "problems")}
            res["what_they_do"].setdefault("basis", "unrated")
        res.setdefault("founded_quote", "")
        res.setdefault("spinout_quote", "")
        clean, failed = validate(res, build_sources(conn, r["org_id"]), rules=1)
        n_q += len(failed)
        store_result(conn, r["org_id"], r["model"], r["checked_at"], clean, failed, r["input_tokens"],
                     r["output_tokens"], r["cost_usd"])
    return len(rows), n_q


def pick_sample(conn, n: int, seed: int) -> list[str]:
    """A reproducible random sample of AI seed-list companies whose homepage we could read."""
    ids = [r[0] for r in conn.execute("""
        SELECT DISTINCT c.org_id FROM candidates c JOIN pages p ON p.org_id = c.org_id
        WHERE c.university_linked AND c.recent AND c.ai_tagged AND p.kind = 'home' AND p.status = 'ok'
        ORDER BY c.org_id""")]
    return random.Random(seed).sample(ids, min(n, len(ids)))


def pick_group(conn, group: str) -> list[str]:
    """'newcomers': AI seed-list companies with a readable homepage that are newcomers (first EU project
    2020+) or EIC Accelerator winners and have not been checked yet (DECISIONS D26).
    'remaining': every AI seed-list company with a readable homepage that has not been checked yet (D42)."""
    assert group in ("newcomers", "remaining", "legacy")
    if group == "legacy":  # D49: answers made under the first, looser rules, checked again under today's
        return [r[0] for r in conn.execute("""
            SELECT sc.org_id FROM startup_checks sc
            JOIN pages p ON p.org_id = sc.org_id AND p.kind = 'home' AND p.status = 'ok'
            WHERE sc.checked_at = (SELECT MAX(checked_at) FROM startup_checks s2 WHERE s2.org_id = sc.org_id)
              AND COALESCE(json_extract(sc.result_json, '$.verification.rules'), 1) < 2
            GROUP BY sc.org_id ORDER BY sc.org_id""")]
    if group == "remaining":
        return [r[0] for r in conn.execute("""
            SELECT DISTINCT c.org_id FROM candidates c JOIN pages p ON p.org_id = c.org_id
            WHERE c.university_linked AND c.recent AND c.ai_tagged AND p.kind = 'home' AND p.status = 'ok'
              AND c.org_id NOT IN (SELECT org_id FROM startup_checks)
            ORDER BY c.org_id""")]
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
    ap.add_argument("--group", choices=["newcomers", "remaining", "legacy"],
                    help="check a defined group instead of a random sample")
    ap.add_argument("--limit", type=int, help="only the first N of the group (a pilot before the full run)")
    ap.add_argument("--model", default=MODEL, choices=sorted(PRICES))
    ap.add_argument("--workers", type=int, default=4, help="companies checked in parallel (same cost)")
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="free: count tokens and estimate cost")
    mode.add_argument("--run", action="store_true", help="PAID: call the Claude API")
    mode.add_argument("--revalidate", action="store_true", help="free: re-check stored answers under current rules")
    args = ap.parse_args()

    conn = connect(DEFAULT_DB)
    if args.revalidate:
        n, n_q = revalidate_stored(conn)
        print(f"Re-checked {n} stored answers under the current rules: {n_q} statements moved to quarantine.")
        return
    load_dotenv(ROOT / ".env")
    client = anthropic.Anthropic()
    sample = pick_group(conn, args.group) if args.group else pick_sample(conn, args.sample, args.seed)
    sample = sample[:args.limit] if args.limit else sample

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

    enforce(conn, "pre-flight check before a paid run")  # never pay to process data that fails quality checks
    names = {o: conn.execute("SELECT name FROM organisations WHERE org_id = ?", (o,)).fetchone()[0] for o in sample}

    def run_one(org_id: str) -> dict:
        # each worker thread gets its own database connection; SQLite waits (up to 60 s) if another is writing
        c = connect(DEFAULT_DB)
        c.execute("PRAGMA busy_timeout = 60000")
        try:
            return check_company(client, c, org_id, args.model)
        finally:
            c.close()

    spent, done = 0.0, 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:  # same cost, just less waiting
        futures = {pool.submit(run_one, o): o for o in sample}
        for fut in as_completed(futures):
            done += 1
            name = names[futures[fut]]
            try:
                rec = fut.result()
                spent += rec["cost_usd"]
                print(f"{done:2}/{len(sample)} {name[:45]:45} startup={rec['is_startup']:8} "
                      f"ai_core={rec['ai_core']:8} ${rec['cost_usd']:.3f}", flush=True)
            except (anthropic.APIError, RuntimeError, json.JSONDecodeError) as e:
                print(f"{done:2}/{len(sample)} {name[:45]:45} FAILED: {e}", flush=True)
    print(f"\nTotal cost: ${spent:.2f}")
    enforce(conn, "startup check")


if __name__ == "__main__":
    main()
