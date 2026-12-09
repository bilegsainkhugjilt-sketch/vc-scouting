"""Analyst reviews (D62): an analyst can overrule the AI's verdict on a company, with a short reason.

The AI's verdict is never changed or hidden: the app shows both ("Analyst: Not a fit · AI said: Shortlisted"),
and the quality report counts how often the analyst disagreed with the AI, so overrides keep measuring the AI.

Storage: data/reviews.db on this machine (git-ignored, survives rebuilds of the main database). The hosted demo
never writes it: there, a review lives only in the visitor's own browser session, so one visitor can't change
what the next one sees.

Privacy: reviews are about companies. The note field is for a reason ("old R&D firm, not a startup"), not for
names of people.
"""
import datetime as dt
import sqlite3
from pathlib import Path

from spinout_scout.db import ROOT

REVIEWS_DB = ROOT / "data" / "reviews.db"
DECISIONS = {"shortlisted": "Shortlist", "rejected": "Not a fit", "unclear": "Unclear"}
NOTE_MAX = 280

CREATE = """CREATE TABLE IF NOT EXISTS reviews (org_id TEXT PRIMARY KEY, decision TEXT NOT NULL, note TEXT,
    ai_verdict TEXT, reviewed_at TEXT NOT NULL)"""


def _conn(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute(CREATE)
    return conn


def load(path: Path = REVIEWS_DB) -> dict[str, dict]:
    if not path.exists():
        return {}
    with _conn(path) as conn:
        return {r[0]: dict(decision=r[1], note=r[2] or "", ai_verdict=r[3], reviewed_at=r[4])
                for r in conn.execute("SELECT org_id, decision, note, ai_verdict, reviewed_at FROM reviews")}


def save(org_id: str, decision: str, note: str, ai_verdict: str, path: Path = REVIEWS_DB) -> dict:
    """Store one review. The AI's verdict at that moment is kept with it, for the disagreement count."""
    if decision not in DECISIONS:
        raise ValueError(f"unknown decision {decision!r}")
    row = dict(decision=decision, note=(note or "").strip()[:NOTE_MAX], ai_verdict=ai_verdict,
               reviewed_at=dt.datetime.now().isoformat(timespec="seconds"))
    with _conn(path) as conn:
        conn.execute("INSERT OR REPLACE INTO reviews VALUES (?, ?, ?, ?, ?)",
                     (org_id, row["decision"], row["note"], row["ai_verdict"], row["reviewed_at"]))
    return row


def remove(org_id: str, path: Path = REVIEWS_DB) -> None:
    if path.exists():
        with _conn(path) as conn:
            conn.execute("DELETE FROM reviews WHERE org_id = ?", (org_id,))


def final_verdict(ai_verdict: str, review: dict | None) -> str:
    """The analyst's decision wins; without one, the AI's verdict stands. 'Not checked yet' can be overruled too."""
    return review["decision"] if review else ai_verdict


def disagreement(reviews: dict[str, dict]) -> tuple[int, int]:
    """(reviews that overruled the AI, reviews of companies the AI had checked)."""
    checked = [r for r in reviews.values() if r.get("ai_verdict") not in (None, "unchecked")]
    return sum(r["decision"] != r["ai_verdict"] for r in checked), len(checked)
