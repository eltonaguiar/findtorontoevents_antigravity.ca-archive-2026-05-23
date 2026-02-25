"""
Edge Engine Config — Lean by design
====================================
Research says: 5-10 liquid pairs, 1h+4h timeframes, 10-20 features.
Everything else is overfitting waiting to happen.
"""

from pathlib import Path

# ─── Paths ────────────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
MODELS_DIR = BASE_DIR / "models"
RESULTS_DIR = BASE_DIR / "results"
PICKS_DIR = BASE_DIR / "picks"

for d in [DATA_DIR, MODELS_DIR, RESULTS_DIR, PICKS_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# ─── Universe: Top-10 Liquid Pairs ───────────────────────────────────────────
# Research: alpha concentrates in liquid pairs where costs are modelable.
# Dynamic selection happens at runtime; these are the candidates.
CANDIDATE_PAIRS = [
    # Tier 1: Deepest books, tightest spreads
    "BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT",
    # Tier 2: Large-cap alts with good liquidity
    "DOGEUSDT", "ADAUSDT", "AVAXUSDT", "LINKUSDT", "DOTUSDT",
    # Tier 3: Alt L1 with decent volume
    "SUIUSDT", "NEARUSDT", "APTUSDT", "ARBUSDT", "INJUSDT",
]

# Default top-10 (can be overridden by dynamic volume ranking)
DEFAULT_PAIRS = CANDIDATE_PAIRS[:10]

# ─── Timeframes ──────────────────────────────────────────────────────────────
# Research: 1h and 4h have best signal-to-noise for crypto ML
TIMEFRAMES = {
    "1h": {"interval": "1h", "bars_per_year": 8760, "candles": 15000},
    "4h": {"interval": "4h", "bars_per_year": 2190, "candles": 9000},
}

# ─── Binance API ─────────────────────────────────────────────────────────────
BINANCE_SPOT_BASE = "https://api.binance.com"
BINANCE_FUTURES_BASE = "https://fapi.binance.com"
FEAR_GREED_URL = "https://api.alternative.me/fng/"
COINGECKO_BASE = "https://api.coingecko.com/api/v3"

# ─── Transaction Cost Model ─────────────────────────────────────────────────
# Raised: 0.20% fees + 0.15% slippage buffer = 0.35% minimum round trip.
# Low-liquidity pairs use 0.50%+ to account for real-world slippage.
MAKER_FEE = 0.001       # 0.10%
TAKER_FEE = 0.001       # 0.10%
ROUND_TRIP_FEE = 0.0035  # Entry + exit (raised from 0.002)

# Per-pair slippage estimates — raised across the board
SLIPPAGE_MAP = {
    "BTCUSDT": 0.00075, "ETHUSDT": 0.00075, "BNBUSDT": 0.00075,
    "SOLUSDT": 0.001,   "XRPUSDT": 0.001,
    "DOGEUSDT": 0.0015, "ADAUSDT": 0.0012, "AVAXUSDT": 0.0012,
    "LINKUSDT": 0.0012, "DOTUSDT": 0.0012,
    "SUIUSDT": 0.0015,  "NEARUSDT": 0.0015, "APTUSDT": 0.0015,
    "ARBUSDT": 0.0015,  "INJUSDT": 0.0015,
}

def get_total_cost(pair: str) -> float:
    """Total round-trip cost: fees + slippage (entry + exit)."""
    slippage = SLIPPAGE_MAP.get(pair, 0.001)
    return ROUND_TRIP_FEE + 2 * slippage  # Slippage on both entry and exit


# ─── Liquidity Filter ───────────────────────────────────────────────────────
MIN_24H_VOLUME_USD = 50_000_000   # $50M minimum daily volume
MAX_POSITION_PCT_OF_VOLUME = 0.005  # Position < 0.5% of daily volume

# ─── Stationarity ───────────────────────────────────────────────────────────
FRAC_DIFF_D = 0.4  # Fractional differentiation order (Lopez de Prado 2018)
FRAC_DIFF_THRESHOLD = 1e-4  # Weight cutoff for frac-diff kernel

# ─── Cache ───────────────────────────────────────────────────────────────────
CACHE_TTL_HOURS = 1.0  # Re-fetch if cache older than this
HISTORY_YEARS = 5       # Fetch 5 years for training (2020-2025)

# ─── Validation ──────────────────────────────────────────────────────────────
# These are HARD GATES — nothing passes without clearing them
MIN_DSR_PROBABILITY = 0.95   # Deflated Sharpe Rate gate
MAX_MODEL_VARIANTS = 10      # Prevent multiple testing inflation
WALK_FORWARD_FOLDS = 5       # Number of walk-forward splits
PURGE_GAP_BARS = 20          # Bars purged between train/test
EMBARGO_PCT = 0.01           # Embargo as fraction of test set

# ─── Capital & Inference ───────────────────────────────────────────────────
CAPITAL_BASE = 10_000        # Default simulated capital ($10k)
CONFIDENCE_THRESHOLD = 0.55  # Minimum confidence to generate a pick
SCANNER_VERSION = "1.0.0"    # Scanner output version tag

# ─── Position Sizing ────────────────────────────────────────────────────────
KELLY_FRACTION = 0.15        # 15% of full Kelly (conservative)
MAX_POSITION_PCT = 0.05      # Max 5% of capital per pick
MAX_CONCURRENT_PICKS = 5     # Max simultaneous open positions

# ─── TP/SL Config ───────────────────────────────────────────────────────────
TPSL_CONFIG = {
    "1h":  {"tp_atr_mult": 3.0, "sl_atr_mult": 2.0, "max_hold_bars": 24},
    "4h":  {"tp_atr_mult": 4.0, "sl_atr_mult": 2.5, "max_hold_bars": 20},
}

# ─── Gainer Detector ────────────────────────────────────────────────────────
GAINER_MIN_MOVE_PCT = 20.0   # Minimum 24h move to classify as "gainer"
GAINER_LOOKBACK_HOURS = 6    # Hours before pump to capture pre-pump features
GAINER_HISTORY_DAYS = 730    # 2 years of historical gainer events
