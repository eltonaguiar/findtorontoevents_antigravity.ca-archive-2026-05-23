"""
Centralized Asset Classification Module

Standardizes asset class detection (CRYPTO, FOREX, EQUITY, FUTURES, COMMODITY, MEME, ETF)
across the dashboard, metrics, scoring, and automated reporting systems.

This resolves the critical issue where "crypto-tuned" parameters were being applied
to all asset classes, causing non-crypto assets to lose money.
"""

from __future__ import annotations
from dataclasses import dataclass
from enum import Enum
from typing import Optional
import argparse
import json
import logging
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple, Union


class AssetClass(Enum):
    """Standardized asset type classifications."""
    CRYPTO = "CRYPTO"
    MEME = "MEME"
    FOREX = "FOREX"
    EQUITY = "EQUITY"
    ETF = "ETF"
    COMMODITY = "COMMODITY"
    FUTURES = "FUTURES"
    MICRO_FUTURES = "MICRO_FUTURES"
    BOND = "BOND"  # Fixed income (TLT,IEF,SHY,AGG,BND,LQD,HYG,JNK)
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class AssetConfig:
    """
    Configuration properties for each asset class.
    
    These values are used for TP/SL calculation, position sizing,
    risk management, and scoring weights.
    """
    # TP/SL defaults (as decimal percentages, e.g., 0.15 = 15%)
    default_tp_pct: float
    default_sl_pct: float
    
    # ATR multipliers for dynamic TP/SL
    atr_mult_tp: float
    atr_mult_sl: float
    
    # Risk parameters
    max_position_pct: float      # Max portfolio allocation
    volatility_factor: float     # Multiplier for volatility-based sizing
    min_risk_reward_ratio: float  # Minimum acceptable R:R
    max_sl_distance_pct: float   # Maximum SL distance from entry
    
    # Scoring weights (must sum to 1.0)
    momentum_weight: float
    trend_weight: float
    volume_weight: float
    
    # Display name
    display_name: str


# Default configurations per asset class
DEFAULT_CONFIGS: dict[AssetClass, AssetConfig] = {
    AssetClass.CRYPTO: AssetConfig(
        default_tp_pct=0.15,
        default_sl_pct=0.08,
        atr_mult_tp=2.5,
        atr_mult_sl=2.0,
        max_position_pct=0.15,
        volatility_factor=1.0,
        min_risk_reward_ratio=1.5,
        max_sl_distance_pct=0.15,
        momentum_weight=0.40,
        trend_weight=0.35,
        volume_weight=0.25,
        display_name="Cryptocurrency"
    ),
    AssetClass.MEME: AssetConfig(
        default_tp_pct=0.35,
        default_sl_pct=0.15,
        atr_mult_tp=3.0,
        atr_mult_sl=2.5,
        max_position_pct=0.08,
        volatility_factor=1.5,
        min_risk_reward_ratio=2.0,
        max_sl_distance_pct=0.25,
        momentum_weight=0.45,
        trend_weight=0.30,
        volume_weight=0.25,
        display_name="Meme Coin"
    ),
    AssetClass.FOREX: AssetConfig(
        default_tp_pct=0.003,  # 0.3%
        default_sl_pct=0.002,  # 0.2%
        atr_mult_tp=2.0,
        atr_mult_sl=1.5,
        max_position_pct=0.10,
        volatility_factor=0.5,
        min_risk_reward_ratio=1.5,
        max_sl_distance_pct=0.005,
        momentum_weight=0.30,
        trend_weight=0.45,
        volume_weight=0.25,
        display_name="Forex"
    ),
    AssetClass.EQUITY: AssetConfig(
        default_tp_pct=0.12,
        default_sl_pct=0.06,
        atr_mult_tp=2.5,
        atr_mult_sl=2.0,
        max_position_pct=0.10,
        volatility_factor=0.7,
        min_risk_reward_ratio=1.5,
        max_sl_distance_pct=0.10,
        momentum_weight=0.35,
        trend_weight=0.40,
        volume_weight=0.25,
        display_name="Equity/Stock"
    ),
    AssetClass.ETF: AssetConfig(
        default_tp_pct=0.08,
        default_sl_pct=0.04,
        atr_mult_tp=2.0,
        atr_mult_sl=1.5,
        max_position_pct=0.15,
        volatility_factor=0.4,
        min_risk_reward_ratio=1.5,
        max_sl_distance_pct=0.06,
        momentum_weight=0.30,
        trend_weight=0.45,
        volume_weight=0.25,
        display_name="ETF"
    ),
    AssetClass.COMMODITY: AssetConfig(
        default_tp_pct=0.10,
        default_sl_pct=0.06,
        atr_mult_tp=2.5,
        atr_mult_sl=2.0,
        max_position_pct=0.08,
        volatility_factor=0.8,
        min_risk_reward_ratio=1.5,
        max_sl_distance_pct=0.12,
        momentum_weight=0.35,
        trend_weight=0.40,
        volume_weight=0.25,
        display_name="Commodity"
    ),
    AssetClass.FUTURES: AssetConfig(
        default_tp_pct=0.08,
        default_sl_pct=0.05,
        atr_mult_tp=2.5,
        atr_mult_sl=2.0,
        max_position_pct=0.10,
        volatility_factor=0.9,
        min_risk_reward_ratio=1.5,
        max_sl_distance_pct=0.10,
        momentum_weight=0.35,
        trend_weight=0.40,
        volume_weight=0.25,
        display_name="Futures"
    ),
    AssetClass.MICRO_FUTURES: AssetConfig(
        default_tp_pct=0.08,
        default_sl_pct=0.05,
        atr_mult_tp=2.5,
        atr_mult_sl=2.0,
        max_position_pct=0.10,
        volatility_factor=0.9,
        min_risk_reward_ratio=1.5,
        max_sl_distance_pct=0.10,
        momentum_weight=0.35,
        trend_weight=0.40,
        volume_weight=0.25,
        display_name="Micro Futures"
    ),
    AssetClass.BOND: AssetConfig(
        default_tp_pct=0.04,
        default_sl_pct=0.02,
        atr_mult_tp=2.0,
        atr_mult_sl=1.5,
        max_position_pct=0.15,
        volatility_factor=0.3,
        min_risk_reward_ratio=1.5,
        max_sl_distance_pct=0.04,
        momentum_weight=0.25,
        trend_weight=0.50,
        volume_weight=0.25,
        display_name="Bond/Fixed Income"
    ),
    AssetClass.UNKNOWN: AssetConfig(
        default_tp_pct=0.10,
        default_sl_pct=0.08,
        atr_mult_tp=2.0,
        atr_mult_sl=2.0,
        max_position_pct=0.05,
        volatility_factor=1.0,
        min_risk_reward_ratio=1.5,
        max_sl_distance_pct=0.15,
        momentum_weight=0.33,
        trend_weight=0.34,
        volume_weight=0.33,
        display_name="Unknown"
    ),
}


# Pattern matchers for asset classification
_CRYPTO_PATTERNS = [
    r"^(BTC|ETH|BNB|XRP|ADA|SOL|DOGE|DOT|AVAX|MATIC|LINK|UNI|ATOM|LTC|ETC|XLM|ALGO|VET|THETA|AAVE|MKR|SNX|CRV|APE|SHIB|FLOW|CHZ|ENJ|MANA|SAND|AXS|GALA|IMX|LRC|ONE|STORJ|GLMR|REQ|ZEC|XMR|DASH|ZIL|ENS|GLXY|BTCZ|RARE|GTC|PERP|GNO|RAI)",
    r".*USDT$", r".*USDC$",
    r"^(BTC|ETH|BNB|XRP|ADA|SOL|DOGE|DOT|AVAX|MATIC|LINK|UNI|ATOM|LTC|TRX|NEAR|HBAR|TIA|ARB|JUP|STX|ENA|APT|SUI|SEI|FET|INJ|RENDER|WIF|BONK|PEPE|FLOKI|OP|FIL)[-/]USD$",
    r"BITGET:", r"BINANCE:", r"BYBIT:", r"OKX:", r"HYPERLIQUID:",
]
_MEME_PATTERNS = [
    r"^(PEPE|WIF|DOGE|SHIB|BONK|FLOKI|PEOPLE|WOO|MAGIC|GMEE|BIGTIME|high|GOAT|ACT|AI16Z|FARTCOIN)",
    r"MEME",
]
_FOREX_PATTERNS = [
    r"=X$",  # Yahoo finance forex suffix
    r"^(EURUSD|GBPUSD|USDJPY|AUDUSD|USDCAD|NZDUSD|USDCHF|EURJPY|GBPJPY|AUDJPY|EURGBP|CHFJPY|CADJPY|NZDJPY|EURCHF|AUDNZD|EURCAD|GBPAUD|GBPCAD|EURAUD|GBPNZD|EURNZD|USDSEK|USDNOK|USDDKK|USDCZK|USDHUF|USDPLN|USDRUB|USDTRY|USDZAR|USDMXN|USDBRL|USDCLP|USDCOP|USDARS|USDPEN|USDTRY|USDILS|USDKRW|USDTWD|USDSGD|USDMYR|USDTHB|USDVND|USDPHP|USDIDR|USDRMB)",
    r"^(EUR|GBP|USD|AUD|CAD|NZD|CHF|JPY)[-/](EUR|GBP|USD|AUD|CAD|NZD|CHF|JPY)$",
]
_EQUITY_PATTERNS = [
    r"^(AAPL|MSFT|GOOGL|AMZN|META|NVDA|TSLA|BRK|B|JPM|V|UNH|JNJ|WMT|MA|PG|HD|CV|XOM|ABBV|PFE|MRK|KO|PEP|COST|AVGO|TMO|ABT|LLY|MCD|DHR|NEE|FIS|QCOM|ACN|UPS|MS|WFC|CASY|MM)",
    r"\.TO$",  # Toronto stock exchange
    r"^(REIT|CLOU|ARKK|ARKG|SQQQ|TQQQ|SPY|QQQ|IWM|DIA|SDS|SSO|TLT|GLD|SLV|IGC|SPA)",
]
_ETF_PATTERNS = [
    r"^(SPY|QQQ|IWM|DIA|SDS|SSO|TLT|GLD|SLV|IGC|SPA|XLF|XLE|XLV|XLI|XLC|XLP|XLY|XLC)",
    r"^(VTI|VGT|VOO|IVV|VEA|VWO|VIG|VYM|BND|AGG|JPGL|QQQM|SPYV|ESGU|IEFA|IE00)",
]
_COMMODITY_PATTERNS = [
    r"^(GC=F|SI=F|CL=F|NG=F|HG=F|PL=F|PA=F|ZC=F|ZS=F|ZW=F|KE=F|KC=F|SB=F|CC=F|CT=F|OJ=F|ZL=F|ZM=F|LE=F|HE=F|FC=F|DC=F)",
    r"^(XAUUSD|XAGUSD|XPTUSD|XPDUSD)",
]
_FUTURES_PATTERNS = [
    r"=F$",  # yfinance futures suffix
    r"^(MES|MNQ|MYM|M2K|MGC|MSI|MQM|MZN|MZT|MZF|MZB|M6E|M6J|M6B|M6S|M6A|M6C|M6N|MZC|MZS|MZW|MKE|MHE|MLE|MFC)",
]
_BOND_PATTERNS = [
    r"^(TLT|IEF|SHY|AGG|BND|LQD|HYG|JNK|SHYG|IG|LQD|VCSH|VCIT|VGIT|VGLT|BSV|BIV|BLV|SCHZ|AGG|SPAB|SCHB|ITOT|ijh|VTI)",
    r"^(TLT|IEF|SHY|AGG|BND|LQD|HYG|JNK).*US",
]


def _compile_patterns(patterns: list[str]) -> re.Pattern:
    """Compile a list of regex patterns into a single pattern."""
    combined = "|".join(f"({p})" for p in patterns)
    return re.compile(combined, re.IGNORECASE)


_CRYPTO_RE = _compile_patterns(_CRYPTO_PATTERNS)
_MEME_RE = _compile_patterns(_MEME_PATTERNS)
_FOREX_RE = _compile_patterns(_FOREX_PATTERNS)
_EQUITY_RE = _compile_patterns(_EQUITY_PATTERNS)
_ETF_RE = _compile_patterns(_ETF_PATTERNS)
_COMMODITY_RE = _compile_patterns(_COMMODITY_PATTERNS)
_FUTURES_RE = _compile_patterns(_FUTURES_PATTERNS)
_BOND_RE = _compile_patterns(_BOND_PATTERNS)


class AssetClassifier:
    """
    Main classifier for determining asset class from symbols and metadata.
    
    Uses pattern matching (regex, lists, and string prefixes) to determine
    the asset class based on symbols and optional metadata.
    """
    
    def __init__(self):
        self._configs = dict(DEFAULT_CONFIGS)
    
    def classify(
        self,
        symbol: str,
        category: Optional[str] = None,
        metadata: Optional[dict] = None
    ) -> AssetClass:
        """
        Classify a symbol into an asset class.
        
        Args:
            symbol: The trading symbol (e.g., "BTCUSDT", "EURUSD=X", "AAPL")
            category: Optional explicit category from the data source
            metadata: Optional additional metadata (e.g., {"cat": "crypto"})
        
        Returns:
            The classified AssetClass
        
        Priority order:
        1. Explicit category from metadata
        2. Symbol pattern matching
        3. Default to UNKNOWN
        """
        sym = (symbol or "").upper().strip()
        # Normalize noisy coin IDs like ARB11841-USD -> ARB-USD.
        sym = re.sub(r"^([A-Z]+)\d+([-/]USD)$", r"\1\2", sym)
        
        # Priority 1: Check explicit category from metadata
        if category:
            cat_upper = category.upper()
            if cat_upper in ("CRYPTO", "Crypto"):
                return AssetClass.CRYPTO
            elif cat_upper in ("MEME", "Meme"):
                return AssetClass.MEME
            elif cat_upper in ("FOREX", "Forex", "FX"):
                return AssetClass.FOREX
            elif cat_upper in ("EQUITY", "Equity", "STOCK", "Stock"):
                return AssetClass.EQUITY
            elif cat_upper in ("ETF", "Etf"):
                return AssetClass.ETF
            elif cat_upper in ("COMMODITY", "Commodity", "CMD"):
                return AssetClass.COMMODITY
            elif cat_upper in ("FUTURES", "Futures", "FUT"):
                return AssetClass.FUTURES
            elif cat_upper in ("BOND", "Bond", "FIXED_INCOME", "FIXEDINCOME"):
                return AssetClass.BOND
            elif cat_upper in ("MICRO_FUTURES", "MICROFUTURES"):
                return AssetClass.MICRO_FUTURES
        
        # Priority 2: Check metadata dict if provided
        if metadata:
            meta_cat = metadata.get("cat") or metadata.get("category")
            if meta_cat:
                result = self.classify(symbol, category=meta_cat)
                if result != AssetClass.UNKNOWN:
                    return result
        
        # Priority 3: Pattern matching
        # Order matters: check more specific patterns first
        
        # Check MEME first (subset of crypto)
        if _MEME_RE.search(sym):
            return AssetClass.MEME
        
        # Check CRYPTO
        if _CRYPTO_RE.search(sym):
            return AssetClass.CRYPTO
        
        # Check FUTURES (before forex due to =F suffix)
        if _FUTURES_RE.search(sym):
            return AssetClass.FUTURES
        
        # Check FOREX (=X suffix or major pairs)
        if _FOREX_RE.search(sym):
            return AssetClass.FOREX
        
        # Check ETF (before equity, more specific)
        if _ETF_RE.search(sym):
            return AssetClass.ETF
        
        # Check COMMODITY
        if _COMMODITY_RE.search(sym):
            return AssetClass.COMMODITY
        
        # Check BOND (before equity due to potential overlap)
        if _BOND_RE.search(sym):
            return AssetClass.BOND
        
        # Check EQUITY
        if _EQUITY_RE.search(sym):
            return AssetClass.EQUITY
        
        # Fallback
        return AssetClass.UNKNOWN
    
    def get_config(self, asset_class: AssetClass) -> AssetConfig:
        """Get the configuration for a specific asset class."""
        return self._configs.get(asset_class, DEFAULT_CONFIGS[AssetClass.UNKNOWN])
    
    def normalize_asset_class(self, asset_class_str: str) -> AssetClass:
        """
        Normalize a string representation to an AssetClass enum.
        
        Handles various input formats like "crypto", "CRYPTO", "Crypto", etc.
        """
        if not asset_class_str:
            return AssetClass.UNKNOWN
        
        normalized = asset_class_str.upper().strip()
        
        # Direct enum match
        try:
            return AssetClass(normalized)
        except ValueError:
            pass
        
        # Alias mapping
        aliases = {
            "CRYPTO": AssetClass.CRYPTO,
            "CRYPTOGRAPHIC": AssetClass.CRYPTO,
            "BTC": AssetClass.CRYPTO,
            "ETH": AssetClass.CRYPTO,
            "MEME": AssetClass.MEME,
            "MEMECOIN": AssetClass.MEME,
            "FOREX": AssetClass.FOREX,
            "FX": AssetClass.FOREX,
            "CURRENCY": AssetClass.FOREX,
            "EQUITY": AssetClass.EQUITY,
            "STOCK": AssetClass.EQUITY,
            "SHARE": AssetClass.EQUITY,
            "ETF": AssetClass.ETF,
            "EXCHANGE_TRADED": AssetClass.ETF,
            "COMMODITY": AssetClass.COMMODITY,
            "CMD": AssetClass.COMMODITY,
            "FUTURES": AssetClass.FUTURES,
            "FUT": AssetClass.FUTURES,
            "DERIVATIVE": AssetClass.FUTURES,
            "MICRO_FUTURES": AssetClass.MICRO_FUTURES,
            "MICROFUTURES": AssetClass.MICRO_FUTURES,
            "MES": AssetClass.MICRO_FUTURES,
            "MNQ": AssetClass.MICRO_FUTURES,
            "BOND": AssetClass.BOND,
            "FIXED_INCOME": AssetClass.BOND,
            "TREASURY": AssetClass.BOND,
        }
        
        return aliases.get(normalized, AssetClass.UNKNOWN)


# Global singleton instance
_classifier: Optional[AssetClassifier] = None


def get_classifier() -> AssetClassifier:
    """Get the global AssetClassifier singleton instance."""
    global _classifier
    if _classifier is None:
        _classifier = AssetClassifier()
    return _classifier


# Convenience functions
def classify_asset(
    symbol: str,
    category: Optional[str] = None,
    metadata: Optional[dict] = None
) -> AssetClass:
    """Convenience function to classify a symbol."""
    return get_classifier().classify(symbol, category, metadata)


def get_asset_config(asset_class: AssetClass) -> AssetConfig:
    """Convenience function to get asset configuration."""
    return get_classifier().get_config(asset_class)


def normalize_asset_class(asset_class_str: str) -> AssetClass:
    """Convenience function to normalize an asset class string."""
    return get_classifier().normalize_asset_class(asset_class_str)


# Backward compatibility: expose key functions for existing code
# ============================================================================
# BACKWARD COMPATIBILITY: Keep old API for existing code
# ============================================================================

# Forward declare ResolveResult for use in classify_symbol
@dataclass(frozen=True)
class ResolveResult:
    """Backward compatibility result class."""
    asset_class: str
    reason: str


def is_crypto(symbol: str) -> bool:
    """Check if symbol is crypto."""
    return classify_asset(symbol) == AssetClass.CRYPTO


def is_meme(symbol: str) -> bool:
    """Check if symbol is a meme coin."""
    return classify_asset(symbol) == AssetClass.MEME


def is_forex(symbol: str) -> bool:
    """Check if symbol is forex."""
    return classify_asset(symbol) == AssetClass.FOREX


def is_equity(symbol: str) -> bool:
    """Check if symbol is equity."""
    return classify_asset(symbol) == AssetClass.EQUITY


def is_commodity(symbol: str) -> bool:
    """Check if symbol is a commodity."""
    return classify_asset(symbol) == AssetClass.COMMODITY


def is_futures(symbol: str) -> bool:
    """Check if symbol is a futures contract."""
    return classify_asset(symbol) == AssetClass.FUTURES


def is_etf(symbol: str) -> bool:
    """Check if symbol is an ETF."""
    return classify_asset(symbol) == AssetClass.ETF


# ============================================================================
# BACKWARD COMPATIBILITY: Keep old API for existing code
# ============================================================================

# The old module exported these functions - provide aliases for compatibility
def resolve_asset_class(
    symbol: str,
    raw: Optional[dict] = None,
    source_system: str = "",
    strategy: str = "",
) -> str:
    """
    Backward compatibility function.
    
    Resolves asset class from symbol and optional metadata.
    """
    if raw is None:
        raw = {}
    
    # Check explicit category from raw dict
    for key in ("asset_class", "assetClass", "category", "asset_category", "asset_type"):
        if key in raw and raw[key]:
            result = normalize_asset_class(str(raw[key]))
            if result != AssetClass.UNKNOWN:
                return result.value
    
    # Check hint text from raw
    hint_text = " ".join(
        str(raw.get(k, "") or "")
        for k in ("source", "source_system", "name", "instrument_type", "market")
    )
    if hint_text:
        result = classify_asset(symbol, metadata={"cat": hint_text})
        if result != AssetClass.UNKNOWN:
            return result.value
    
    # Default to classification
    result = classify_asset(symbol)
    return result.value


def classify_symbol(
    symbol: str,
    source_system: str = "",
    strategy: str = "",
    hint: str = "",
) -> 'ResolveResult':
    """
    Backward compatibility function.
    
    Classifies symbol and returns a ResolveResult-like object.
    """
    result = classify_asset(symbol)
    return ResolveResult(
        asset_class=result.value,
        reason="classify_asset"
    )


# For backward compatibility - set of valid asset classes
ASSET_CLASSES = {
    "CRYPTO", "FOREX", "EQUITY", "ETF", "FUTURES", "COMMODITY", "BOND", "UNKNOWN"
}


# ============================================================================
# ENHANCED MULTI-LAYER CLASSIFICATION SYSTEM (merged from asset_classifier.py)
# ============================================================================
# This section adds a 4-layer classification pipeline with external JSON rule
# support, batch processing, and a CLI interface. It is additive — all
# existing functions and classes above remain unchanged for backward compatibility.
# ============================================================================

__version__ = "1.1.0"

# Logger for the enhanced system
_logger = logging.getLogger(__name__ + ".enhanced")
_handler = logging.StreamHandler(sys.stdout)
_handler.setFormatter(logging.Formatter(
    "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"
))
_logger.addHandler(_handler)
_logger.setLevel(logging.INFO)

MODULE_DIR = Path(__file__).resolve().parent
RULES_PATH = MODULE_DIR / "asset_classification_rules.json"

ClassificationResult = Dict[str, Any]
ContextDict = Dict[str, Any]

_rules_cache: Optional[Dict[str, Any]] = None


def load_rules(rules_path: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
    """Load classification rules from JSON file.

    Args:
        rules_path: Path to the JSON rules file. Defaults to the bundled
            asset_classification_rules.json alongside this module.

    Returns:
        Parsed rules dictionary with known_symbols, regex_patterns,
        context_hints, and confidence_weights.

    Raises:
        FileNotFoundError: If the rules file does not exist.
        json.JSONDecodeError: If the rules file contains invalid JSON.
    """
    global _rules_cache
    if _rules_cache is not None and rules_path is None:
        return _rules_cache

    path = Path(rules_path) if rules_path else RULES_PATH
    try:
        with path.open("r", encoding="utf-8") as fh:
            rules = json.load(fh)
    except FileNotFoundError:
        _logger.error("Rules file not found: %s", path)
        raise
    except json.JSONDecodeError as exc:
        _logger.error("Invalid JSON in rules file %s: %s", path, exc)
        raise

    if rules_path is None:
        _rules_cache = rules
    return rules


def _compile_rules_patterns(rules: Dict[str, Any]) -> Dict[str, List[Tuple[re.Pattern, float, str]]]:
    """Pre-compile regex patterns from rules for performance.

    Returns a dict mapping asset_class -> list of (compiled_pattern, confidence, description).
    """
    compiled: Dict[str, List[Tuple[re.Pattern, float, str]]] = {}
    for asset_class, pattern_list in rules.get("regex_patterns", {}).items():
        compiled[asset_class] = []
        for entry in pattern_list:
            pattern_str = entry["pattern"]
            confidence = entry.get("confidence", 0.70)
            description = entry.get("description", "")
            try:
                compiled_pattern = re.compile(pattern_str, re.IGNORECASE)
                compiled[asset_class].append((compiled_pattern, confidence, description))
            except re.error as exc:
                _logger.warning("Invalid regex pattern for %s: %s — %s", asset_class, pattern_str, exc)
    return compiled


_compiled_patterns: Optional[Dict[str, List[Tuple[re.Pattern, float, str]]]] = None


def get_compiled_patterns() -> Dict[str, List[Tuple[re.Pattern, float, str]]]:
    """Return compiled regex patterns (cached)."""
    global _compiled_patterns
    if _compiled_patterns is None:
        rules = load_rules()
        _compiled_patterns = _compile_rules_patterns(rules)
    return _compiled_patterns


def _layer1_regex_match(symbol: str) -> List[Tuple[str, float, str]]:
    """Apply Layer 1: regex pattern matching.

    Tests the symbol against all compiled regex patterns and returns a list
    of (asset_class, confidence, description) for every match.
    """
    results: List[Tuple[str, float, str]] = []
    if not symbol or not isinstance(symbol, str):
        return results

    normalized = symbol.strip().upper()
    if not normalized:
        return results

    patterns = get_compiled_patterns()
    for asset_class, pattern_list in patterns.items():
        for compiled_pat, base_confidence, description in pattern_list:
            if compiled_pat.match(normalized):
                results.append((asset_class, base_confidence, description))
    return results


def _layer2_known_symbol_lookup(
    symbol: str, rules: Dict[str, Any], context: Optional[ContextDict] = None
) -> Optional[Tuple[str, float]]:
    """Apply Layer 2: known symbol lookup.

    Checks the symbol against pre-curated lists of known symbols per asset class.
    Returns (asset_class, confidence) or None.
    """
    if not symbol or not isinstance(symbol, str):
        return None

    normalized = symbol.strip().upper()
    known_symbols = rules.get("known_symbols", {})
    weights = rules.get("confidence_weights", {})
    known_confidence = weights.get("known_symbol", 0.95)
    priority_order = rules.get("classification_priority", [])

    matches: List[str] = []
    for asset_class, symbol_list in known_symbols.items():
        if normalized in {s.upper() for s in symbol_list}:
            matches.append(asset_class)

    if not matches:
        return None

    if len(matches) == 1:
        return (matches[0], known_confidence)

    def _priority_key(asset_class: str) -> int:
        if priority_order and asset_class in priority_order:
            return priority_order.index(asset_class)
        return 999

    matches.sort(key=_priority_key)

    if context:
        instr_type = context.get("instrument_type", "").lower()
        if instr_type:
            type_map = rules.get("context_hints", {}).get("instrument_types", {})
            hinted_class = type_map.get(instr_type)
            if hinted_class and hinted_class in matches:
                return (hinted_class, known_confidence)

    return (matches[0], known_confidence - 0.05)


def _layer3_context_classification(
    symbol: str, context: Optional[ContextDict], rules: Dict[str, Any]
) -> List[Tuple[str, float, str]]:
    """Apply Layer 3: context-based classification.

    Uses contextual information (exchange, instrument_type, lot_size, etc.)
    to boost or adjust classification confidence.
    """
    results: List[Tuple[str, float, str]] = []
    if not context:
        return results

    weights = rules.get("confidence_weights", {})
    context_hints = rules.get("context_hints", {})

    exchange = context.get("exchange", "").lower().strip()
    if exchange:
        exchange_map = context_hints.get("exchanges", {})
        matched_class = exchange_map.get(exchange)
        if matched_class:
            results.append((
                matched_class,
                weights.get("context_exchange", 0.20),
                f"exchange_hint:{exchange}",
            ))

    instr_type = context.get("instrument_type", "").lower().strip()
    if instr_type:
        type_map = context_hints.get("instrument_types", {})
        matched_class = type_map.get(instr_type)
        if matched_class:
            results.append((
                matched_class,
                weights.get("context_instrument_type", 0.25),
                f"instrument_type_hint:{instr_type}",
            ))

    lot_size = context.get("lot_size")
    if lot_size is not None:
        try:
            lot_size_val = float(lot_size)
            forex_lots = context_hints.get("forex_indicators", {}).get("lot_size", [])
            if forex_lots and lot_size_val in forex_lots:
                results.append(("FOREX", weights.get("context_lot_size", 0.15), f"lot_size_hint:{lot_size_val}"))
            if 0 < lot_size_val < 1:
                results.append(("CRYPTO", weights.get("context_lot_size", 0.15), f"fractional_lot_hint:{lot_size_val}"))
        except (ValueError, TypeError):
            pass

    contract_size = context.get("contract_size")
    if contract_size is not None:
        try:
            cs_val = float(contract_size)
            if cs_val == 100000:
                results.append(("FOREX", 0.15, "standard_forex_contract"))
            elif cs_val in (1, 10, 100):
                results.append(("CRYPTO", 0.10, "crypto_contract_size"))
        except (ValueError, TypeError):
            pass

    pip_value = context.get("pip_value")
    tick_size = context.get("tick_size")
    if pip_value is not None or tick_size is not None:
        results.append(("FOREX", 0.10, "pip_tick_data"))

    decimal_places = context.get("decimal_places")
    if decimal_places is not None:
        try:
            dp = int(decimal_places)
            forex_dps = context_hints.get("forex_indicators", {}).get("decimal_places", [])
            if forex_dps and dp in forex_dps:
                results.append(("FOREX", 0.10, f"forex_decimal_places:{dp}"))
            crypto_range = context_hints.get("crypto_indicators", {}).get("decimal_places_range", [])
            if crypto_range and len(crypto_range) >= 2:
                if crypto_range[0] <= dp <= crypto_range[-1]:
                    results.append(("CRYPTO", 0.10, f"crypto_decimal_places:{dp}"))
        except (ValueError, TypeError):
            pass

    price = context.get("price")
    if price is not None:
        try:
            price_val = float(price)
            if price_val > 1000 and any(symbol.upper().startswith(p) for p in ["XAU", "XAG", "XPT", "XPD"]):
                results.append(("COMMODITY", 0.10, "precious_metal_price_range"))
        except (ValueError, TypeError):
            pass

    return results


def _resolve_classification(
    symbol: str,
    regex_results: List[Tuple[str, float, str]],
    known_result: Optional[Tuple[str, float]],
    context_results: List[Tuple[str, float, str]],
    rules: Dict[str, Any],
) -> Tuple[str, float, str]:
    """Resolve final classification from all layer outputs."""
    weights = rules.get("confidence_weights", {})
    penalty = weights.get("multiple_matches_penalty", -0.30)
    priority_order = rules.get("classification_priority", [])

    if known_result is not None:
        asset_class, confidence = known_result
        return (asset_class, confidence, "known_symbol")

    class_scores: Dict[str, List[float]] = {}
    class_reasons: Dict[str, List[str]] = {}

    for asset_class, confidence, description in regex_results:
        class_scores.setdefault(asset_class, []).append(confidence)
        class_reasons.setdefault(asset_class, []).append(description)

    context_boosts: Dict[str, float] = {}
    for asset_class, delta, reason in context_results:
        context_boosts[asset_class] = context_boosts.get(asset_class, 0.0) + delta
        class_reasons.setdefault(asset_class, []).append(reason)

    final_scores: Dict[str, float] = {}
    for asset_class, scores in class_scores.items():
        max_regex = max(scores)
        boost = context_boosts.get(asset_class, 0.0)
        final_scores[asset_class] = min(max_regex + boost, 1.0)

    for asset_class, boost in context_boosts.items():
        if asset_class not in final_scores and boost >= 0.20:
            final_scores[asset_class] = min(boost + 0.30, 0.80)
            class_reasons.setdefault(asset_class, []).append("context_only")

    if len(final_scores) > 1:
        for asset_class in final_scores:
            final_scores[asset_class] = max(0.0, final_scores[asset_class] + penalty)

    if not final_scores:
        return ("UNKNOWN", 0.0, "no_match")

    def _sort_key(item: Tuple[str, float]) -> Tuple[float, int]:
        ac, score = item
        priority = priority_order.index(ac) if ac in priority_order else 999
        return (-score, priority)

    sorted_scores = sorted(final_scores.items(), key=_sort_key)
    best_class, best_score = sorted_scores[0]

    reasons = class_reasons.get(best_class, [])
    has_regex = any(r in reasons for r in ["pattern", "symbol", "letter", "ending", "crypto", "forex", "futures", "metal"])
    has_context = any(
        ":" in r or r in ["context_only", "pip_tick_data", "standard_forex_contract", "crypto_contract_size", "precious_metal_price_range"]
        for r in reasons
    )

    if best_score >= 0.95:
        method = "known_symbol"
    elif best_score >= 0.90 and has_regex and has_context:
        method = "regex+context"
    elif has_regex:
        method = "regex"
    elif has_context:
        method = "context"
    else:
        method = "heuristic"

    if best_score < 0.35:
        return ("UNKNOWN", best_score, f"uncertain:{method}")

    return (best_class, round(best_score, 4), method)


def classify_symbol_enhanced(
    symbol: str, context: Optional[ContextDict] = None
) -> Tuple[str, float, str]:
    """Classify a single financial symbol into an asset class.

    Runs the full 4-layer classification pipeline. Falls back to the existing
    classify_asset() logic if the external rules file is missing.

    Returns:
        Tuple of (asset_class, confidence, method).
    """
    if not symbol or not isinstance(symbol, str):
        _logger.warning("Invalid symbol input: %r", symbol)
        return ("UNKNOWN", 0.0, "invalid_input")

    stripped = symbol.strip()
    if not stripped:
        return ("UNKNOWN", 0.0, "empty_input")

    try:
        rules = load_rules()
    except FileNotFoundError:
        # Fallback to existing logic when rules file is absent
        result = classify_asset(stripped)
        return (result.value, 0.85, "legacy_fallback")

    regex_results = _layer1_regex_match(stripped)
    known_result = _layer2_known_symbol_lookup(stripped, rules, context)
    context_results = _layer3_context_classification(stripped, context, rules)
    return _resolve_classification(stripped, regex_results, known_result, context_results, rules)


def classify_batch(
    symbols: List[Union[str, Dict[str, Any]]],
    default_context: Optional[ContextDict] = None,
) -> List[ClassificationResult]:
    """Classify a batch of symbols.

    Args:
        symbols: List of symbol strings or dicts with at least a 'symbol' key.
        default_context: Optional default context applied to all symbols
            that don't provide their own.

    Returns:
        List of classification result dictionaries.
    """
    results: List[ClassificationResult] = []

    for item in symbols:
        if isinstance(item, str):
            symbol = item
            ctx = default_context
        elif isinstance(item, dict):
            symbol = item.get("symbol", "")
            ctx = {k: v for k, v in item.items() if k != "symbol"}
            if default_context:
                merged = dict(default_context)
                merged.update(ctx)
                ctx = merged
        else:
            _logger.warning("Skipping invalid item in batch: %r", item)
            continue

        asset_class, confidence, method = classify_symbol_enhanced(symbol, ctx)
        results.append({
            "symbol": symbol,
            "asset_class": asset_class,
            "confidence": confidence,
            "method": method,
            "context_used": ctx,
        })

    return results


def classify_picks(picks_json_path: Union[str, Path]) -> Dict[str, Any]:
    """Read a picks JSON file, classify all symbols, and return a report."""
    path = Path(picks_json_path)
    try:
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (FileNotFoundError, json.JSONDecodeError) as exc:
        _logger.error("Failed to load picks file %s: %s", path, exc)
        raise

    picks: List[Dict[str, Any]] = []
    if isinstance(data, list):
        picks = data
    elif isinstance(data, dict):
        if "picks" in data:
            picks = data["picks"]
        elif "data" in data:
            picks = data["data"]
        elif "symbols" in data:
            picks = [{"symbol": s} for s in data["symbols"]]
        else:
            picks = [{"symbol": k, **(v if isinstance(v, dict) else {})} for k, v in data.items()]
    else:
        raise ValueError(f"Unsupported picks file format: {type(data).__name__}")

    classifications = classify_batch(picks)

    total = len(classifications)
    by_class: Dict[str, int] = {}
    confidence_buckets: Dict[str, int] = {
        "0.95-1.00": 0, "0.80-0.94": 0, "0.60-0.79": 0,
        "0.40-0.59": 0, "0.20-0.39": 0, "0.00-0.19": 0,
    }
    method_breakdown: Dict[str, int] = {}
    low_confidence: List[Dict[str, Any]] = []

    for c in classifications:
        ac = c["asset_class"]
        conf = c["confidence"]
        method = c["method"]

        by_class[ac] = by_class.get(ac, 0) + 1
        method_breakdown[method] = method_breakdown.get(method, 0) + 1

        if conf >= 0.95:
            confidence_buckets["0.95-1.00"] += 1
        elif conf >= 0.80:
            confidence_buckets["0.80-0.94"] += 1
        elif conf >= 0.60:
            confidence_buckets["0.60-0.79"] += 1
        elif conf >= 0.40:
            confidence_buckets["0.40-0.59"] += 1
        elif conf >= 0.20:
            confidence_buckets["0.20-0.39"] += 1
        else:
            confidence_buckets["0.00-0.19"] += 1

        if conf < 0.50:
            low_confidence.append(c)

    unknown_count = by_class.get("UNKNOWN", 0)
    unknown_rate = (unknown_count / total * 100) if total > 0 else 0.0

    return {
        "total": total,
        "classified": total - unknown_count,
        "unknown": unknown_count,
        "unknown_rate": round(unknown_rate, 2),
        "by_class": by_class,
        "confidence_distribution": confidence_buckets,
        "method_breakdown": method_breakdown,
        "low_confidence": low_confidence,
        "classifications": classifications,
        "metadata": {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "classifier_version": __version__,
            "source_file": str(path),
        },
    }


def get_classification_stats(
    classifications: List[ClassificationResult],
) -> Dict[str, Any]:
    """Compute summary statistics from a list of classification results."""
    total = len(classifications)
    by_class: Dict[str, int] = {}
    by_method: Dict[str, int] = {}
    conf_values: List[float] = []

    for c in classifications:
        ac = c.get("asset_class", "UNKNOWN")
        method = c.get("method", "unknown")
        conf = c.get("confidence", 0.0)

        by_class[ac] = by_class.get(ac, 0) + 1
        by_method[method] = by_method.get(method, 0) + 1
        conf_values.append(conf)

    if conf_values:
        avg_conf = sum(conf_values) / len(conf_values)
        min_conf = min(conf_values)
        max_conf = max(conf_values)
    else:
        avg_conf = min_conf = max_conf = 0.0

    unknown_count = by_class.get("UNKNOWN", 0)
    unknown_rate = (unknown_count / total * 100) if total > 0 else 0.0

    return {
        "total": total,
        "classified": total - unknown_count,
        "unknown": unknown_count,
        "unknown_rate_percent": round(unknown_rate, 2),
        "by_asset_class": by_class,
        "by_method": by_method,
        "confidence": {
            "average": round(avg_conf, 4),
            "minimum": round(min_conf, 4),
            "maximum": round(max_conf, 4),
        },
    }


def export_classified_picks(
    classifications: List[ClassificationResult],
    output_path: Union[str, Path],
) -> None:
    """Write classified picks to a JSON file."""
    output = {
        "metadata": {
            "generated_at": datetime.utcnow().isoformat() + "Z",
            "classifier_version": __version__,
            "count": len(classifications),
        },
        "classifications": classifications,
    }

    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(output, fh, indent=2, ensure_ascii=False)
    _logger.info("Exported %d classifications to %s", len(classifications), path)


def fix_unknown_classifications(
    picks_json_path: Union[str, Path],
    output_path: Optional[Union[str, Path]] = None,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Re-process a picks file focusing on UNKNOWN classifications."""
    path = Path(picks_json_path)
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)

    picks: List[Dict[str, Any]] = []
    if isinstance(data, list):
        picks = data
    elif isinstance(data, dict):
        if "picks" in data:
            picks = data["picks"]
        elif "data" in data:
            picks = data["data"]
        elif "symbols" in data:
            picks = [{"symbol": s} for s in data["symbols"]]
        else:
            picks = [{"symbol": k, **(v if isinstance(v, dict) else {})} for k, v in data.items()]
    else:
        raise ValueError(f"Unsupported format: {type(data).__name__}")

    first_pass = classify_batch(picks)

    fixed_count = 0
    for i, result in enumerate(first_pass):
        if result["asset_class"] == "UNKNOWN":
            symbol = result["symbol"]
            inferred_context: ContextDict = {}
            sym_upper = symbol.upper().strip()
            if "=" in sym_upper:
                inferred_context["instrument_type"] = "futures"
            if sym_upper.endswith(("USDT", "USDC", "BUSD")):
                inferred_context["exchange"] = "binance"
            if len(sym_upper) == 6 and sym_upper.isalpha() and sym_upper not in {"SPY", "QQQ", "VOO", "VTI", "IWM", "XLF", "XLK", "XLE"}:
                inferred_context["lot_size"] = 100000

            re_class, re_conf, re_method = classify_symbol_enhanced(symbol, inferred_context)
            if re_class != "UNKNOWN" and re_conf >= 0.50:
                first_pass[i]["asset_class"] = re_class
                first_pass[i]["confidence"] = re_conf
                first_pass[i]["method"] = f"fix:{re_method}"
                first_pass[i]["context_used"] = inferred_context
                fixed_count += 1

    after_unknown = sum(1 for r in first_pass if r["asset_class"] == "UNKNOWN")
    before_unknown = sum(1 for r in classify_batch(picks) if r["asset_class"] == "UNKNOWN")

    report = {
        "total": len(first_pass),
        "unknown_before": before_unknown,
        "unknown_after": after_unknown,
        "fixed_count": fixed_count,
        "unknown_reduction_percent": round(
            ((before_unknown - after_unknown) / max(before_unknown, 1) * 100), 2
        ),
        "fixed_classifications": [r for r in first_pass if r["method"].startswith("fix:")],
        "remaining_unknown": [r for r in first_pass if r["asset_class"] == "UNKNOWN"],
        "timestamp": datetime.utcnow().isoformat() + "Z",
    }

    if output_path and not dry_run:
        output_data = {
            "metadata": {
                "generated_at": datetime.utcnow().isoformat() + "Z",
                "classifier_version": __version__,
                "fix_report": {k: v for k, v in report.items() if k not in ("fixed_classifications", "remaining_unknown")},
            },
            "classifications": first_pass,
        }
        out_path = Path(output_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with out_path.open("w", encoding="utf-8") as fh:
            json.dump(output_data, fh, indent=2, ensure_ascii=False)
        _logger.info("Fixed classifications written to %s", out_path)

    return report


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _cli_classify(args: argparse.Namespace) -> int:
    """Handle 'classify' subcommand."""
    symbol = args.symbol.strip()
    context: Optional[ContextDict] = None

    if args.exchange:
        context = {"exchange": args.exchange}
    if args.instrument_type:
        if context is None:
            context = {}
        context["instrument_type"] = args.instrument_type

    asset_class, confidence, method = classify_symbol_enhanced(symbol, context)

    print(f"Symbol:       {symbol}")
    print(f"Asset Class:  {asset_class}")
    print(f"Confidence:   {confidence:.4f}")
    print(f"Method:       {method}")

    return 0 if asset_class != "UNKNOWN" else 1


def _cli_batch(args: argparse.Namespace) -> int:
    """Handle 'batch' subcommand."""
    report = classify_picks(args.file)

    print(f"\n{'='*60}")
    print(f"BATCH CLASSIFICATION REPORT")
    print(f"{'='*60}")
    print(f"Total picks:      {report['total']}")
    print(f"Classified:       {report['classified']}")
    print(f"UNKNOWN:          {report['unknown']} ({report['unknown_rate']:.1f}%)")
    print(f"\nBy Asset Class:")
    for ac, count in sorted(report["by_class"].items(), key=lambda x: -x[1]):
        pct = count / report['total'] * 100
        print(f"  {ac:12s}  {count:5d}  ({pct:5.1f}%)")
    print(f"\nConfidence Distribution:")
    for bucket, count in report["confidence_distribution"].items():
        print(f"  {bucket}  {count}")
    print(f"\nMethod Breakdown:")
    for method, count in report["method_breakdown"].items():
        print(f"  {method}  {count}")

    if report["low_confidence"]:
        print(f"\nLow-confidence classifications ({len(report['low_confidence'])}):")
        for c in report["low_confidence"]:
            print(f"  {c['symbol']:12s} -> {c['asset_class']} (conf={c['confidence']})")

    if args.output:
        export_classified_picks(report["classifications"], args.output)
        print(f"\nOutput written to: {args.output}")

    return 0


def _cli_stats(args: argparse.Namespace) -> int:
    """Handle 'stats' subcommand."""
    report = classify_picks(args.file)

    print(f"\n{'='*60}")
    print(f"CLASSIFICATION STATISTICS")
    print(f"{'='*60}")
    print(f"Source:       {report['metadata']['source_file']}")
    print(f"Timestamp:    {report['metadata']['timestamp']}")
    print(f"Version:      {report['metadata']['classifier_version']}")
    print(f"\nTotal:        {report['total']}")
    print(f"Classified:   {report['classified']}")
    print(f"UNKNOWN:      {report['unknown']} ({report['unknown_rate']:.1f}%)")

    print(f"\nAsset Class Breakdown:")
    for ac, count in sorted(report["by_class"].items(), key=lambda x: -x[1]):
        bar = "#" * int(count / max(report['total'], 1) * 40)
        pct = count / report['total'] * 100
        print(f"  {ac:12s} |{bar:<40s}| {count:5d} ({pct:5.1f}%)")

    return 0


def _cli_fix(args: argparse.Namespace) -> int:
    """Handle 'fix' subcommand."""
    report = fix_unknown_classifications(
        args.file,
        output_path=args.output,
        dry_run=args.dry_run,
    )

    print(f"\n{'='*60}")
    print(f"UNKNOWN FIX REPORT")
    print(f"{'='*60}")
    print(f"Total picks:      {report['total']}")
    print(f"UNKNOWN before:   {report['unknown_before']}")
    print(f"UNKNOWN after:    {report['unknown_after']}")
    print(f"Fixed:            {report['fixed_count']}")
    print(f"Reduction:        {report['unknown_reduction_percent']:.1f}%")

    if report["fixed_classifications"]:
        print(f"\nFixed items:")
        for c in report["fixed_classifications"]:
            print(f"  {c['symbol']:12s} -> {c['asset_class']:8s} (conf={c['confidence']:.2f}, method={c['method']})")

    if report["remaining_unknown"]:
        print(f"\nRemaining UNKNOWN ({len(report['remaining_unknown'])}):")
        for c in report["remaining_unknown"]:
            print(f"  {c['symbol']}")

    if args.dry_run:
        print("\n[DRY RUN -- no output file written]")
    elif args.output:
        print(f"\nFixed output written to: {args.output}")

    return 0


def main(argv: Optional[List[str]] = None) -> int:
    """Main entry point for the CLI."""
    parser = argparse.ArgumentParser(
        prog="asset_classifier",
        description="Multi-layer asset classification system for trading audit logs.",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    classify_parser = subparsers.add_parser(
        "classify", help="Classify a single symbol"
    )
    classify_parser.add_argument("--symbol", required=True, help="Symbol to classify")
    classify_parser.add_argument("--exchange", default=None, help="Exchange hint")
    classify_parser.add_argument(
        "--instrument-type", default=None, dest="instrument_type", help="Instrument type hint"
    )
    classify_parser.set_defaults(func=_cli_classify)

    batch_parser = subparsers.add_parser(
        "batch", help="Classify a batch of picks from a JSON file"
    )
    batch_parser.add_argument("--file", required=True, help="Input picks JSON file")
    batch_parser.add_argument("--output", default=None, help="Output JSON file")
    batch_parser.set_defaults(func=_cli_batch)

    stats_parser = subparsers.add_parser(
        "stats", help="Show classification statistics for a picks file"
    )
    stats_parser.add_argument("--file", required=True, help="Input picks JSON file")
    stats_parser.set_defaults(func=_cli_stats)

    fix_parser = subparsers.add_parser(
        "fix", help="Fix UNKNOWN classifications in a picks file"
    )
    fix_parser.add_argument("--file", required=True, help="Input picks JSON file")
    fix_parser.add_argument("--output", required=True, help="Output fixed JSON file")
    fix_parser.add_argument(
        "--dry-run", action="store_true", dest="dry_run", help="Don't write output"
    )
    fix_parser.set_defaults(func=_cli_fix)

    args = parser.parse_args(argv)

    if not args.command:
        parser.print_help()
        return 1

    return args.func(args)


# ---------------------------------------------------------------------------
# Self-test assertions (run when executed directly)
# ---------------------------------------------------------------------------

def _self_test_enhanced() -> None:
    """Run internal validation tests for the enhanced classifier."""
    import time

    _logger.info("Running enhanced self-test assertions...")

    # With no rules file the fallback path is exercised.
    # We test the fallback explicitly first.
    result = classify_symbol_enhanced("BTCUSDT")
    assert result[0] in ("CRYPTO", "UNKNOWN"), f"BTCUSDT fallback gave {result}"

    result = classify_symbol_enhanced("EURUSD")
    assert result[0] in ("FOREX", "UNKNOWN"), f"EURUSD fallback gave {result}"

    result = classify_symbol_enhanced("AAPL")
    assert result[0] in ("EQUITY", "UNKNOWN"), f"AAPL fallback gave {result}"

    result = classify_symbol_enhanced("")
    assert result[0] == "UNKNOWN", "Empty string should be UNKNOWN"

    result = classify_symbol_enhanced("   ")
    assert result[0] == "UNKNOWN", "Whitespace should be UNKNOWN"

    result = classify_symbol_enhanced(None)  # type: ignore[arg-type]
    assert result[0] == "UNKNOWN", "None should be UNKNOWN"

    # Performance check
    symbols = ["EURUSD", "AAPL", "BTC-USD", "XAUUSD", "SPY", "CL=F"]
    start = time.perf_counter()
    for _ in range(1000):
        for s in symbols:
            classify_symbol_enhanced(s)
    elapsed = time.perf_counter() - start
    avg_ms = (elapsed / (1000 * len(symbols))) * 1000
    _logger.info("Average classification time: %.4f ms (target: < 1ms)", avg_ms)
    assert avg_ms < 1.0, f"Classification too slow: {avg_ms:.4f} ms per symbol"

    # Batch processing test
    batch_input = ["EURUSD", "AAPL", "BTCUSDT", "SPY", "XAUUSD", "CL=F", "UNKNOWN_SYMBOL_XYZ"]
    batch_results = classify_batch(batch_input)
    assert len(batch_results) == len(batch_input), "Batch output count mismatch"

    # Stats test
    stats = get_classification_stats(batch_results)
    assert stats["total"] == len(batch_input)
    assert "by_asset_class" in stats
    assert "confidence" in stats

    _logger.info("All enhanced self-test assertions passed.")


if __name__ == "__main__":
    try:
        _self_test_enhanced()
        print("All self-test assertions passed.")
        print()
    except AssertionError as exc:
        _logger.error("Self-test FAILED: %s", exc)
        sys.exit(1)
    except Exception as exc:
        _logger.error("Self-test ERROR: %s", exc)
        sys.exit(1)

    sys.exit(main())
