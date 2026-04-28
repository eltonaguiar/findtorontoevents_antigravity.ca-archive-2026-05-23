"""Canonical asset-class normalization — single source of truth.

Consolidates duplicated logic from smart_picks_engine._normalized_asset_class,
conviction_stack._is_crypto_pick, and conviction_stack._norm_sym into one module.

Usage:
    from alpha_engine.asset_class import (
        normalize_asset_class, is_crypto, is_non_crypto,
        asset_class_from_symbol, normalize_symbol,
        FOREX_CODES, BOND_SYMBOLS, ETF_SYMBOLS, EQUITY_SYMBOLS,
        CRYPTO_SOURCE_HINTS, CRYPTO_STRATEGY_HINTS,
    )
"""
from __future__ import annotations

import os
from typing import Any

# ── Constants ────────────────────────────────────────────────────────────────

FOREX_CODES: frozenset[str] = frozenset({
    "EUR", "GBP", "USD", "JPY", "AUD", "CAD", "CHF", "NZD",
    "SEK", "NOK", "DKK", "SGD", "HKD", "CNH", "CNY", "MXN",
    "ZAR", "TRY", "INR",
})

BOND_SYMBOLS: frozenset[str] = frozenset({
    "TLT", "IEF", "SHY", "LQD", "HYG", "AGG", "BND", "EMB",
})

ETF_SYMBOLS: frozenset[str] = frozenset({
    "SPY", "QQQ", "IWM", "DIA", "VTI", "VOO", "ARKK", "XLF", "XLE", "XLK",
    "GLD", "SLV", "USO", "EEM", "EFA", "SQQQ", "TQQQ", "UVXY",
    # NOTE: TLT, IEF are in BOND_SYMBOLS above (bond ETFs, not equity ETFs)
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
MAP_MEME_TO_CRYPTO: bool = str(os.getenv("ASSET_CLASS_MAP_MEME_TO_CRYPTO", "1")).strip().lower() not in {
    "0",
    "false",
    "no",
    "off",
}

# Categories that map to each canonical class
_CAT_MAP: dict[str, str] = {
    "crypto": "crypto",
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

    Returns one of: crypto, forex, futures, bond, etf, equity, unknown.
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

    # ── Known bond symbols (checked before ETF — bond ETFs like TLT/IEF are bonds, not equity ETFs) ──
    if sym_core in BOND_SYMBOLS:
        return "bond"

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
      4. Category / asset_class field mapping  (explicit metadata — beats guessing)
      5. Source-system and strategy hints → crypto
      6. Known-symbol frozensets  (bond → ETF → equity, fallback when no category)
      7. Default fallback → equity

    Returns: crypto | equity | forex | etf | bond | futures | unknown
    """
    # ── Field extraction ──
    raw_cat = str(pick.get("category") or pick.get("asset_class") or "").strip().lower()
    strategy = str(pick.get("strategy") or "").lower()
    source = str(pick.get("source_system") or "").lower()
    sym = normalize_symbol(pick.get("symbol"))

    # ── Unambiguous symbol suffixes (=F → futures, =X → forex) — always trusted ──
    if sym.endswith("=F"):
        return "futures"
    if sym.endswith("=X"):
        return "forex"

    # Strip suffix for further checks
    sym_core = sym[:-2] if sym.endswith(("=X", "=F")) else sym

    # ── Stablecoin suffixes → crypto (unambiguous) ──
    if sym_core.endswith(_CRYPTO_SUFFIXES):
        return "crypto"

    # ── 6-char forex pair detection (high confidence) ──
    if len(sym_core) == 6:
        base, quote = sym_core[:3], sym_core[3:]
        if base in FOREX_CODES and quote in FOREX_CODES:
            return "forex"

    # ── Category / asset_class field (explicit metadata — beats symbol guessing) ──
    # Non-crypto strategies set category="bond"/"etf"/"futures"/"commodity" etc.
    # This must come BEFORE known-symbol frozensets so bond ETFs like IEF/TLT
    # classify as "bond" (not "etf") when the strategy says they're bonds.
    if raw_cat == "meme":
        return "crypto" if MAP_MEME_TO_CRYPTO else "unknown"
    if raw_cat in _CAT_MAP:
        return _CAT_MAP[raw_cat]

    # ── Source/strategy crypto hints ──
    if any(tag in source for tag in CRYPTO_SOURCE_HINTS):
        return "crypto"
    if any(tag in strategy for tag in CRYPTO_STRATEGY_HINTS):
        return "crypto"

    # ── Known-symbol frozensets (fallback when no category set) ──
    if sym_core in BOND_SYMBOLS:
        return "bond"
    if sym_core in ETF_SYMBOLS:
        return "etf"
    if sym_core in EQUITY_SYMBOLS:
        return "equity"

    # ── Default fallback ──
    return "equity"


def is_crypto(pick: dict[str, Any]) -> bool:
    """Return True if pick is a crypto asset."""
    return normalize_asset_class(pick) == "crypto"


def is_non_crypto(pick: dict[str, Any]) -> bool:
    """Return True if pick is NOT crypto (forex/equity/ETF/futures/bond)."""
    return normalize_asset_class(pick) != "crypto"
