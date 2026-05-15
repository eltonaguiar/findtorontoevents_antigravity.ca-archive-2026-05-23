#!/usr/bin/env python3
"""
Central symbol blocker — universal gate for all signal entry points.

Design:
- Imported by every signal generator/adapter to reject blocked symbols early
- SQL trigger acts as final safety net in MySQL
- Audit script verifies cross-table consistency
"""

# ── Blocked master list by asset class ──────────────────────────────────────
BLOCKED_CRYPTO = {
    "TRXUSDT",   # catastrophic bleeder: -10,064% PnL
    "MATICUSDT", # high-variance meme, negative expectancy
}

BLOCKED_COMMODITY = {
    "CT=F",  # Coffee futures — systemic bleeder
    "KC=F",  # Cotton futures — systemic bleeder
    "CL=F",  # Crude oil futures — bleed lock
    "SI=F",  # Silver futures (dead/misaligned regime)
    "GC=F",  # Gold futures (dead/misaligned regime)
}

BLOCKED_FOREX = {
    "USDJPY=X", "EURJPY=X", "GBPJPY=X",
    "AUDJPY=X", "NZDJPY=X", "CADJPY=X",  # JPY-cross session bleeders
}

BLOCKED_ETF = {
    "IWM",   # Russell 2000 ETF — poor fit with equity edge
    "GLD",  # Gold ETF — commodity route better
}

BLOCKED_EQUITY = {
    "CENC", "GFI", "BTU", "AGQC", "VER",
    "MGM",  "CHW", "OPRA", "PLTR", "PCRX",
}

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


def block_reason(symbol: str) -> str | None:
    """Return human-readable reason for block, or None if allowed."""
    sym = symbol.strip().upper()
    if sym in BLOCKED_CRYPTO:
        return f"CRYPTO bleeder (historical WR < 25%, killed 2026-05)"
    if sym in BLOCKED_COMMODITY:
        return f"COMMODITY bleeder (systemic negative PnL across energy/metal)"
    if sym in BLOCKED_FOREX:
        return f"FOREX JPY-cross (session bleed, duplicate of commodity route)"
    if sym in BLOCKED_ETF:
        return f"ETF (misaligned with equity edge analysis)"
    if sym in BLOCKED_EQUITY:
        return f"EQUITY blacklisted (audit-identified divergences)"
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
    return True, ""


def _get_logger():
    import logging
    return logging.getLogger("symbol_blocker")


# ── SQL trigger generator ────────────────────────────────────────────────────
SQL_TRIGGER_TEMPLATE = """
CREATE TRIGGER IF NOT EXISTS block_at_raw_picks_insert
BEFORE INSERT ON at_raw_picks
FOR EACH ROW
WHEN NEW.symbol IN ({crypto}, {commodity}, {forex}, {etf}, {equity})
BEGIN
    -- Silently drop the row — the signal generator should have blocked already
    SELECT RAISE(IGNORE);
END;
"""

def generate_sql_trigger() -> str:
    """Generate the MySQL trigger that mirrors the Python blocklist."""
    def q(lst): return ", ".join(f"'{s}'" for s in sorted(lst))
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
        print(f"  {cls}: {sorted(members)}")
    print("\nSQL TRIGGER:")
    print(generate_sql_trigger())
