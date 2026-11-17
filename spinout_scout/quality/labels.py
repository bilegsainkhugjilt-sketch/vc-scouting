"""Reading, checking and saving Jun's hand labels (golden set and audit sheet). Used by the labelling page.

The labels live in plain CSV files so they can also be opened in Excel. Saving rewrites the whole file
through a temporary copy, so a crash never leaves a half-written file.
"""
import csv
import os
import re
from pathlib import Path

from spinout_scout.db import ROOT

GOLDEN = ROOT / "golden" / "golden_set.csv"
REPORTS = ROOT / "reports"
GOLDEN_MIN = 15   # agreed minimum (DECISIONS D33); more is better
AUDIT_MIN = 20

YEAR_RE = re.compile(r"^(18|19|20)\d{2}$")
URL_RE = re.compile(r"https?://\S+")


def latest_audit() -> Path | None:
    sheets = sorted(REPORTS.glob("audit_*.csv"))
    return sheets[-1] if sheets else None


def load(path: Path) -> tuple[list[str], list[dict]]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        return list(reader.fieldnames or []), list(reader)


def save_row(path: Path, key: str, key_value: str, updates: dict) -> None:
    """Update one row (found by its key column) and write the file safely. Raises PermissionError if the
    file is open in Excel (Windows locks it)."""
    fields, rows = load(path)
    hit = [r for r in rows if r[key] == key_value]
    if len(hit) != 1:
        raise KeyError(f"{key}={key_value} found {len(hit)} times in {path.name}")
    hit[0].update({k: ("" if v is None else str(v).strip()) for k, v in updates.items()})
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8-sig", newline="") as f:  # utf-8-sig: Excel shows umlauts correctly
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    os.replace(tmp, path)


def golden_done(row: dict) -> bool:
    return bool((row.get("is_startup") or "").strip() and (row.get("ai_core") or "").strip())


def audit_done(row: dict) -> bool:
    return bool((row.get("correct") or "").strip())


def check_golden(entry: dict) -> list[str]:
    """Problems that stop a golden-set label from being saved (the rules in golden/README.md)."""
    problems = []
    if not entry.get("is_startup") or not entry.get("ai_core"):
        problems.append("Answer both 'Is it a startup?' and 'Is AI at the core?' (use 'unclear' if unsure).")
    year = (entry.get("founded_year") or "").strip()
    if year and not YEAR_RE.match(year):
        problems.append("Founding year must be a 4-digit year like 2019, or empty.")
    decided = any(entry.get(k) in ("yes", "no") for k in ("is_startup", "ai_core")) or year or entry.get("spinout_of")
    if decided and not URL_RE.search(entry.get("source_urls") or ""):
        problems.append("Add at least one source link (https://...) for your answers: no label without a source.")
    return problems


def check_audit(entry: dict) -> list[str]:
    problems = []
    if entry.get("correct") not in ("yes", "no"):
        problems.append("Choose 'yes' or 'no'.")
    if entry.get("correct") == "no" and not (entry.get("note") or "").strip():
        problems.append("Add a short note saying what is wrong.")
    return problems
