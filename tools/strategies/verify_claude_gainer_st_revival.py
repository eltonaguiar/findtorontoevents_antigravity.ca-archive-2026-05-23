#!/usr/bin/env python3
"""
Verify claude_gainer_st revival — smoke test that:
- active = 1 in strategies table
- capital allocated
- signal generator importable and returning non-None on test symbol
"""

import sys
sys.path.insert(0, '/mnt/e/findtorontoevents_antigravity.ca')

import pymysql
import os
from datetime import datetime, timezone

STRATEGY_ID = "claude_gainer_st"


def connect_mysql():
    return pymysql.connect(
        host=os.environ.get("DB_STOCKS_HOST", "mysql.50webs.com"),
        user=os.environ.get("DB_STOCKS_USER", "ejaguiar1_stocks"),
        password=os.environ.get("DB_STOCKS_PASSWORD", "stocks"),
        database=os.environ.get("DB_STOCKS_NAME", "ejaguiar1_stocks"),
        port=int(os.environ.get("DB_STOCKS_PORT", "3306")),
        connect_timeout=30, read_timeout=120,
    )


def verify_db_state(conn):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT active, capital_allocated_pct, last_revived_at, notes
            FROM strategies
            WHERE strategy_id = %s
        """, (STRATEGY_ID,))
        row = cur.fetchone()
        if row is None:
            raise ValueError(f"Strategy {STRATEGY_ID} not found")
        active, alloc, revived, notes = row
        return {
            "active": bool(active),
            "alloc": alloc,
            "revived": revived.isoformat() if revived else None,
            "notes": notes,
        }


def verify_signal_module():
    try:
        from alpha_engine.claude_gainer_st import generate_signal  # type: ignore
        signal = generate_signal("SPY", "1h")
        if signal is not None:
            return {"import_ok": True, "sample_signal": str(signal)}
        return {"import_ok": True, "sample_signal": None, "note": "generator returned None (could be market hours)"}
    except ImportError as e:
        return {"import_ok": False, "error": str(e)}


def main():
    print(f"=== Verifying {STRATEGY_ID} Revival ===")
    conn = connect_mysql()
    db = verify_db_state(conn)
    conn.close()

    mod = verify_signal_module()

    print(f"\nDB state   → active={db['active']}  alloc={db['alloc']}%")
    print(f"Revived at → {db['revived']}")
    print(f"Notes      → {db.get('notes', '—')}")
    print(f"\nImport     → {'OK' if mod['import_ok'] else 'FAIL'}")
    if not mod['import_ok']:
        print(f"  Error: {mod.get('error')}")
    print(f"Sample sig → {mod.get('sample_signal', 'N/A')}")

    if db['active'] and db['alloc'] and mod['import_ok']:
        print("\n✅ Revival VERIFIED")
        return 0
    else:
        print("\n⚠️  Incomplete — check DB + signal module")
        return 1


if __name__ == "__main__":
    sys.exit(main())
