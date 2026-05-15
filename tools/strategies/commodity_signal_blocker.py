"""
Commodity Bleeder Blocker — gate for all commodity signal generation.
Kills CT=F, KC=F, CL=F, SI=F, GC=F with explicit rejection.
"""

COMMODITY_BLOCKED = {"CT=F", "KC=F", "CL=F", "SI=F", "GC=F"}


def generate_commodity_signal(symbol: str, timeframe: str):
    """
    Wrapper used by all commodity signal-generator adapters.
    Return None for blocked symbols, else forward to underlying generator.
    """
    import logging
    logger = logging.getLogger("commodity_blocker")

    if symbol.upper() in COMMODITY_BLOCKED:
        logger.warning(f"[COMMODITY_BLOCK] {symbol} — known systemic bleeder, skipping signal generation")
        return None

    # Forward to actual commodity generator — this function should be
    # injected/overridden in actual adapter; here we raise to flag mis-use
    raise NotImplementedError("Underlying commodity signal generator not injected")


def is_blocked(symbol: str) -> bool:
    return symbol.upper() in COMMODITY_BLOCKED


# Unit test block
if __name__ == "__main__":
    import sys
    failures = []
    for s in COMMODITY_BLOCKED:
        if not is_blocked(s):
            failures.append(f"{s} should be blocked but isn't")
    if failures:
        print("FAIL:", failures)
        sys.exit(1)
    print("PASS: All commodity bleeders blocked")
