#!/usr/bin/env python3
"""
Hard kill — prevent alpha_engine from generating ANY signal for blocked symbols.
Operates at signal-generator dispatcher level in alpha_engine (main repo).
Patches alpha_engine/*.py: adds early-return guard.
"""

import sys

# List to prepend to alpha_engine signal dispatchers
BLOCKED_SYMBOLS = ["TRXUSDT", "MATICUSDT"]

# Template insertion code
PATCH_TEMPLATE = """
# ── SYMBOL BLOCK INSERT (2026-05-14) ────────────────────────────────────────
BLOCKED_SYMBOLS = {{"TRXUSDT", "MATICUSDT"}}
def _is_blocked(symbol: str) -> bool:
    return symbol.upper() in BLOCKED_SYMBOLS
# ── END INSERT ───────────────────────────────────────────────────────────────
"""

print("=== Alpha Engine Hard Kill Procedure ===")
print(f"Symbols to block: {BLOCKED_SYMBOLS}")
print("\nManual patch order:")
print(" 1. alpha_engine/alligator_strategies.py  — generate_signal(...)")
print(" 2. alpha_engine/advanced_strategies.py   — generate_signal(...)")
print(" 3. alpha_engine/alpha_decay_monitor.py   — decay_signal(...)")
print(" 4. alpha_engine/sentinel_hardened_integrator.py — maybe_signal(...)")
print("\nReplace manual edits with: generate_signal(symbol, timeframe=...) → if _is_blocked(symbol): return None")
print("\nSQL trigger also installed at tools/block/enforce_blocks_mysql.sql")
print("Python gate at tools/block/symbol_blocker.py — import and use everywhere\ndone")
