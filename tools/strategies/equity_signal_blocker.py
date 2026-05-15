"""
Equity Divergence Blocker — kills 10 equity symbols with poor alignment.
Blocked: CENC, GFI, BTU, AGQC, VER, MGM, CHW, OPRA, PLTR, PCRX
"""

EQUITY_BLOCKED = {
    "CENC", "GFI", "BTU", "AGQC", "VER",
    "MGM", "CHW", "OPRA", "PLTR", "PCRX",
}


def generate_equity_signal(symbol: str, timeframe: str):
    """
    Gatekeeper for equity signal generation.
    Return None for blocked symbols; otherwise forward to underlying.
    """
    import logging
    logger = logging.getLogger("equity_blocker")

    sym_upper = symbol.upper()
    if sym_upper in EQUITY_BLOCKED:
        logger.warning(f"[EQUITY_BLOCK] {symbol} — audit-identified divergence, skipping")
        return None

    # Forward path — caller must provide the real generator
    raise NotImplementedError("Real equity signal generator not injected")


def is_blocked(symbol: str) -> bool:
    return symbol.upper() in EQUITY_BLOCKED


if __name__ == "__main__":
    import sys
    for s in EQUITY_BLOCKED:
        assert is_blocked(s), f"{s} not blocked"
    print("PASS: All 10 equity blocked symbols recognized")
