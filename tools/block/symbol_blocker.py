#!/usr/bin/env python3
"""
Central symbol blocker — universal gate for all signal entry points.

Design:
- Imported by every signal generator/adapter to reject blocked symbols early
- SQL trigger acts as final safety net in MySQL
- Audit script verifies cross-table consistency

Block list provenance:
- Verified against `audit_dashboard/data/dashboard_data.json::picks.recent_closed`
  (4-engine swarm 2nd-opinion 2026-05-14, see `reports/portfolio_review_2026-05-14/swarm_pr1024_opinion.md`)
- Hermes's original blocklist contained 5 PROFITABLE symbols (CT=F PF 10.94,
  AUDJPY=X/NZDJPY=X/CADJPY=X/GBPJPY=X net positive) — those have been UNBLOCKED.
- 10 EQUITY symbols with n=0 evidence moved to MONITOR_ONLY (no auto-block).
- TRXUSDT/MATICUSDT: unverified at recent_closed surface (n=0) — kept blocked
  pending separate verification surface; see "P1: verify or drop" issue.
"""

# ── Blocked master list by asset class ──────────────────────────────────────
# Membership requires: evidence at picks.recent_closed surface AND consensus across 4-engine swarm review.

BLOCKED_CRYPTO = {
    # Both symbols have n=0 in recent_closed at 2026-05-14, but Hermes audit cites
    # large historical bleed elsewhere. Keep blocked pending verification from a
    # second surface (raw at_raw_picks, alpha_engine/data/closed_picks.json, etc).
    "TRXUSDT",
    "MATICUSDT",
}

BLOCKED_COMMODITY: set[str] = set()
# CT=F removed — was WR 87.2%, PF 10.94 on n=39 (winner, not bleeder)
# KC=F, CL=F, SI=F, GC=F have n<5 in recent_closed — insufficient evidence.
# Reinstate any of these only after a fresh n>=20 verification run.

BLOCKED_FOREX = {
    # AUDJPY=X, NZDJPY=X, CADJPY=X, GBPJPY=X removed — all net positive PF
    "EURJPY=X",   # PF 0.24 (n=8) — bleeder
    "USDJPY=X",   # PF 0.78 (n=13) — weakly negative; borderline-block
}

BLOCKED_ETF = {
    "IWM",   # PF 0.49 (n=19) — true bleeder
    "GLD",   # PF 0.64 (n=12) — bleeder. NOTE: currently held in `theswarm`
             # paper account; block prevents new positions but does NOT close
             # the existing one. Operator should manually close before SQL
             # trigger is deployed if they want zero exposure.
}

# Moved off the auto-block list — all have n=0 in recent_closed.
# Leave here for visibility; signal_generators / audit can WARN on these but
# not auto-reject. Promote to BLOCKED_EQUITY only with evidence n>=20.
MONITOR_ONLY_EQUITY = {
    "CENC", "GFI", "BTU", "AGQC", "VER",
    "MGM", "CHW", "OPRA", "PLTR", "PCRX",
}

BLOCKED_EQUITY: set[str] = set()  # empty until evidence justifies promotion

# Unified set for membership checks
ALL_BLOCKED = (
    BLOCKED_CRYPTO | BLOCKED_COMMODITY |
    BLOCKED_FOREX | BLOCKED_ETF | BLOCKED_EQUITY
)

# Asset-class mapping for diagnostics
ASSET_CLASS_MAP = {}
for s in BLOCKED_CRYPTO:    ASSET_CLASS_MAP[s] = "CRYPTO"
for s in BLOCKED_COMMODITY: ASSET_CLASS_MAP[s] = "COMMODITY"
for s in BLOCKED_FOREX:     ASSET_CLASS_MAP[s] = "FOREX"
for s in BLOCKED_ETF:       ASSET_CLASS_MAP[s] = "ETF"
for s in BLOCKED_EQUITY:    ASSET_CLASS_MAP[s] = "EQUITY"


def is_blocked(symbol: str) -> bool:
    """Return True if symbol is on any blocklist."""
    return symbol.strip().upper() in ALL_BLOCKED


def is_monitor_only(symbol: str) -> bool:
    """Return True if symbol should generate a WARN but not be auto-blocked."""
    return symbol.strip().upper() in MONITOR_ONLY_EQUITY


def block_reason(symbol: str) -> str | None:
    """Return human-readable reason for block, or None if allowed."""
    sym = symbol.strip().upper()
    if sym in BLOCKED_CRYPTO:
        return "CRYPTO bleeder (Hermes audit; recent_closed n=0 — verify second surface)"
    if sym in BLOCKED_COMMODITY:
        return "COMMODITY bleeder (recent_closed evidence)"
    if sym in BLOCKED_FOREX:
        return "FOREX bleeder (recent_closed PF < 1)"
    if sym in BLOCKED_ETF:
        return "ETF bleeder (recent_closed PF < 1)"
    if sym in BLOCKED_EQUITY:
        return "EQUITY blacklisted"
    return None


def validate_symbol(symbol: str, asset_class: str | None = None) -> tuple[bool, str]:
    """
    Gatekeeper: return (allowed, reason_if_blocked).
    Use this at every signal entry point before DB write or Discord post.
    """
    if is_blocked(symbol):
        reason = block_reason(symbol) or "Symbol blocked by audit decision"
        logger = _get_logger()
        logger.warning(f"[SYMBOL_BLOCK] {symbol} ({asset_class}) — {reason}")
        return False, reason
    if is_monitor_only(symbol):
        logger = _get_logger()
        logger.info(f"[SYMBOL_MONITOR] {symbol} ({asset_class}) — monitor-only, not blocked")
    return True, ""


def _get_logger():
    import logging
    return logging.getLogger("symbol_blocker")


# ── SQL trigger generator ────────────────────────────────────────────────────
# Note: the standalone enforce_blocks_mysql.sql file is the canonical MySQL
# trigger. This in-Python template is for diagnostic printout only and uses a
# different dialect. Keep the two in sync by running this script and copying
# the symbol list into the .sql file (or generate the .sql from this template).
SQL_TRIGGER_TEMPLATE = """
-- AUTO-GENERATED FROM symbol_blocker.py — keep enforce_blocks_mysql.sql in sync
-- See enforce_blocks_mysql.sql for the actual deployable trigger (proper MySQL syntax).
-- Symbols:
--   CRYPTO:    {crypto}
--   COMMODITY: {commodity}
--   FOREX:     {forex}
--   ETF:       {etf}
--   EQUITY:    {equity}
"""

def generate_sql_trigger() -> str:
    """Print the current symbol list so enforce_blocks_mysql.sql can be kept in sync."""
    def q(lst): return ", ".join(f"'{s}'" for s in sorted(lst)) or "(empty)"
    return SQL_TRIGGER_TEMPLATE.format(
        crypto=q(BLOCKED_CRYPTO),
        commodity=q(BLOCKED_COMMODITY),
        forex=q(BLOCKED_FOREX),
        etf=q(BLOCKED_ETF),
        equity=q(BLOCKED_EQUITY),
    )


# ── Audit verification helper ───────────────────────────────────────────────
def audit_violations(conn) -> list[dict]:
    """
    Return all at_raw_picks rows that violate the blocklist.
    Use in daily QA smoke test.
    """
    violations = []
    with conn.cursor() as cur:
        for symbol in sorted(ALL_BLOCKED):
            cur.execute(
                "SELECT COUNT(*) FROM at_raw_picks WHERE symbol = %s AND status IN ('OPEN','ACTIVE')",
                (symbol,)
            )
            count = cur.fetchone()[0]
            if count > 0:
                violations.append({
                    "symbol": symbol,
                    "asset_class": ASSET_CLASS_MAP[symbol],
                    "open_count": count,
                })
    return violations


if __name__ == "__main__":
    print("=== SYMBOL BLOCKER DIAGNOSTIC ===")
    print(f"Total blocked symbols: {len(ALL_BLOCKED)}")
    for cls, members in [
        ("CRYPTO", BLOCKED_CRYPTO),
        ("COMMODITY", BLOCKED_COMMODITY),
        ("FOREX", BLOCKED_FOREX),
        ("ETF", BLOCKED_ETF),
        ("EQUITY", BLOCKED_EQUITY),
    ]:
        print(f"  {cls}: {sorted(members) if members else '(empty)'}")
    print(f"  MONITOR_ONLY EQUITY (no auto-block): {sorted(MONITOR_ONLY_EQUITY)}")
    print("\nSQL TRIGGER (diagnostic — see enforce_blocks_mysql.sql for canonical):")
    print(generate_sql_trigger())
