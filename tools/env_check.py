#!/usr/bin/env python3
"""env_check.py — Validate required DB environment variables before running syncs.

Usage:
    python tools/env_check.py              # check stocks DB creds
    python tools/env_check.py --backtests  # check backtests DB creds
    python tools/env_check.py --all        # check both

Exit codes:
    0 = all required vars resolved
    1 = missing required vars (prints remediation)
"""
from __future__ import annotations

import os
import sys


def _resolve_password(prefix: str = "stocks") -> tuple[bool, str, str]:
    """Try the env-var chain for a DB password. Returns (found, value, source)."""
    if prefix == "backtests":
        chain = [
            ("DB_PASS_BACKTESTS", "new name"),
            ("DB_BACKTESTS_PASSWORD", "legacy name"),
            ("BACKTESTS_DB_PASS", "mysql_client alias"),
            ("MYSQL_PASSWORD", "GH secret fallback"),
        ]
    else:
        chain = [
            ("DB_PASS_STOCKS", "new name"),
            ("DB_STOCKS_PASSWORD", "legacy name"),
            ("MYSQL_PASSWORD", "GH secret fallback"),
            ("AUDIT_DB_PASS", "audit alias"),
            ("DB_PASSWORD", "generic fallback"),
        ]
    for name, label in chain:
        v = os.environ.get(name)
        if v and str(v).strip():
            return True, name, label
    return False, "", ""


def check_env(prefix: str = "stocks") -> bool:
    """Check DB env vars for one database. Returns True if OK."""
    print(f"\n{'='*50}")
    print(f"  Checking {prefix.upper()} DB credentials")
    print(f"{'='*50}")

    found, name, label = _resolve_password(prefix)
    if found:
        print(f"  Password: {name} ({label})")
    else:
        print(f"  Password: MISSING — none of the expected env vars are set")
        print(f"  Set one of: DB_PASS_{prefix.upper()}, DB_{prefix.upper()}_PASSWORD, or MYSQL_PASSWORD")

    host = os.environ.get(f"DB_{prefix.upper()}_HOST") or os.environ.get("DB_HOST", "mysql.50webs.com")
    user = os.environ.get(f"DB_{prefix.upper()}_USER") or os.environ.get("DB_USER", f"ejaguiar1_{prefix}")
    name_db = os.environ.get(f"DB_{prefix.upper()}_NAME") or os.environ.get("DB_NAME", f"ejaguiar1_{prefix}")

    print(f"  Host:     {host}")
    print(f"  User:     {user}")
    print(f"  Database: {name_db}")

    return found


def main() -> int:
    args = sys.argv[1:]
    check_all = "--all" in args
    check_bt = "--backtests" in args
    check_st = not check_bt or check_all

    results = []

    if check_st or check_all:
        results.append(("stocks", check_env("stocks")))

    if check_bt or check_all:
        results.append(("backtests", check_env("backtests")))

    print(f"\n{'='*50}")
    all_ok = all(ok for _, ok in results)
    if all_ok:
        print("  All credential checks PASSED")
    else:
        print("  Some credential checks FAILED — see above")
        print("  Remediation:")
        print("    GitHub Secrets: set DB_PASS_STOCKS and/or DB_PASS_BACKTESTS")
        print("    Local dev: export DB_PASS_STOCKS=<password>")
        print("    Fallback:   export MYSQL_PASSWORD=<password>")
    print(f"{'='*50}\n")

    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
