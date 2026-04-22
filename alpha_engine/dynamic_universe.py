#!/usr/bin/env python3
"""
ALPHA_ENGINE -- Dynamic Universe Selection
==========================================
Selects symbols dynamically based on volume, volatility, and regime
instead of relying solely on hardcoded lists in config.py.

Inspired by QuantConnect LEAN's universe selection framework.
Provides pluggable filters that adapt asset sets automatically.

Usage:
  from alpha_engine.dynamic_universe import DynamicUniverseSelector
  selector = DynamicUniverseSelector()
  active_crypto = selector.select("crypto", top_n=30)
  active_forex = selector.select("forex", top_n=10)
"""
from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from alpha_engine import config

logger = logging.getLogger("alpha_engine.dynamic_universe")

# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------
DATA_DIR = config.DATA_DIR
UNIVERSE_CACHE_PATH = DATA_DIR / "dynamic_universe_cache.json"
CACHE_TTL_SECONDS = 3600  # 1 hour


# ---------------------------------------------------------------------------
# Filters
# ---------------------------------------------------------------------------

class UniverseFilter:
    """Base class for universe filters."""
    name: str = "base"

    def apply(self, symbols: List[str], data: Dict[str, dict]) -> List[str]:
        raise NotImplementedError


class VolumeFilter(UniverseFilter):
    """Filter symbols by minimum 24h quote volume (USD)."""

    name = "volume"

    def __init__(self, min_volume_usd: float = 5_000_000):
        self.min_volume_usd = min_volume_usd

    def apply(self, symbols: List[str], data: Dict[str, dict]) -> List[str]:
        filtered = []
        for sym in symbols:
            vol = data.get(sym, {}).get("quote_volume_24h", 0)
            if vol >= self.min_volume_usd:
                filtered.append(sym)
        return filtered


class VolatilityFilter(UniverseFilter):
    """Filter symbols by realized volatility range (annualized)."""

    name = "volatility"

    def __init__(
        self,
        min_vol: float = 0.10,
        max_vol: float = 3.0,
        vol_window: int = 20,
    ):
        self.min_vol = min_vol
        self.max_vol = max_vol
        self.vol_window = vol_window

    def apply(self, symbols: List[str], data: Dict[str, dict]) -> List[str]:
        filtered = []
        for sym in symbols:
            vol = data.get(sym, {}).get("realized_vol_annualized", None)
            if vol is None:
                filtered.append(sym)  # no data — pass through
                continue
            if self.min_vol <= vol <= self.max_vol:
                filtered.append(sym)
        return filtered


class RegimeFilter(UniverseFilter):
    """Adjust universe size based on market regime.

    Bull: expand universe (more risk-on assets qualify)
    Bear: shrink universe (flight to quality, majors only)
    Range: moderate universe
    """

    name = "regime"

    # Regime multipliers for top_n
    REGIME_MULTIPLIERS = {
        "bull": 1.3,
        "bear": 0.6,
        "range": 1.0,
        "crisis": 0.4,
    }

    def __init__(self, regime: str = "range"):
        self.regime = regime

    def apply(self, symbols: List[str], data: Dict[str, dict]) -> List[str]:
        # Regime filter doesn't remove symbols — it adjusts top_n downstream
        return symbols

    def get_multiplier(self) -> float:
        return self.REGIME_MULTIPLIERS.get(self.regime, 1.0)


class TierFilter(UniverseFilter):
    """Prefer major/tier-1 symbols, optionally include alts."""

    name = "tier"

    def __init__(self, min_tier: str = "alt"):
        self.tier_priority = {"major": 0, "alt": 1, "defi": 2, "meme": 3}
        self.min_tier = min_tier

    def apply(self, symbols: List[str], data: Dict[str, dict]) -> List[str]:
        filtered = []
        min_rank = self.tier_priority.get(self.min_tier, 2)
        for sym in symbols:
            tier = data.get(sym, {}).get("tier", "alt")
            rank = self.tier_priority.get(tier, 2)
            if rank <= min_rank:
                filtered.append(sym)
        return filtered


class SpreadFilter(UniverseFilter):
    """Filter out symbols with excessively wide spreads (low liquidity proxy)."""

    name = "spread"

    def __init__(self, max_spread_bps: float = 50.0):
        self.max_spread_bps = max_spread_bps

    def apply(self, symbols: List[str], data: Dict[str, dict]) -> List[str]:
        filtered = []
        for sym in symbols:
            spread = data.get(sym, {}).get("spread_bps", None)
            if spread is None:
                filtered.append(sym)  # no data — pass through
                continue
            if spread <= self.max_spread_bps:
                filtered.append(sym)
        return filtered


# ---------------------------------------------------------------------------
# Universe Selector
# ---------------------------------------------------------------------------

class DynamicUniverseSelector:
    """Select trading universe dynamically from config symbols + live data.

    Pipeline:
      1. Start with all symbols from config for the requested asset class
      2. Apply filters (volume, volatility, tier, spread)
      3. Sort by composite score (volume + volatility + tier)
      4. Take top_n (adjusted by regime)
      5. Always include configured majors regardless of filters
    """

    def __init__(self, cache_path: Optional[Path] = None):
        self.cache_path = cache_path or UNIVERSE_CACHE_PATH
        self._cache: Optional[Dict] = None

    def _get_base_symbols(self, asset_class: str) -> Dict[str, dict]:
        """Get base symbol universe from config (with safe attribute access)."""
        if asset_class == "crypto":
            return getattr(config, "CRYPTO_SYMBOLS", {})
        elif asset_class == "forex":
            return getattr(config, "FOREX_SYMBOLS", {})
        elif asset_class in ("equity", "stock"):
            return getattr(config, "EQUITY_SYMBOLS", {})
        elif asset_class == "commodity":
            return getattr(config, "COMMODITY_SYMBOLS", {})
        elif asset_class == "futures":
            return getattr(config, "FUTURES_SYMBOLS", {})
        elif asset_class == "etf":
            return getattr(config, "ETF_SYMBOLS", {})
        elif asset_class == "bond":
            return getattr(config, "BOND_SYMBOLS", {})
        else:
            return getattr(config, "ALL_SYMBOLS", getattr(config, "CRYPTO_SYMBOLS", {}))

    def _fetch_live_data(self, symbols: Dict[str, dict]) -> Dict[str, dict]:
        """Fetch live volume/volatility data from Binance API.

        Returns dict of {symbol_key: {quote_volume_24h, realized_vol, ...}}
        """
        live_data: Dict[str, dict] = {}

        # Try to load from cache first
        if self._load_cache():
            cache = self._cache or {}
            cache_age = (datetime.now(timezone.utc) - datetime.fromisoformat(
                cache.get("timestamp", "2000-01-01T00:00:00Z").replace("Z", "+00:00")
            )).total_seconds()
            if cache_age < CACHE_TTL_SECONDS:
                return cache.get("data", {})

        # Fetch from Binance 24h ticker
        binance_data = self._fetch_binance_24h()
        for sym_key, sym_meta in symbols.items():
            binance_sym = sym_meta.get("binance", "")
            if binance_sym and binance_sym in binance_data:
                live_data[sym_key] = binance_data[binance_sym]

            # Add config-level metadata
            if sym_key not in live_data:
                live_data[sym_key] = {}
            live_data[sym_key]["tier"] = sym_meta.get("tier", "alt")
            live_data[sym_key]["cat"] = sym_meta.get("cat", "crypto")

        # Save cache
        self._save_cache(live_data)
        return live_data

    def _fetch_binance_24h(self) -> Dict[str, dict]:
        """Fetch 24h ticker data from Binance for all USDT pairs."""
        result: Dict[str, dict] = {}
        try:
            raw = config.fetch_binance_json("/api/v3/ticker/24hr")
            if not raw or not isinstance(raw, list):
                return result

            for item in raw:
                sym = item.get("symbol", "")
                if not sym.endswith("USDT"):
                    continue
                quote_vol = float(item.get("quoteVolume", 0))
                price = float(item.get("lastPrice", 0))
                high = float(item.get("highPrice", 0))
                low = float(item.get("lowPrice", 0))
                # Compute daily vol proxy
                daily_range_pct = (high - low) / price if price > 0 else 0
                # Annualize: daily_range * sqrt(365) as rough proxy
                vol_annualized = daily_range_pct * np.sqrt(365) if price > 0 else 0

                # Spread proxy: ask - bid (not available in 24h ticker, estimate from range)
                result[sym] = {
                    "quote_volume_24h": quote_vol,
                    "price": price,
                    "daily_range_pct": daily_range_pct,
                    "realized_vol_annualized": vol_annualized,
                }
        except Exception as e:
            logger.warning("Failed to fetch Binance 24h data: %s", e)
        return result

    def _compute_composite_score(
        self, sym: str, live_data: Dict[str, dict]
    ) -> float:
        """Compute composite ranking score for a symbol.

        Score = volume_rank * 0.4 + vol_suitability * 0.3 + tier_bonus * 0.3
        """
        d = live_data.get(sym, {})
        vol = d.get("quote_volume_24h", 0)
        vol_ann = d.get("realized_vol_annualized", 1.0)
        tier = d.get("tier", "alt")

        # Volume score: log-scale (1M = 0.5, 100M = 1.0, 1B+ = 1.5)
        vol_score = min(np.log10(max(vol, 1)) / 10, 1.5)

        # Vol suitability: sweet spot around 0.5-1.5 annualized
        vol_suitability = 1.0 - min(abs(vol_ann - 0.8) / 2.0, 1.0)

        # Tier bonus
        tier_bonus = {"major": 1.0, "alt": 0.5, "defi": 0.4, "meme": 0.2}.get(
            tier, 0.3
        )

        return vol_score * 0.4 + vol_suitability * 0.3 + tier_bonus * 0.3

    def select(
        self,
        asset_class: str = "crypto",
        top_n: int = 30,
        regime: str = "range",
        min_volume_usd: float = 3_000_000,
        max_spread_bps: float = 100.0,
        always_include_majors: bool = True,
    ) -> List[str]:
        """Select top symbols for trading based on dynamic criteria.

        Args:
            asset_class: Which universe to select from
            top_n: Maximum number of symbols to return
            regime: Current market regime (bull/bear/range/crisis)
            min_volume_usd: Minimum 24h volume filter
            max_spread_bps: Maximum spread filter
            always_include_majors: Always include tier=major symbols

        Returns:
            List of symbol keys (config format, e.g. "BTC-USD")
        """
        base = self._get_base_symbols(asset_class)
        if not base:
            logger.warning("No symbols found for asset_class=%s", asset_class)
            return []

        # Fetch live data
        live_data = self._fetch_live_data(base)

        # Build symbol list
        symbols = list(base.keys())

        # Always-include majors
        majors = [s for s in symbols if base[s].get("tier") == "major"] if always_include_majors else []

        # Apply filters
        filters = [
            VolumeFilter(min_volume_usd=min_volume_usd),
            VolatilityFilter(min_vol=0.05, max_vol=5.0),
            TierFilter(min_tier="meme"),  # Include all tiers for crypto
            SpreadFilter(max_spread_bps=max_spread_bps),
        ]

        filtered = symbols
        for f in filters:
            filtered = f.apply(filtered, live_data)

        # Score and rank
        scored = [(sym, self._compute_composite_score(sym, live_data)) for sym in filtered]
        scored.sort(key=lambda x: x[1], reverse=True)

        # Adjust top_n by regime
        regime_mult = RegimeFilter(regime=regime).get_multiplier()
        adjusted_n = max(5, int(top_n * regime_mult))

        # Take top N, ensuring majors are included
        selected = [s for s, _ in scored[:adjusted_n]]
        for m in majors:
            if m not in selected:
                selected.append(m)

        # Trim to top_n if exceeded
        selected = selected[:max(top_n, len(majors))]

        logger.info(
            "Dynamic universe: %s, regime=%s, selected %d/%d symbols",
            asset_class, regime, len(selected), len(symbols),
        )
        return selected

    def get_regime(self) -> str:
        """Detect current market regime from BTC price vs 200d SMA.

        Simplified regime detection:
        - bull: BTC > 200d SMA, vol < 60%
        - bear: BTC < 200d SMA
        - crisis: BTC < 200d SMA + vol > 80%
        - range: default
        """
        try:
            raw = config.fetch_binance_json("/api/v3/klines?symbol=BTCUSDT&interval=1d&limit=200")
            if not raw or not isinstance(raw, list) or len(raw) < 200:
                return "range"

            closes = [float(k[4]) for k in raw]
            sma_200 = np.mean(closes)
            current = closes[-1]

            # Annualized vol from last 20 days
            returns = np.diff(np.log(closes[-20:]))
            vol_ann = np.std(returns) * np.sqrt(365) * 100  # in %

            if current > sma_200 and vol_ann < 60:
                return "bull"
            elif current < sma_200 and vol_ann > 80:
                return "crisis"
            elif current < sma_200:
                return "bear"
            else:
                return "range"
        except Exception:
            return "range"

    # -- Cache --

    def _load_cache(self) -> bool:
        if self._cache is not None:
            return True
        try:
            if self.cache_path.exists():
                self._cache = json.loads(self.cache_path.read_text(encoding="utf-8"))
                return True
        except Exception:
            pass
        return False

    def _save_cache(self, data: Dict[str, dict]) -> None:
        try:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache = {
                "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "data": data,
            }
            self.cache_path.write_text(json.dumps(cache, indent=2), encoding="utf-8")
            self._cache = cache
        except Exception as e:
            logger.warning("Failed to save universe cache: %s", e)


# ---------------------------------------------------------------------------
# Backward-compatible API for scanner.py integration
# ---------------------------------------------------------------------------

# Cache for the old-style dynamic universe output
_OUTPUT_PATH = DATA_DIR / "dynamic_universe.json"


def _config_symbols_as_yfinance() -> list[str]:
    """Build yfinance ticker list from config CRYPTO_SYMBOLS.

    Used as fallback when dynamic_universe.json is missing, stale, or collapsed.
    Maps config Binance symbol -> yfinance ticker (e.g. "BTCUSDT" -> "BTC-USD").
    Only adds a ticker once: Binance mapping takes priority; yf_ticker only
    used when binance_sym is absent or empty.
    """
    try:
        symbols = []
        for _yf_ticker, meta in config.CRYPTO_SYMBOLS.items():
            binance_sym = meta.get("binance", "")
            if binance_sym and binance_sym.endswith("USDT"):
                base = binance_sym.replace("USDT", "")
                symbols.append(f"{base}-USD")
            elif _yf_ticker:  # Only when no Binance mapping — avoid double-add
                symbols.append(_yf_ticker)
        return sorted(set(symbols))
    except Exception:
        return []


def load_dynamic_symbols() -> list[str]:
    """Load dynamic symbols from cached JSON. Returns yfinance ticker list.

    Called by scanner.py to supplement the static symbol list.
    Falls back to config-based symbols if file doesn't exist, is stale (>2h),
    or is malformed (empty dynamic_yf_map but has merged_symbols).
    """
    import time as _time
    try:
        if not _OUTPUT_PATH.exists():
            # No cache — fall back to config Binance symbols as yfinance tickers
            return _config_symbols_as_yfinance()
        file_age_s = _time.time() - _OUTPUT_PATH.stat().st_mtime
        if file_age_s > 7200:
            return _config_symbols_as_yfinance()
        data = json.loads(_OUTPUT_PATH.read_text(encoding="utf-8"))
        yf_map = data.get("dynamic_yf_map", {})
        if yf_map:
            return list(yf_map.values())
        # Malformed / collapsed cache (e.g. dynamic_yf_map empty but merged_symbols exist).
        # Build yfinance tickers from merged_symbols (Binance format: "BTCUSDT" -> "BTC-USD").
        merged = data.get("merged_symbols", [])
        if merged:
            return [f"{s.replace('USDT', '')}-USD" for s in merged if s.endswith('USDT')]
        # Total collapse — fall back to config
        return _config_symbols_as_yfinance()
    except Exception:
        return _config_symbols_as_yfinance()


def load_dynamic_symbol_meta() -> dict[str, dict]:
    """Load dynamic symbols with metadata for config integration.

    Same fallback logic as load_dynamic_symbols — never returns empty on error.
    """
    import time as _time
    try:
        if not _OUTPUT_PATH.exists():
            return _build_meta_from_config()
        file_age_s = _time.time() - _OUTPUT_PATH.stat().st_mtime
        if file_age_s > 7200:
            return _build_meta_from_config()
        data = json.loads(_OUTPUT_PATH.read_text(encoding="utf-8"))
        yf_map = data.get("dynamic_yf_map", {})
        rankings = {r["symbol"]: r for r in data.get("rankings", [])}
        meta = {}
        for binance_sym, yf_ticker in yf_map.items():
            base = binance_sym.replace("USDT", "")
            ranking = rankings.get(binance_sym, {})
            meta[yf_ticker] = {
                "name": base,
                "tier": "dynamic",
                "cat": "crypto",
                "binance": binance_sym,
                "hotness_score": ranking.get("hotness_score", 0),
                "dynamic": True,
            }
        if meta:
            return meta
        # Malformed cache — build from merged_symbols or config
        merged = data.get("merged_symbols", [])
        if merged:
            for sym in merged:
                if not sym.endswith("USDT"):
                    continue
                base = sym.replace("USDT", "")
                yf = f"{base}-USD"
                meta[yf] = {
                    "name": base, "tier": "dynamic", "cat": "crypto",
                    "binance": sym, "hotness_score": 0, "dynamic": True,
                }
            if meta:
                return meta
        return _build_meta_from_config()
    except Exception:
        return _build_meta_from_config()


def _build_meta_from_config() -> Dict[str, dict]:
    """Build symbol metadata dict from config CRYPTO_SYMBOLS.

    Used as fallback when dynamic_universe.json is missing or malformed.
    Binance mapping takes priority; yf_ticker only used when binance_sym absent.
    """
    meta = {}
    try:
        for yf_ticker, sym_meta in config.CRYPTO_SYMBOLS.items():
            binance_sym = sym_meta.get("binance", "")
            if binance_sym and binance_sym.endswith("USDT"):
                base = binance_sym.replace("USDT", "")
                binance_out = binance_sym
            elif yf_ticker:  # Only when no Binance mapping — avoid overwriting
                base = yf_ticker.replace("-USD", "")
                binance_out = ""
            else:
                continue
            if not base:  # Guard against empty base (e.g. binance_sym="")
                base = yf_ticker or "unknown"
            meta[yf_ticker] = {
                "name": base,
                "tier": sym_meta.get("tier", "alt"),
                "cat": sym_meta.get("cat", "crypto"),
                "binance": binance_out,
                "hotness_score": 0,
                "dynamic": False,
            }
    except Exception:
        pass
    return meta


def generate_dynamic_universe() -> dict:
    """Generate full dynamic universe dict (backward-compatible with scanner.py).

    Uses the new DynamicUniverseSelector internally but outputs in the
    legacy format expected by scanner.py and load_dynamic_symbols().

    If Binance fetch fails (core_binance remains empty), falls back to
    config CRYPTO_SYMBOLS to ensure the universe is never empty.
    """
    selector = DynamicUniverseSelector()
    regime = selector.get_regime()

    # Fetch all Binance USDT pairs
    binance_data = selector._fetch_binance_24h()

    # Get core symbols from config (always available — not API dependent)
    core_binance = set()
    for _yf_ticker, meta in config.CRYPTO_SYMBOLS.items():
        binance_sym = meta.get("binance", "")
        if binance_sym:
            core_binance.add(binance_sym)

    # If Binance fetch failed, core_binance should still have symbols from config.
    # Guard: if core_binance is empty (config also has no binance mappings), build
    # fallback from yfinance tickers directly.
    if not core_binance:
        logger.warning(
            "generate_dynamic_universe: no binance mappings in CRYPTO_SYMBOLS, "
            "using config tickers as symbols directly"
        )
        core_binance = set(config.CRYPTO_SYMBOLS.keys())  # yfinance tickers as pseudo-Binance

    # Rank all non-core symbols (only if Binance data is available)
    ranked = []
    if binance_data:
        for sym, d in binance_data.items():
            if sym in core_binance:
                continue
            vol = d.get("quote_volume_24h", 0)
            price = d.get("price", 0)
            if vol < 1_000_000 or price < 0.001:
                continue
            score = d.get("realized_vol_annualized", 0) * 0.3 + min(vol / 1e8, 1.0) * 0.7
            ranked.append({
                "symbol": sym,
                "price": price,
                "volume_usd": vol,
                "price_change_pct": 0,
                "hotness_score": round(score, 3),
            })
        ranked.sort(key=lambda t: t["hotness_score"], reverse=True)
    else:
        logger.warning(
            "generate_dynamic_universe: Binance fetch returned empty, "
            "universe will be core-only (%d symbols)",
            len(core_binance),
        )

    # Top 50 non-core
    dynamic_picks = ranked[:50]
    dynamic_syms = {t["symbol"] for t in dynamic_picks}

    # Determine merged: if we have dynamic picks use them; otherwise just core
    if dynamic_syms:
        merged = sorted(core_binance | dynamic_syms)
    else:
        # No dynamic data — use all config symbols as merged
        all_syms = set()
        for _yf_ticker, meta in config.CRYPTO_SYMBOLS.items():
            bn = meta.get("binance", "")
            if bn:
                all_syms.add(bn)
            elif _yf_ticker:
                all_syms.add(_yf_ticker)
        merged = sorted(all_syms) if all_syms else sorted(core_binance)

    def _build_yf(binance_sym: str) -> str:
        base = binance_sym.replace("USDT", "")
        return f"{base}-USD"

    result = {
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "core_count": len(core_binance),
        "dynamic_count": len(dynamic_picks),
        "total_unique": len(merged),
        "core_symbols": sorted(core_binance),
        "dynamic_symbols": [t["symbol"] for t in dynamic_picks],
        "merged_symbols": merged,
        "dynamic_yf_map": {t["symbol"]: _build_yf(t["symbol"]) for t in dynamic_picks},
        "rankings": dynamic_picks,
    }

    # Save
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        _OUTPUT_PATH.write_text(json.dumps(result, indent=2), encoding="utf-8")
    except Exception as e:
        logger.warning("Failed to write dynamic_universe.json: %s", e)

    return result


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> int:
    """Run dynamic universe selection and print results."""
    selector = DynamicUniverseSelector()
    regime = selector.get_regime()
    print(f"Detected regime: {regime}")

    for asset_class in ["crypto", "forex", "etf", "commodity", "bond"]:
        symbols = selector.select(asset_class, top_n=30, regime=regime)
        print(f"\n{asset_class.upper()} ({len(symbols)} symbols):")
        for sym in symbols[:10]:
            print(f"  {sym}")
        if len(symbols) > 10:
            print(f"  ... +{len(symbols) - 10} more")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
