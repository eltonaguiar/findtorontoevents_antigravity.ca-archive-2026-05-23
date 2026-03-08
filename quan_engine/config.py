"""
QuanEngine Configuration
========================
All tunable parameters in one place. No magic numbers in other modules.
"""
import os

# --- Regime Router ---
HURST_WINDOW = 100           # Rolling window for Hurst R/S analysis
HURST_TREND_THRESHOLD = 0.55 # H > this → trending regime
HURST_MR_THRESHOLD = 0.45    # H < this → mean-reverting regime

# --- Ensemble ---
CONSENSUS_THRESHOLD = 0.40   # 40% of pool must agree (prop firm needs daily activity)
MIN_AVG_CONFIDENCE = 0.45    # Average confidence floor (prop firm: trade more, sit idle less)

# --- Mode Dispatcher ---
MODES = {
    "SCALP": {
        "timeframe": "15m",
        "max_hold_bars": 8,       # 2 hours
        "rr_target": 2.0,
        "atr_tp_mult": 1.5,
        "atr_sl_mult": 0.75,
        "trailing_activation": None,  # No trailing for scalp
    },
    "SWING": {
        "timeframe": "1h",
        "max_hold_bars": 48,      # 48 hours
        "rr_target": 2.8,
        "atr_tp_mult": 2.5,
        "atr_sl_mult": 0.9,
        "trailing_activation": 1.5,   # Activate at 1.5× ATR profit
    },
    "POSITION": {
        "timeframe": "4h",
        "max_hold_bars": 180,     # 30 days
        "rr_target": 3.6,
        "atr_tp_mult": 4.0,
        "atr_sl_mult": 1.1,
        "trailing_activation": 2.0,   # Activate at 2× ATR profit
    },
}

# --- Risk Gate ---
KELLY_FRACTION = 0.5         # Half-Kelly
POSITION_CAPS = {
    "SCALP": 0.03,            # 3% max per trade
    "SWING": 0.05,            # 5% max per trade
    "POSITION": 0.08,         # 8% max per trade
}
MAX_CONCURRENT_PER_MODE = 3
MAX_CONCURRENT_TOTAL = 6
CORRELATION_THRESHOLD = 0.70  # Skip if > 0.7 correlated with existing

# --- Symbols ---
# Core 10 — scanned every run for active signals
SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "DOGEUSDT",
    "XRPUSDT", "ADAUSDT", "AVAXUSDT", "DOTUSDT", "MATICUSDT",
]

# Extended universe — scanned for market overview / next-best-picks
SYMBOLS_EXTENDED = [
    # Top 10 (also in SYMBOLS)
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "DOGEUSDT",
    "XRPUSDT", "ADAUSDT", "AVAXUSDT", "DOTUSDT", "MATICUSDT",
    # Large caps
    "LTCUSDT", "LINKUSDT", "UNIUSDT", "AAVEUSDT", "ATOMUSDT",
    "NEARUSDT", "APTUSDT", "SUIUSDT", "TONUSDT", "ICPUSDT",
    # Mid caps / momentum plays
    "ARBUSDT", "OPUSDT", "MKRUSDT", "INJUSDT", "FETUSDT",
    "TIAUSDT", "SEIUSDT", "JUPUSDT", "WIFUSDT", "PEPEUSDT",
    # Established alts
    "FILUSDT", "TRXUSDT", "ETCUSDT", "ALGOUSDT", "XLMUSDT",
    "VETUSDT", "HBARUSDT", "SANDUSDT", "MANAUSDT", "AXSUSDT",
    # DeFi / Layer 2
    "SNXUSDT", "COMPUSDT", "CRVUSDT", "LDOUSDT", "RNDRUSDT",
]

# --- Strategy Pools ---
TRENDING_STRATEGIES = [
    "corr_hma_trend",
    "overnight_seasonality_btc",
    "pairs_spread_btceth",
    "liquidity_sweep_reversal",
]

MR_STRATEGIES = [
    "consecutive_down_rsi",
    "rsi2_bb_squeeze",
    "autocorr_reversion",
    "volume_profile_deviation",
]

# Always-on prop firm strategies (fire in ANY market condition)
PROP_STRATEGIES = [
    "rsi_momentum_prop",
    "atr_breakout_prop",
    "ema_momentum_prop",
    "fear_greed_contrarian",
    # Wave 20 proven strategies (backtested 61-85% WR)
    "proven_keltner_squeeze_prop",
    "proven_triple_ema_prop",
    "proven_vwap_mr_prop",
    "proven_stochrsi_prop",
    "proven_propfirm_cons_prop",
    "ema_aggressive_prop",
]

# --- Backtest ---
IS_MONTHS = 18               # In-sample window
OOS_MONTHS = 6               # Out-of-sample window
ROLL_MONTHS = 3              # Roll forward increment
MIN_TRADES_OOS = 100         # Minimum trades per OOS window

# --- Anti-overfit thresholds ---
OOS_SHARPE_RATIO = 0.70      # OOS Sharpe ≥ 70% of IS Sharpe
OOS_WR_TOLERANCE_PP = 10     # OOS WR within 10 percentage points of IS
MIN_PROFIT_FACTOR = 1.5
MAX_CONSECUTIVE_LOSSES = 5
MAX_DRAWDOWN_PCT = 15.0
MAX_SINGLE_TRADE_PNL_PCT = 20.0  # No single trade > 20% of total P&L
MIN_PROFITABLE_WINDOWS = 4   # Must be profitable in ≥ 4 of 6 OOS windows

# --- Data ---
DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
DB_PATH = os.path.join(DATA_DIR, "quan_engine.db")
SIGNALS_PATH = os.path.join(DATA_DIR, "active_signals.json")

# --- API ---
BINANCE_BASE = "https://api.binance.com"
# Fallbacks for geo-restricted environments (GitHub Actions US runners get HTTP 451)
BINANCE_FALLBACK_URLS = [
    "https://data-api.binance.vision",   # Public data API (unrestricted)
    "https://api.binance.us",            # US-legal endpoint
]
FEAR_GREED_URL = "https://api.alternative.me/fng/?limit=1"

# --- Backtest cost model ---
ROUND_TRIP_COST_PCT = 0.0015  # 0.15% (taker + maker + slippage)
