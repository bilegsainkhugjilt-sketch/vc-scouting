"""Backtest results (plan 1.6-1.7): the only module that joins rankings and outcomes. Free, no API calls.

    .venv\\Scripts\\python.exe -m spinout_scout.backtest.evaluate        # writes reports/backtest_<date>.md

A company is a POSITIVE for cutoff T when a verified equity round is dated after T and at most 18 months later
(D58). A round dated by year only counts when that whole year lies inside the window, else it is reported as
"date unclear". When Jun's hand-check file exists (backtest/hand_check.csv, column ok = yes/no), rounds Jun
rejected are dropped and the report says the numbers are hand-checked.

Metrics per cutoff and method: precision@k (share of the top k that raised), lift@k (precision divided by the
base rate of the random sample), with bootstrap 95% intervals (5,000 resamples, fixed seed).
"""
import csv
import datetime as dt
import re
import sqlite3

import numpy as np
import pandas as pd

from spinout_scout.backtest.labels import CUTOFFS, OUTCOMES_DB, OUT_DIR, RANDOM_N, TOP_K, WINDOW_MONTHS
from spinout_scout.backtest.score import RANKINGS, SCORE_VERSION, random_sample
from spinout_scout.backtest.universe import features
from spinout_scout.db import DEFAULT_DB, ROOT, connect
from spinout_scout.present import pretty_name

HAND_CHECK = OUT_DIR / "hand_check.csv"
NOT_EQUITY = re.compile(r"grant|loan|prize|award|acqui|ipo|debt|subsid|crowdfund", re.I)
KS = (10, 25, 50)
BOOT, SEED = 5000, 2026


def window_end(cutoff: str) -> str:
    d = dt.date.fromisoformat(cutoff)
    m = d.month + WINDOW_MONTHS
    return dt.date(d.year + (m - 1) // 12, (m - 1) % 12 + 1, 28).strftime("%Y-%m")


def window_start(cutoff: str) -> str:
    """First month that counts: the month after the cutoff."""
    d = dt.date.fromisoformat(cutoff)
    return f"{d.year + d.month // 12}-{d.month % 12 + 1:02d}"


def in_window(date: str, cutoff: str) -> bool | None:
    """True / False, or None when a year-only date straddles the window edge."""
    start, end = cutoff[:7], window_end(cutoff)
    if re.fullmatch(r"\d{4}-\d\d", date):
        return start < date <= end
    year = date[:4]
    if f"{year}-01" > start and f"{year}-12" <= end:
        return True
    if f"{year}-12" <= start or f"{year}-01" > end:
        return False
    return None


def hand_checked() -> dict[tuple, bool]:
    if not HAND_CHECK.exists():
        return {}
    with HAND_CHECK.open(encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh) if (r.get("ok") or "").strip().lower() in ("yes", "no")]
    return {(r["org_id"], r["date"], r["url"]): r["ok"].strip().lower() == "yes" for r in rows}


def outcomes() -> tuple[pd.DataFrame, set[str], dict]:
    out = sqlite3.connect(OUTCOMES_DB)
    searched = {r[0] for r in out.execute("SELECT org_id FROM searched")}
    rounds = pd.read_sql_query("SELECT * FROM rounds WHERE verified = 1", out)
    rounds = rounds[~rounds["stage"].fillna("").str.contains(NOT_EQUITY)]
    checks = hand_checked()
    if checks:
        keep = [checks.get((r.org_id, r.date, r.url), True) for r in rounds.itertuples()]
        rounds = rounds[keep]
    return rounds, searched, checks


def positives(rounds: pd.DataFrame, cutoff: str) -> tuple[set[str], set[str]]:
    flags = [(r.org_id, in_window(r.date, cutoff)) for r in rounds.itertuples()]
    yes = {o for o, f in flags if f}
    unclear = {o for o, f in flags if f is None} - yes
    return yes, unclear


def boot_ci(top: np.ndarray, base: np.ndarray, rng) -> tuple:
    if not len(top) or not len(base):
        return (np.nan, np.nan), (np.nan, np.nan)
    p = rng.choice(top, (BOOT, len(top))).mean(1)
    b = rng.choice(base, (BOOT, len(base))).mean(1)
    lift = np.divide(p, b, out=np.full_like(p, np.nan), where=b > 0)
    l_ci = np.nanpercentile(lift, [2.5, 97.5]) if np.isfinite(lift).any() else (np.nan, np.nan)
    return np.percentile(p, [2.5, 97.5]), l_ci


def evaluate(conn) -> tuple[list[dict], dict]:
    rounds, searched, checks = outcomes()
    rng = np.random.default_rng(SEED)
    results, info = [], {"hand_checked": len(checks), "searched": len(searched)}
    for cutoff in CUTOFFS:
        f = features(conn, cutoff)
        yes, unclear = positives(rounds, cutoff)
        sample = random_sample(f, RANDOM_N)
        missing = [o for o in sample if o not in searched]
        base = np.array([o in yes for o in sample if o in searched], dtype=float)
        info[cutoff] = dict(universe=len(f), base_rate=base.mean() if len(base) else np.nan, base_n=len(base),
                            base_pos=int(base.sum()), unclear=len(unclear), missing=len(missing),
                            window=f"{window_start(cutoff)} to {window_end(cutoff)}")
        for method, rank in RANKINGS.items():
            order = [o for o in rank(f)[:TOP_K] if o in searched]
            for k in KS:
                top = np.array([o in yes for o in order[:k]], dtype=float)
                p_ci, l_ci = boot_ci(top, base, rng)
                prec = top.mean() if len(top) else np.nan
                rate = base.mean() if len(base) else np.nan
                lift = prec / rate if rate > 0 else np.nan
                results.append(dict(cutoff=cutoff, method=method, k=k, n=len(top), hits=int(top.sum()),
                                    precision=prec, p_lo=p_ci[0], p_hi=p_ci[1], lift=lift,
                                    l_lo=l_ci[0], l_hi=l_ci[1],
                                    names=[pretty_name(n) for n in names(conn, [o for o in order[:k] if o in yes])]))
    return results, info


def names(conn, ids):
    return [conn.execute("SELECT name FROM organisations WHERE org_id = ?", (o,)).fetchone()[0] for o in ids]


def pct(x):
    return "n/a" if x != x else f"{100 * x:.0f}%"


def num(x):
    return "n/a" if x != x else f"{x:.1f}x"


def report(results, info) -> str:
    today = dt.date.today().isoformat()
    lines = [f"# Backtest results ({today})", "",
             f"Score version {SCORE_VERSION} (fixed before labels, DECISIONS D58). Outcome: a verified equity round "
             f"announced within {WINDOW_MONTHS} months after the cutoff. Labels: {info['searched']} companies searched; "
             + (f"{info['hand_checked']} rounds hand-checked by Jun." if info["hand_checked"]
                else "**not yet hand-checked by Jun** (AI-drafted labels, quotes verified by code)."), ""]
    for cutoff in CUTOFFS:
        i = info[cutoff]
        lines += [f"## Cutoff {cutoff} (window {i['window']})", "",
                  f"- Universe: {i['universe']} companies. Base rate (random sample of {i['base_n']}): "
                  f"**{pct(i['base_rate'])}** ({i['base_pos']} raised).",
                  f"- Rounds with a year-only date that straddles the window edge (not counted): {i['unclear']}." +
                  (f" Random-sample companies not yet searched: {i['missing']}." if i["missing"] else ""), "",
                  "| Method | k | Raised | Precision@k (95% CI) | Lift@k (95% CI) |", "|---|---|---|---|---|"]
        for r in [r for r in results if r["cutoff"] == cutoff]:
            lines.append(f"| {r['method']} | {r['k']} | {r['hits']}/{r['n']} | {pct(r['precision'])} "
                         f"({pct(r['p_lo'])}–{pct(r['p_hi'])}) | {num(r['lift'])} ({num(r['l_lo'])}–{num(r['l_hi'])}) |")
        tool50 = next(r for r in results if r["cutoff"] == cutoff and r["method"] == "tool" and r["k"] == 50)
        lines += ["", f"Companies in the tool's top 50 that raised: {', '.join(tool50['names']) or 'none'}.", ""]
    return "\n".join(lines)


def write_hand_check_sheet(conn, n_negatives: int = 30) -> None:
    """Every round that counts (or might) for a cutoff, plus 30 'none found' companies per cutoff, for Jun.
    Fill `ok` with yes/no. For a negative, yes = you also find no round in the window; no = you found one
    (put its date and URL in the note)."""
    rounds, searched, _ = outcomes()
    rows, rng = [], np.random.default_rng(SEED)
    for cutoff in CUTOFFS:
        yes, unclear = positives(rounds, cutoff)
        for r in rounds[rounds["org_id"].isin(yes | unclear)].itertuples():
            if in_window(r.date, cutoff) is not False:
                rows.append(dict(kind="round", cutoff=cutoff, org_id=r.org_id, name=names(conn, [r.org_id])[0],
                                 stage=r.stage, date=r.date, amount=r.amount, url=r.url, quote=r.quote))
        ranked = set().union(*(rank(features(conn, cutoff))[:TOP_K] for rank in RANKINGS.values()))
        pool = sorted((searched & ranked) - yes - unclear)
        for o in rng.choice(pool, min(n_negatives, len(pool)), replace=False):
            rows.append(dict(kind="none found", cutoff=cutoff, org_id=o, name=names(conn, [o])[0],
                             stage="", date="", amount="", url="", quote=""))
    with HAND_CHECK.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["kind", "cutoff", "org_id", "name", "stage", "date", "amount", "url",
                                           "quote", "ok", "note"])
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} rows to check -> {HAND_CHECK}")


def main() -> None:
    import sys
    conn = connect(DEFAULT_DB)
    if "--hand-check-sheet" in sys.argv:
        write_hand_check_sheet(conn)
        return
    results, info = evaluate(conn)
    text = report(results, info)
    path = ROOT / "reports" / f"backtest_{dt.date.today().isoformat()}.md"
    path.write_text(text, encoding="utf-8")
    print(text)
    print(f"\n-> {path}")


if __name__ == "__main__":
    main()
