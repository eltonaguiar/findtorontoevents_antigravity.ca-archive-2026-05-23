#!/usr/bin/env python3
"""Auto-expire stale OPEN picks in MySQL.

Closes stale rows older than N days in:
- at_raw_picks (status OPEN/ACTIVE)
- trading_picks (status OPEN/ACTIVE/FLAT)

Usage:
  python tools/mysql_auto_expire_open_picks.py
  python tools/mysql_auto_expire_open_picks.py --days 7 --dry-run
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from audit_trail import mysql_client


def _scalar(cur, sql: str, params: tuple) -> int:
    cur.execute(sql, params)
    row = cur.fetchone()
    return int(row[0]) if row else 0


def run(days: int, dry_run: bool) -> dict:
    conn = mysql_client._get_conn()  # Reuse pooled connection settings.
    try:
        cur = conn.cursor()
        now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

        raw_candidates = _scalar(
            cur,
            """
            SELECT COUNT(*) FROM at_raw_picks
            WHERE status IN ('OPEN', 'ACTIVE')
              AND COALESCE(signal_timestamp, recorded_at) < DATE_SUB(UTC_TIMESTAMP(), INTERVAL %s DAY)
            """,
            (days,),
        )
        trading_candidates = _scalar(
            cur,
            """
            SELECT COUNT(*) FROM trading_picks
            WHERE status IN ('OPEN', 'ACTIVE', 'FLAT')
              AND created_at < DATE_SUB(UTC_TIMESTAMP(), INTERVAL %s DAY)
            """,
            (days,),
        )

        updated_raw = 0
        updated_trading = 0
        if not dry_run and raw_candidates:
            cur.execute(
                """
                UPDATE at_raw_picks
                SET status = 'EXPIRED',
                    exit_reason = %s,
                    closed_at = COALESCE(closed_at, UTC_TIMESTAMP())
                WHERE status IN ('OPEN', 'ACTIVE')
                  AND COALESCE(signal_timestamp, recorded_at) < DATE_SUB(UTC_TIMESTAMP(), INTERVAL %s DAY)
                """,
                (f"auto_expire_{days}d", days),
            )
            updated_raw = int(cur.rowcount or 0)

        if not dry_run and trading_candidates:
            cur.execute(
                """
                UPDATE trading_picks
                SET status = 'EXPIRED',
                    exit_reason = %s,
                    closed_at = COALESCE(closed_at, UTC_TIMESTAMP())
                WHERE status IN ('OPEN', 'ACTIVE', 'FLAT')
                  AND created_at < DATE_SUB(UTC_TIMESTAMP(), INTERVAL %s DAY)
                """,
                (f"auto_expire_{days}d", days),
            )
            updated_trading = int(cur.rowcount or 0)

        if not dry_run:
            conn.commit()

        return {
            "ok": True,
            "days": days,
            "dry_run": dry_run,
            "at_raw_candidates": raw_candidates,
            "trading_candidates": trading_candidates,
            "at_raw_expired": updated_raw,
            "trading_expired": updated_trading,
            "timestamp_utc": now_utc,
        }
    finally:
        mysql_client._return_conn(conn)


def main() -> int:
    ap = argparse.ArgumentParser(description="Expire stale OPEN picks in MySQL")
    ap.add_argument("--days", type=int, default=7, help="Expire picks older than N days (default: 7)")
    ap.add_argument("--dry-run", action="store_true", help="Only count candidates, do not update")
    args = ap.parse_args()

    out = run(days=max(1, args.days), dry_run=args.dry_run)
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

