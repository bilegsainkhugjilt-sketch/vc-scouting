"""An independent verification pack: a random sample of the tool's output for an outside checker (D45).

    .venv\\Scripts\\python.exe -m spinout_scout.quality.verify_pack build            # writes the pack
    .venv\\Scripts\\python.exe -m spinout_scout.quality.verify_pack score answers.csv  # scores the answers

The checker can be a person or another AI model. It gets two things:
  Part A: 30 statements the tool shows (with their quotes and source links): does the source support it?
  Part B: 15 companies WITHOUT our verdicts: is it a startup, is AI at the core, is this its website?
Our own answers go in a separate answer key that the checker must not see. The sample is random with a
fixed seed (anyone can reproduce it), the Part B companies are a mix of shortlisted, rejected and
unclear, and no Part B company appears in Part A, so Part A can't give away a Part B verdict.
"""
import argparse
import csv
import datetime as dt
import json
import random
import sys
from pathlib import Path

from spinout_scout.db import DEFAULT_DB, ROOT, connect
from spinout_scout.present import COUNTRY_NAMES, brand_name, pretty_name

SEED = 2026
N_STATEMENTS = 30
COMPANY_MIX = {"shortlisted": 6, "rejected": 5, "unclear": 4}  # 15 companies
SOURCE_NAMES = {"cordis": "EU record (CORDIS)", "web_home": "company homepage", "web_about": "company about page"}

DEFINITIONS = """\
- **Startup**: a young, independent, product-driven company aiming to grow fast and plausibly fundable by
  venture capital. NOT a startup: a consultancy, a research or engineering services firm, a grant-writing or
  project-management office, a subsidiary or branch of a larger group, a non-profit or association, or an
  established small business selling services.
- **AI at the core**: AI or machine learning is central to the company's *own* product or value proposition.
  Taking part in an EU research project that mentions AI is not enough.
- Answer **unclear** when the sources don't settle it. Unclear is a good answer; a guess is not."""


def cell(text: str) -> str:
    """Safe inside a Markdown table cell: one line, no column separators."""
    return " ".join((text or "").split()).replace("|", "/")


def verdict(is_startup: str, ai_core: str) -> str:
    if is_startup == "yes" and ai_core == "yes":
        return "shortlisted"
    return "rejected" if "no" in (is_startup, ai_core) else "unclear"


def load_checks(conn) -> list[dict]:
    """Latest check per AI seed-list company, current rules only (the 20 legacy trial answers are left out)."""
    rows = conn.execute("""
        SELECT o.org_id, o.name, o.city, o.country, sc.one_line, sc.result_json, sc.checked_at
        FROM candidates c JOIN organisations o USING (org_id)
        JOIN startup_checks sc ON sc.org_id = o.org_id AND sc.checked_at =
             (SELECT MAX(checked_at) FROM startup_checks s2 WHERE s2.org_id = o.org_id)
        WHERE c.university_linked AND c.recent AND c.ai_tagged ORDER BY o.org_id""").fetchall()
    out = []
    for r in rows:
        res = json.loads(r["result_json"])
        if (res.get("verification") or {}).get("rules", 1) < 2:
            continue
        out.append(dict(org_id=r["org_id"], name=brand_name(r["name"], r["one_line"]), legal=pretty_name(r["name"]),
                        city=pretty_name(r["city"]), country=COUNTRY_NAMES.get(r["country"], r["country"]),
                        res=res, read_on=str(r["checked_at"])[:10],
                        verdict=verdict(res["is_startup"], res["ai_core"])))
    return out


def statements(c: dict) -> list[dict]:
    """Every statement the tool shows for one company, with its quote and source links."""
    res, smap = c["res"], c["res"].get("source_map", {})

    def srcs(ids):
        seen, out = set(), []
        for i in ids or []:
            s = smap.get(i)
            if s and s["url"] not in seen:
                seen.add(s["url"])
                out.append((SOURCE_NAMES.get(s.get("kind"), "source"), s["url"]))
        return out

    items = []
    if res.get("what_they_do"):
        w = res["what_they_do"]
        items.append(("What it does", w["text"], w.get("basis", ""), w.get("quote", ""), srcs(w["sources"])))
    for key, label in (("startup_reasons", "Startup reason"), ("ai_reasons", "AI reason")):
        for r in res.get(key, []):
            items.append((label, r["text"], r.get("basis", ""), r.get("quote", ""), srcs(r["sources"])))
    if res.get("founded_year") not in (None, "", "unknown") and res.get("founded_quote"):
        items.append(("Founding year", f"Founded in {res['founded_year']}.", "stated", res["founded_quote"],
                      srcs(res.get("founded_sources"))))
    if res.get("spinout_of") and res.get("spinout_quote"):
        items.append(("Spin-out", f"Spun out of {res['spinout_of']}.", "stated", res["spinout_quote"],
                      srcs(res.get("spinout_sources"))))
    return [dict(org_id=c["org_id"], company=c["name"], kind=k, text=t, basis=b or "stated", quote=q,
                 sources=s, read_on=c["read_on"]) for k, t, b, q, s in items if s]


def pick(checks: list[dict], seed: int = SEED) -> tuple[list[dict], list[dict]]:
    """(Part A statements, Part B companies): random with a fixed seed, no company in both parts."""
    rnd = random.Random(seed)
    part_b = []
    for group, n in COMPANY_MIX.items():
        pool = [c for c in checks if c["verdict"] == group]
        part_b += rnd.sample(pool, min(n, len(pool)))
    rnd.shuffle(part_b)  # don't list them grouped by verdict
    taken = {c["org_id"] for c in part_b}
    pool = [s for c in checks if c["org_id"] not in taken for s in statements(c)]
    rnd.shuffle(pool)
    part_a, per_company = [], {}
    for s in pool:  # at most 2 statements per company, so the sample covers many companies
        if per_company.get(s["org_id"], 0) < 2:
            part_a.append(s)
            per_company[s["org_id"]] = per_company.get(s["org_id"], 0) + 1
        if len(part_a) == N_STATEMENTS:
            break
    return part_a, part_b


def company_links(conn, c: dict) -> dict:
    smap = c["res"].get("source_map", {})
    site = next((v["url"] for v in smap.values() if v.get("kind") == "web_home"), "")
    eu = [r[0] for r in conn.execute("""SELECT DISTINCT source_url FROM evidence WHERE org_id = ?
        AND claim_type IN ('eic_accelerator', 'eu_grant') ORDER BY claim_type LIMIT 2""", (c["org_id"],))]
    return dict(website=site, eu=eu)


def write_pack(conn, out_dir: Path, seed: int = SEED) -> Path:
    checks = load_checks(conn)
    part_a, part_b = pick(checks, seed)
    out_dir.mkdir(parents=True, exist_ok=True)
    today = dt.date.today().isoformat()

    def link_list(sources):
        return "<br>".join(f"[{name}]({url})" for name, url in sources)

    lines = [
        f"# scoured.: independent verification pack ({today})", "",
        "**scoured.** is a student-built AI tool that screens research-backed AI companies in Germany, Austria "
        "and Switzerland, using EU research-grant records (CORDIS) and each company's own website. "
        "An AI model (Claude) read those sources and wrote the statements and verdicts below. "
        "**You are the independent checker.** Please be strict: the point is to find out how often the tool "
        "is right, not to confirm it.", "",
        "## Ground rules", "",
        "1. **Open the links.** Judge only from what the linked pages actually say.",
        "2. If a link doesn't open, or the page has clearly changed since the date we read it, answer "
        "`couldnt_open`. **Don't guess.**",
        "3. Quotes may be in German: they were copied from the original page. Use your browser's find "
        "(Ctrl+F) to look for them.",
        "4. Answer every item, and add a one-line note whenever you answer anything other than `yes`.",
        f"5. The sample was drawn at random (seed {seed}) from the {len(checks)} companies the tool checked under "
        "its current rules (20 early trial answers made under looser rules are left out), not hand-picked.",
        "6. Websites change. Each statement shows the date we read the page; judge against what the page "
        "says, and note it if the page has obviously changed since.", "",
        f"## Part A: {len(part_a)} statements. Does the source support it?", "",
        "For each statement, open the source(s) and answer:",
        "- `yes`: the source says this, or (for *inferred* statements) it is a fair conclusion from the source",
        "- `partly`: part of it is right, part isn't supported",
        "- `no`: the source doesn't support it, or contradicts it",
        "- `couldnt_open`: you couldn't check it", "",
        "| ID | Company | Statement | Type | Quote from the source | Source(s) | Read on |",
        "|---|---|---|---|---|---|---|",
    ]
    for i, s in enumerate(part_a, start=1):
        quote = cell(s["quote"]) or "–"
        lines.append(f"| A{i:02d} | {cell(s['company'])} | {cell(s['text'])} | {s['basis']} | "
                     f"{quote} | {link_list(s['sources'])} | {s['read_on']} |")
    lines += [
        "", f"## Part B: {len(part_b)} companies. Your own verdict", "",
        "These companies are given **without** the tool's verdicts. Judge each one yourself, like a VC analyst "
        "doing a first screen. Use the links below and, if needed, a normal web search (the company's "
        "Impressum or legal page often shows founding details and owners).", "",
        DEFINITIONS, "",
        "For each company answer: `website_correct` (is the linked website really this company's own? yes / no), "
        "`is_startup` (yes / no / unclear) and `ai_core` (yes / no / unclear), plus a one-line reason with the "
        "link you relied on.", "",
        "| ID | Company (legal name) | Location | Website | EU research records |",
        "|---|---|---|---|---|",
    ]
    for i, c in enumerate(part_b, start=1):
        links = company_links(conn, c)
        site = f"[{links['website'].split('//')[-1].strip('/')}]({links['website']})" if links["website"] else "none found"
        eu = "<br>".join(f"[record {k + 1}]({u})" for k, u in enumerate(links["eu"])) or "–"
        name = c["legal"] if c["name"].lower() == c["legal"].lower() else f"{c['name']} ({c['legal']})"
        lines.append(f"| B{i:02d} | {cell(name)} | {c['city']}, {c['country']} | {site} | {eu} |")
    lines += [
        "", "## How to return your answers", "",
        "Reply with **one CSV block in exactly this format**: one line per ID, same IDs, no extra columns. "
        "For Part A fill `supported`; for Part B fill the other three; leave the rest empty. "
        "Put each note in double quotes if it contains a comma.", "",
        "```csv", "id,supported,website_correct,is_startup,ai_core,note",
        *[f"A{i:02d},,,,," for i in range(1, len(part_a) + 1)],
        *[f"B{i:02d},,,,," for i in range(1, len(part_b) + 1)],
        "```", "",
    ]
    pack = out_dir / "verification_pack.md"
    pack.write_text("\n".join(lines), encoding="utf-8")

    # our answers: kept apart, never shown to the checker
    with (out_dir / "answer_key_DO_NOT_SHARE.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "org_id", "company", "tool_claim", "tool_is_startup", "tool_ai_core", "tool_verdict",
                    "tool_website"])
        for i, s in enumerate(part_a, start=1):
            w.writerow([f"A{i:02d}", s["org_id"], s["company"], "supported", "", "", "", ""])
        for i, c in enumerate(part_b, start=1):
            w.writerow([f"B{i:02d}", c["org_id"], c["name"], "", c["res"]["is_startup"], c["res"]["ai_core"],
                        c["verdict"], company_links(conn, c)["website"]])
    return pack


def score(answers_path: Path, key_path: Path) -> str:
    """Compare a checker's answers with the answer key; returns a plain-text report."""
    keep_case = {"company", "note", "tool_website"}

    def rows(path):
        with path.open(encoding="utf-8-sig") as f:
            return {r["id"].strip().lower(): {k: (v or "").strip() if k in keep_case else (v or "").strip().lower()
                                              for k, v in r.items()} for r in csv.DictReader(f)}
    ans, key = rows(answers_path), rows(key_path)
    out = []
    a_ids = sorted(i for i in key if i.startswith("a"))
    a_vals = [ans.get(i, {}).get("supported", "") for i in a_ids]
    checked = [v for v in a_vals if v in ("yes", "partly", "no")]
    yes, partly, no = (checked.count(x) for x in ("yes", "partly", "no"))
    out.append(f"Part A, statements: {yes} supported, {partly} partly, {no} not supported "
               f"(of {len(checked)} the checker could open; {len(a_ids) - len(checked)} not checked)")
    if checked:
        out.append(f"  Supported rate: {yes / len(checked):.0%} (counting 'partly' as half: "
                   f"{(yes + partly / 2) / len(checked):.0%})")
    b_ids = sorted(i for i in key if i.startswith("b"))
    for field in ("is_startup", "ai_core"):
        pairs = [(key[i][f"tool_{field}"], ans.get(i, {}).get(field, "")) for i in b_ids]
        pairs = [(t, h) for t, h in pairs if h in ("yes", "no", "unclear")]
        agree = sum(t == h for t, h in pairs)
        out.append(f"Part B, {field}: agreed on {agree} of {len(pairs)}")
    tool_v = [key[i]["tool_verdict"] for i in b_ids]
    their_v = [verdict(ans.get(i, {}).get("is_startup", ""), ans.get(i, {}).get("ai_core", "")) for i in b_ids]
    out.append(f"Part B, shortlist decision (startup AND AI core): agreed on "
               f"{sum((t == 'shortlisted') == (h == 'shortlisted') for t, h in zip(tool_v, their_v))} of {len(b_ids)}")
    web = [ans.get(i, {}).get("website_correct", "") for i in b_ids if key[i]["tool_website"]]
    out.append(f"Part B, websites confirmed: {web.count('yes')} of {len([w for w in web if w in ('yes', 'no')])}")
    out.append("\nDisagreements to review by hand (the checker can be wrong too):")
    for i in a_ids:
        a = ans.get(i, {})
        if a.get("supported") in ("partly", "no"):
            out.append(f"  {i.upper()} {key[i]['company']}: {a['supported']}: {a.get('note', '')}")
    for i in b_ids:
        a, k = ans.get(i, {}), key[i]
        if (a.get("is_startup"), a.get("ai_core")) != (k["tool_is_startup"], k["tool_ai_core"]):
            out.append(f"  {i.upper()} {k['company']}: tool {k['tool_is_startup']}/{k['tool_ai_core']}, "
                       f"checker {a.get('is_startup', '?')}/{a.get('ai_core', '?')}: {a.get('note', '')}")
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser(description="Independent verification pack (see module docstring).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--seed", type=int, default=SEED)
    s = sub.add_parser("score")
    s.add_argument("answers", type=Path)
    s.add_argument("--dir", type=Path, default=None)
    args = ap.parse_args()
    base = ROOT / "reports" / "verification"
    if args.cmd == "build":
        out = base / dt.date.today().isoformat()
        n = 2
        while (out / "answer_key_DO_NOT_SHARE.csv").exists():  # never overwrite an earlier round's answer key
            out = base / f"{dt.date.today().isoformat()}-round{n}"
            n += 1
        print(f"Wrote {write_pack(connect(DEFAULT_DB), out, args.seed)}")
        print(f"Answer key (don't share with the checker): {out / 'answer_key_DO_NOT_SHARE.csv'}")
    else:
        folder = args.dir or sorted(p for p in base.iterdir() if p.is_dir())[-1]
        sys.stdout.reconfigure(encoding="utf-8")
        print(score(args.answers, folder / "answer_key_DO_NOT_SHARE.csv"))


if __name__ == "__main__":
    main()
