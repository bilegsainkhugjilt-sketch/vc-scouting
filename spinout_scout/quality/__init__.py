"""Data quality: quarantine for failed records, automated checks, stop thresholds and the quality report.

See docs/backtest-and-quality-plan.md (Part 2) and DECISIONS D28.
"""
import datetime as dt
import json


def quarantine(conn, source_table: str, record_key: str, reason: str, payload) -> None:
    """Park a record that failed a check. Quarantined records never reach rankings, memos or the app."""
    conn.execute("INSERT INTO quarantine (source_table, record_key, reason, payload, quarantined_at) "
                 "VALUES (?,?,?,?,?)", (source_table, record_key, reason,
                                         json.dumps(payload, ensure_ascii=False, default=str),
                                         dt.datetime.now().isoformat(timespec="seconds")))
