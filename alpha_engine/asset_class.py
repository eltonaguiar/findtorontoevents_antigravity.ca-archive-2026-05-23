"""Canonical asset-class normalization — single source of truth.

Consolidates duplicated logic from smart_picks_engine._normalized_asset_class,
conviction_stack._is_crypto_pick, and conviction_stack._norm_sym into one module.

Usage:
    from alpha_engine.asset_class import (
        normalize_asset_class, is_crypto, is_non_crypto,
        asset_class_from_symbol, normalize_symbol,
        FOREX_CODES, ETF_SYMBOLS, EQUITY_SYMBOLS,
        CRYPTO_SOURCE_HINTS, CRYPTO_STRATEGY_HINTS,
    )
"""
from __future__ import annotations

from typing import Any

# ── Constants ────────────────────────────────────────────────────────────────

FOREX_CODES: frozenset[str] = frozenset({
    "EUR", "GBP", "USD", "JPY", "AUD", "CAD", "CHF", "NZD",
    "SEK", "NOK", "DKK", "SGD", "HKD", "CNH", "CNY", "MXN",
    "ZAR", "TRY", "INR",
})

ETF_SYMBOLS: frozenset[str] = frozenset({
    "SPY", "QQQ", "IWM", "DIA", "VTI", "VOO", "ARKK", "XLF", "XLE", "XLK",
    "GLD", "SLV", "USO", "TLT", "IEF", "EEM", "EFA", "SQQQ", "TQQQ", "UVXY",
})

EQUITY_SYMBOLS: frozenset[str] = frozenset({
    "AAPL", "MSFT", "GOOGL", "GOOG", "AMZN", "TSLA", "META", "NVDA", "AMD",
    "NFLX", "DIS", "BA", "JPM", "GS", "V", "MA", "PYPL", "SQ", "COIN",
    "MSTR", "RIOT", "MARA", "HUT", "BITF", "BAC", "COST", "PFE", "JNJ",
    "ABBV", "AVGO", "HD", "LLY", "TMO", "ORCL",
})

CRYPTO_SOURCE_HINTS: tuple[str, ...] = (
    "claude_gainer", "copy_trader", "coinglass", "crypto", "binance", "bybit",
    "hyperliquid", "okx", "gmx", "drift", "dex", "dune", "copin", "onchain",
)

CRYPTO_STRATEGY_HINTS: tuple[str, ...] = (
    "copy_hl_", "ct_consensus_", "cg_whale", "funding", "skyrocket", "onchain",
)

# Stablecoin suffixes that unambiguously indicate crypto pairs
_CRYPTO_SUFFIXES: tuple[str, ...] = ("USDT", "BUSD", "USDC", "DAI", "TUSD", "USDP")

# Categories that map to each canonical class
_CAT_MAP: dict[str, str] = {
    "crypto": "crypto", "meme": "crypto",
    "forex": "forex", "fx": "forex",
    "etf": "etf",
    "bond": "bond",
    "commodity": "futures", "futures": "futures",
    "equity": "equity", "stock": "equity", "stocks": "equity", "penny": "equity",
}

# ── Public API ───────────────────────────────────────────────────────────────


def normalize_symbol(symbol: str | None) -> str:
    """Uppercase and strip common separators (-, /, _)."""
    return (symbol or "").upper().replace("-", "").replace("_", "").replace("/", "")


def asset_class_from_symbol(symbol: str | None) -> str:
    """Determine asset class from symbol alone (no pick dict required).

    Returns one of: crypto, forex, futures, etf, equity, unknown.
    """
    sym = normalize_symbol(symbol)

    # ── Futures suffix (=F) ──
    if sym.endswith("=F"):
        return "futures"

    # ── Forex suffix (=X) ──
    if sym.endswith("=X"):
        return "forex"

    # Strip suffix for further checks
    sym_core = sym[:-2] if sym.endswith(("=X", "=F")) else sym

    # ── Stablecoin suffixes → crypto ──
    if sym_core.endswith(_CRYPTO_SUFFIXES):
        return "crypto"

    # ── 6-char forex pair (e.g. EURUSD) ──
    if len(sym_core) == 6:
        base, quote = sym_core[:3], sym_core[3:]
        if base in FOREX_CODES and quote in FOREX_CODES:
            return "forex"

    # ── Known ETF symbols ──
    if sym_core in ETF_SYMBOLS:
        return "etf"

    # ── Known equity symbols ──
    if sym_core in EQUITY_SYMBOLS:
        return "equity"

    return "unknown"


def normalize_asset_class(pick: dict[str, Any]) -> str:
    """Full asset-class normalization from a pick dict.

    Checks (in priority order):
      1. Symbol suffix  (=F → futures, =X → forex)
      2. Stablecoin suffix  (USDT/USDC/BUSD → crypto)
      3. 6-char forex pair detection
      4. Known ETF / equity symbol sets
      5. Source-system and strategy hints → crypto
      6. Category / asset_class field mapping
      7. Default fallback → equity

    Returns: crypto | equity | forex | etf | bond | futures | unknown
    """
    # ── Field extraction ──
    raw_cat = str(pick.get("category") or pick.get("asset_class") or "").strip().lower()
    strategy = str(pick.get("strategy") or "").lower()
    source = str(pick.get("source_system") or "").lower()
    sym = normalize_symbol(pick.get("symbol"))

    # ── Symbol-based detection (highest priority) ──
    sym_result = asset_class_from_symbol(sym)
    if sym_result != "unknown":
        return sym_result

    # Strip suffix for hint checks
    sym_core = sym[:-2] if sym.endswith(("=X", "=F")) else sym

    # ── Source/strategy crypto hints ──
    if any(tag in source for tag in CRYPTO_SOURCE_HINTS):
        return "crypto"
    if any(tag in strategy for tag in CRYPTO_STRATEGY_HINTS):
        return "crypto"

    # ── Category mapping ──
    if raw_cat in _CAT_MAP:
        return _CAT_MAP[raw_cat]

    # ── Default fallback ──
    return "equity"


def is_crypto(pick: dict[str, Any]) -> bool:
    """Return True if pick is a crypto asset."""
    return normalize_asset_class(pick) == "crypto"


def is_non_crypto(pick: dict[str, Any]) -> bool:
    """Return True if pick is NOT crypto (forex/equity/ETF/futures/bond)."""
    return normalize_asset_class(pick) != "crypto"
