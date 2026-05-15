#!/usr/bin/env python3
"""
Daily QA smoke test for blocked-symbol enforcement.
Cron run: 18:00 daily → reports violations to CHATWITHCLAUDE.MD
Exit 0 = clean, Exit 1 = violations found.
"""

import sys
sys.path.insert(0, '/mnt/e/findtorontoevents_antigravity.ca')

from tools.block.symbol_blocker import ALL_BLOCKED, ASSET_CLASS_MAP, audit_violations
import pymysql
import os
from datetime import datetime, timezone

def main():
    # Connect to MySQL
    conn = pymysql.connect(
        host=os.environ.get("DB_STOCKS_HOST", "mysql.50webs.com"),
        user=os.environ.get("DB_STOCKS_USER", "ejaguiar1_stocks"),
        password=os.environ.get("DB_STOCKS_PASSWORD", "stocks"),
        database=os.environ.get("DB_STOCKS_NAME", "ejaguiar1_stocks"),
        port=int(os.environ.get("DB_STOCKS_PORT", "3306")),
        connect_timeout=30,
        read_timeout=120,
    )

    violations = audit_violations(conn)
    conn.close()

    if violations:
        print(f"\n❌ SYMBOL BLOCK VIOLATIONS DETECTED ({len(violations)} symbols):")
        for v in violations:
            print(f"   {v['symbol']:12s} ({v['asset_class']}) — {v['open_count']} active rows")
        print("\nAction: manually kill these trades + investigate upstream signal generator")
        return 1  # FAIL
    else:
        print(f"✅ {datetime.now(timezone.utc).isoformat()} — All {len(ALL_BLOCKED)} blocked symbols enforced (0 violations)")
        return 0  # PASS

if __name__ == "__main__":
    sys.exit(main())
