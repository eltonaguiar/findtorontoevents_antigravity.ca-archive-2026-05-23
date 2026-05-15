#!/usr/bin/env python3
"""
Revive claude_gainer_st — bring back a proven Tier-A strategy.
Background: claude_gainer_st has historical WR 66.7% but was incorrectly killed/inactive.
Network: findtorontoevents_antigravity.ca (MySQL + audit_trail SQLite)
"""

import pymysql
import os
import sys
from datetime import datetime, timezone


def connect():
    return pymysql.connect(
        host=os.environ.get("DB_STOCKS_HOST", "mysql.50webs.com"),
        user=os.environ.get("DB_STOCKS_USER", "ejaguiar1_stocks"),
        password=os.environ.get("DB_STOCKS_PASSWORD", "stocks"),
        database=os.environ.get("DB_STOCKS_NAME", "ejaguiar1_stocks"),
        port=int(os.environ.get("DB_STOCKS_PORT", "3306")),
        connect_timeout=30,
        read_timeout=120,
    )


def revive_claude_gainer_st(dry_run: bool = True):
    """
    Mark strategy active, allocate capital, and verify it starts generating.
    """
    conn = connect()
    with conn.cursor() as cur:
        # 1. Check current state
        cur.execute("SELECT active, notes FROM strategies WHERE strategy_id = 'claude_gainer_st' LIMIT 1")
        row = cur.fetchone()
        if row is None:
            print("ERROR: strategy 'claude_gainer_st' not found in strategies table")
            sys.exit(1)

        current_active, notes = row
        print(f"Current state: active={current_active}, notes={notes}")

        if current_active == 1:
            print("Strategy already active — nothing to do")
            return

        if not dry_run:
            # 2. Activate strategy
            cur.execute("""
                UPDATE strategies
                SET active = 1,
                    last_revived_at = NOW(),
                    revival_notes = %s
                WHERE strategy_id = 'claude_gainer_st'
            """, ("Un-killed by asset-class audit 2026-05-14 — forward test with fresh data",))

            # 3. Insert capital allocation (0.5% equity)
            cur.execute("""
                INSERT INTO capital_allocations (strategy_id, allocation_pct, reason, start_date)
                VALUES ('claude_gainer_st', 0.5, 'Revival forward test — 30d watch', NOW())
                ON DUPLICATE KEY UPDATE
                    allocation_pct = VALUES(allocation_pct),
                    reason = VALUES(reason)
            """)

            conn.commit()
            print("✅ claude_gainer_st revived + capital allocated (0.5% equity)")
        else:
            print("[DRY-RUN] Would activate strategy + allocate 0.5% capital")

    # 4. Verify signal generator code is intact
    try:
        from alpha_engine.claude_gainer_st_signal import generate_signal  # type: ignore
        print("✅ Signal module alpha_engine.claude_gainer_st_signal importable")
    except ImportError as e:
        print(f"⚠️  Signal module missing or broken: {e}")
        print("   Action: redeploy from git history or rewrite stub")

    conn.close()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Revive claude_gainer_st strategy")
    parser.add_argument("--execute", action="store_true",
                        help="Actually perform DB updates (default is dry-run)")
    args = parser.parse_args()

    print(f"=== claude_gainer_st Revival — dry_run={not args.execute} ===")
    revive_claude_gainer_st(dry_run=not args.execute)
