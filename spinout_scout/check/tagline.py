"""Short one-liners for the app's list: the verified description reworded into ~10 plain words (D41).

    .venv\\Scripts\\python.exe -m spinout_scout.check.tagline --dry-run   # free: exact token count + cost
    .venv\\Scripts\\python.exe -m spinout_scout.check.tagline --run       # PAID: calls the Claude API

The AI only rewords: its input is the company description that already passed the source check, and
nothing else. Code then rejects any one-liner that brings in something the description doesn't say:
a number or a name that isn't in it, or more than 12 words. Rejected ones go to quarantine and the app
keeps showing the description's first sentence instead.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import datetime as dt
import json
import re

import anthropic
from dotenv import load_dotenv

from spinout_scout.check.startup import PRICES, cost_usd
from spinout_scout.db import DEFAULT_DB, ROOT, connect
from spinout_scout.quality import quarantine
from spinout_scout.quality.report import enforce

MODEL = "claude-sonnet-5-5"  # plenty for rewording; Opus would cost about twice as much
EFFORT = "low"
MAX_WORDS = 12

SYSTEM_PROMPT = """You write the one-line description shown next to a company's name in a list that \
venture capital analysts scan quickly.

Rewrite the company description in the user message as ONE plain-English line of at most 10 words that \
says what the company does or sells, so a non-expert gets it at a glance.

Rules:
- Use ONLY what the description says. Add no facts, numbers, names, customers or claims.
- Do not start with the company's name. Start with a verb ("Builds", "Sells", "Tests", ...).
- No hype words (leading, revolutionary, cutting-edge, innovative) and no full stop at the end.
- Prefer everyday words over jargon: "AI that reads tissue samples", not "computational pathology"."""

SCHEMA = {"type": "object", "properties": {"tagline": {"type": "string"}},
          "required": ["tagline"], "additionalProperties": False}

ALLOWED_CAPS = {"ID", "IT", "UI", "AR", "VR", "IoT", "SaaS", "AI", "EU", "IT", "IoT", "ML", "3D", "2D", "CO2", "B2B", "SaaS", "API", "APIs", "LLM", "LLMs"}

# a country adjective is fine when the description names the country
DEMONYMS = {"Swiss": ("switzerland", "swiss"), "German": ("germany", "german"), "Austrian": ("austria", "austrian"),
            "European": ("europe", "european"), "Zurich": ("zurich", "zürich")}


def tagline_problems(tagline: str, description: str) -> list[str]:
    """Why a one-liner can't be shown (empty list = fine). Guards against new facts, not against style."""
    problems = []
    words = tagline.split()
    if not words:
        return ["empty"]
    if len(words) > MAX_WORDS:
        problems.append(f"{len(words)} words (max {MAX_WORDS})")
    source = description.lower()
    for num in re.findall(r"\d[\d.,]*", tagline):
        if num.rstrip(".,") not in description:
            problems.append(f"number not in the description: {num}")
    for word in words[1:]:  # the first word is capitalised anyway
        w = re.sub(r"['’]s$", "", word.strip(".,;:()\"'’–-"))  # IT's -> IT
        if not w or w in ALLOWED_CAPS or (w.endswith("s") and w[:-1] in ALLOWED_CAPS):  # IDs, APIs
            continue
        if any(alt in source for alt in DEMONYMS.get(w, ())):  # Swiss <- Switzerland
            continue
        # 'EU-funded' is 'EU' + 'funded': judge each part, so an allowed acronym in a compound passes
        if w[:1].isupper() and w not in ALLOWED_CAPS and w.lower() not in source and \
                not all(p in ALLOWED_CAPS or not p[:1].isupper() or p.lower() in source for p in w.split("-")):
            problems.append(f"name not in the description: {w}")
    return problems


def targets(conn) -> list[tuple[str, str]]:
    """(org_id, verified description) for every checked company whose one-liner is missing or out of date."""
    return [(r["org_id"], r["one_line"]) for r in conn.execute("""
        SELECT sc.org_id, sc.one_line FROM startup_checks sc
        WHERE sc.checked_at = (SELECT MAX(checked_at) FROM startup_checks s2 WHERE s2.org_id = sc.org_id)
          AND COALESCE(sc.one_line, '') <> ''
          AND NOT EXISTS (SELECT 1 FROM taglines t WHERE t.org_id = sc.org_id AND t.based_on = sc.one_line)
        ORDER BY sc.org_id""")]


def request(description: str) -> dict:
    return dict(system=SYSTEM_PROMPT, messages=[{"role": "user", "content": f"Company description:\n{description}"}])


def make_tagline(client: anthropic.Anthropic, conn, org_id: str, description: str, model: str) -> dict:
    response = client.messages.create(
        model=model, max_tokens=1000,
        output_config={"effort": EFFORT, "format": {"type": "json_schema", "schema": SCHEMA}},
        **request(description))
    if response.stop_reason in ("refusal", "max_tokens"):
        raise RuntimeError(f"no usable answer ({response.stop_reason})")
    text = next(b.text for b in response.content if b.type == "text")
    tagline = json.loads(text)["tagline"].strip().rstrip(".")
    usage = response.usage
    rec = dict(org_id=org_id, tagline=tagline, based_on=description, model=response.model,
               made_at=dt.datetime.now().isoformat(timespec="seconds"), input_tokens=usage.input_tokens,
               output_tokens=usage.output_tokens, cost_usd=cost_usd(model, usage.input_tokens, usage.output_tokens))
    problems = tagline_problems(tagline, description)
    if problems:
        quarantine(conn, "taglines", org_id, "; ".join(problems), rec)
    else:
        conn.execute("INSERT OR REPLACE INTO taglines VALUES (:org_id, :tagline, :based_on, :model, :made_at, "
                     ":input_tokens, :output_tokens, :cost_usd)", rec)
    conn.commit()
    return rec | {"problems": problems}


def main() -> None:
    ap = argparse.ArgumentParser(description="Short one-liners for the app's list (see module docstring).")
    ap.add_argument("--model", default=MODEL, choices=sorted(PRICES))
    ap.add_argument("--workers", type=int, default=4)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="free: count tokens and estimate cost")
    mode.add_argument("--run", action="store_true", help="PAID: call the Claude API")
    args = ap.parse_args()

    conn = connect(DEFAULT_DB)
    todo = targets(conn)
    load_dotenv(ROOT / ".env")
    client = anthropic.Anthropic()
    price_in, price_out = PRICES[args.model]

    if args.dry_run:
        total_in = sum(client.messages.count_tokens(
            model=args.model, output_config={"format": {"type": "json_schema", "schema": SCHEMA}},
            **request(desc)).input_tokens for _, desc in todo)
        low_out, high_out = 30 * len(todo), 300 * len(todo)  # the line itself, up to some brief thinking
        print(f"{len(todo)} companies, model {args.model}, effort {EFFORT}")
        print(f"Input tokens (exact): {total_in:,}  -> ${total_in / 1e6 * price_in:.3f}")
        print(f"Output tokens (estimate {low_out:,}-{high_out:,}) -> "
              f"${low_out / 1e6 * price_out:.3f}-${high_out / 1e6 * price_out:.3f}")
        print(f"TOTAL estimate: ${total_in / 1e6 * price_in + low_out / 1e6 * price_out:.3f}"
              f"-${total_in / 1e6 * price_in + high_out / 1e6 * price_out:.3f}")
        return

    enforce(conn, "pre-flight check before a paid run")

    def run_one(item):
        c = connect(DEFAULT_DB)
        c.execute("PRAGMA busy_timeout = 60000")
        try:
            return make_tagline(client, c, *item, args.model)
        finally:
            c.close()

    spent = 0.0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(run_one, item): item[0] for item in todo}
        for i, fut in enumerate(as_completed(futures), start=1):
            try:
                rec = fut.result()
                spent += rec["cost_usd"]
                flag = f"  QUARANTINED: {'; '.join(rec['problems'])}" if rec["problems"] else ""
                print(f"{i:2}/{len(todo)} {rec['tagline']}{flag}", flush=True)
            except (anthropic.APIError, RuntimeError, json.JSONDecodeError, KeyError) as e:
                print(f"{i:2}/{len(todo)} {futures[fut]} FAILED: {e}", flush=True)
    print(f"\nTotal cost: ${spent:.3f}")
    enforce(conn, "one-liners")


if __name__ == "__main__":
    main()
