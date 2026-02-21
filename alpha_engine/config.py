"""
ALPHA_ENGINE — Configuration
============================
Symbols, risk parameters, strategy parameters, API endpoints.
All thresholds are research-backed with citations in strategy files.
"""

from __future__ import annotations
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
ENGINE_DIR = Path(__file__).resolve().parent
DATA_DIR = ENGINE_DIR / "data"
DB_PATH = DATA_DIR / "alpha.db"
ML_MODEL_PATH = DATA_DIR / "rf_model.pkl"
ML_WEIGHTS_PATH = DATA_DIR / "ml_weights.json"

# ---------------------------------------------------------------------------
# Capital & position sizing (v1.2: risk-based sizing)
# ---------------------------------------------------------------------------
STARTING_CAPITAL = 10_000.0

# v1.2: Risk-based position sizing replaces fixed $2K allocation
# Old: ALLOCATION_PER_PICK = 2_000.0 (20% of capital -- way too concentrated)
# New: Size = risk_amount / stop_distance, capped at MAX_ALLOCATION_PER_PICK
MAX_RISK_PER_TRADE = 0.02        # Risk 2% of capital per trade ($200 on $10K)
MAX_ALLOCATION_PER_PICK = 0.15   # Max 15% of capital in any single pick ($1,500)
MAX_TOTAL_EXPOSURE = 0.80        # Max 80% of capital deployed at once
MAX_CORRELATED_EXPOSURE = 0.30   # Max 30% in same asset class (e.g. all crypto)

MAX_OPEN_PICKS = 20
MAX_PICKS_PER_STRATEGY = 3
KELLY_CAP = 0.05  # Max 5% of capital per trade (Kelly capped)

# ---------------------------------------------------------------------------
# Per-category risk parameters  (stop_loss_pct, take_profit_pct, max_hold_days)
# These are DEFAULTS — strategies can override with ATR-based TP/SL
# Tightened max_hold_days for faster forward-test validation cycle:
#   crypto 7->5d, meme 5->3d, penny 7->5d, forex 10->7d, stock 10->7d
# ---------------------------------------------------------------------------
CATEGORY_RISK: dict[str, tuple[float, float, int]] = {
    "crypto":  (-0.08, 0.20, 5),
    "meme":    (-0.15, 0.35, 3),
    "penny":   (-0.12, 0.25, 5),
    "forex":   (-0.025, 0.05, 7),
    "stock":   (-0.06, 0.12, 7),
}

# Trailing stop (activates after TRAIL_ACTIVATE_PCT profit)
TRAILING_STOP: dict[str, float] = {
    "crypto": 0.10, "meme": 0.15, "penny": 0.10, "forex": 0.02, "stock": 0.06,
}
TRAIL_ACTIVATE_PCT = 0.04

# ---------------------------------------------------------------------------
# Symbol universes
# ---------------------------------------------------------------------------

# -- Crypto (yfinance tickers) --
CRYPTO_SYMBOLS: dict[str, dict] = {
    # Majors — signature-specific strategies tuned for each
    "BTC-USD":  {"name": "Bitcoin",   "tier": "major", "cat": "crypto",
                 "binance": "BTCUSDT",  "halving_cycle_pos": 0.55},
    "ETH-USD":  {"name": "Ethereum",  "tier": "major", "cat": "crypto",
                 "binance": "ETHUSDT",  "merge_era": True},
    "SOL-USD":  {"name": "Solana",    "tier": "major", "cat": "crypto",
                 "binance": "SOLUSDT"},
    "BNB-USD":  {"name": "BNB",       "tier": "major", "cat": "crypto",
                 "binance": "BNBUSDT"},
    "XRP-USD":  {"name": "XRP",       "tier": "major", "cat": "crypto",
                 "binance": "XRPUSDT"},
    "ADA-USD":  {"name": "Cardano",   "tier": "major", "cat": "crypto",
                 "binance": "ADAUSDT"},
    "AVAX-USD": {"name": "Avalanche", "tier": "major", "cat": "crypto",
                 "binance": "AVAXUSDT"},
    "LINK-USD": {"name": "Chainlink", "tier": "major", "cat": "crypto",
                 "binance": "LINKUSDT"},
    "DOT-USD":  {"name": "Polkadot",  "tier": "major", "cat": "crypto",
                 "binance": "DOTUSDT"},
    "NEAR-USD": {"name": "NEAR",      "tier": "major", "cat": "crypto",
                 "binance": "NEARUSDT"},
    # Alts / L1
    "SUI20947-USD": {"name": "Sui",      "tier": "alt", "cat": "crypto",
                     "binance": "SUIUSDT"},
    "TIA-USD":      {"name": "Celestia", "tier": "alt", "cat": "crypto",
                     "binance": "TIAUSDT"},
    "INJ-USD":      {"name": "Injective","tier": "alt", "cat": "crypto",
                     "binance": "INJUSDT"},
    "ATOM-USD":     {"name": "Cosmos",   "tier": "alt", "cat": "crypto",
                     "binance": "ATOMUSDT"},
    "FIL-USD":      {"name": "Filecoin", "tier": "alt", "cat": "crypto",
                     "binance": "FILUSDT"},
    # Meme
    "DOGE-USD":  {"name": "Dogecoin",  "tier": "meme", "cat": "meme",
                  "binance": "DOGEUSDT"},
    "SHIB-USD":  {"name": "Shiba Inu", "tier": "meme", "cat": "meme",
                  "binance": "SHIBUSDT"},
    "PEPE24478-USD": {"name": "Pepe",  "tier": "meme", "cat": "meme",
                      "binance": "PEPEUSDT"},
    "WIF-USD":   {"name": "dogwifhat", "tier": "meme", "cat": "meme",
                  "binance": "WIFUSDT"},
    "BONK-USD":  {"name": "Bonk",      "tier": "meme", "cat": "meme",
                  "binance": "BONKUSDT"},
    "FLOKI-USD": {"name": "Floki",     "tier": "meme", "cat": "meme",
                  "binance": "FLOKIUSDT"},
}

# -- Forex (yfinance tickers) --
FOREX_SYMBOLS: dict[str, dict] = {
    "EURUSD=X": {"name": "EUR/USD", "cat": "forex",
                 "base": "EUR", "quote": "USD", "carry_yield_diff": -0.5},
    "GBPUSD=X": {"name": "GBP/USD", "cat": "forex",
                 "base": "GBP", "quote": "USD", "carry_yield_diff": 0.25},
    "USDJPY=X": {"name": "USD/JPY", "cat": "forex",
                 "base": "USD", "quote": "JPY", "carry_yield_diff": 4.5},
    "AUDUSD=X": {"name": "AUD/USD", "cat": "forex",
                 "base": "AUD", "quote": "USD", "carry_yield_diff": 0.75},
    "USDCAD=X": {"name": "USD/CAD", "cat": "forex",
                 "base": "USD", "quote": "CAD", "carry_yield_diff": 0.5},
    "NZDUSD=X": {"name": "NZD/USD", "cat": "forex",
                 "base": "NZD", "quote": "USD", "carry_yield_diff": 1.0},
    "USDCHF=X": {"name": "USD/CHF", "cat": "forex",
                 "base": "USD", "quote": "CHF", "carry_yield_diff": 3.0},
    "EURJPY=X": {"name": "EUR/JPY", "cat": "forex",
                 "base": "EUR", "quote": "JPY", "carry_yield_diff": 4.0},
    "GBPJPY=X": {"name": "GBP/JPY", "cat": "forex",
                 "base": "GBP", "quote": "JPY", "carry_yield_diff": 4.75},
    "AUDJPY=X": {"name": "AUD/JPY", "cat": "forex",
                 "base": "AUD", "quote": "JPY", "carry_yield_diff": 5.25},
}

# -- Stocks / Penny / Meme equities --
EQUITY_SYMBOLS: dict[str, dict] = {
    # Large-cap tech
    "AAPL":  {"name": "Apple",     "cat": "stock"},
    "MSFT":  {"name": "Microsoft", "cat": "stock"},
    "NVDA":  {"name": "Nvidia",    "cat": "stock"},
    "TSLA":  {"name": "Tesla",     "cat": "stock"},
    "AMZN":  {"name": "Amazon",    "cat": "stock"},
    "GOOGL": {"name": "Alphabet",  "cat": "stock"},
    "META":  {"name": "Meta",      "cat": "stock"},
    "AMD":   {"name": "AMD",       "cat": "stock"},
    # ETFs
    "SPY":  {"name": "S&P 500 ETF",   "cat": "stock"},
    "QQQ":  {"name": "Nasdaq 100 ETF","cat": "stock"},
    # Penny / speculative
    "PLTR": {"name": "Palantir",  "cat": "penny"},
    "SOFI": {"name": "SoFi",      "cat": "penny"},
    "RIVN": {"name": "Rivian",    "cat": "penny"},
    "LCID": {"name": "Lucid",     "cat": "penny"},
    "NIO":  {"name": "NIO",       "cat": "penny"},
    "SNDL": {"name": "Sundial",   "cat": "penny"},
    # Meme
    "GME":  {"name": "GameStop",  "cat": "meme"},
    "AMC":  {"name": "AMC",       "cat": "meme"},
    "COIN": {"name": "Coinbase",  "cat": "stock"},
    "MSTR": {"name": "MicroStrategy","cat": "stock"},
}

# Convenience: all symbols flat list
ALL_SYMBOLS: dict[str, dict] = {**CRYPTO_SYMBOLS, **FOREX_SYMBOLS, **EQUITY_SYMBOLS}

# ---------------------------------------------------------------------------
# External API endpoints (public, no auth)
# ---------------------------------------------------------------------------
BINANCE_BASE = "https://api.binance.com"
BINANCE_FUTURES_BASE = "https://fapi.binance.com"
COINGECKO_BASE = "https://api.coingecko.com/api/v3"
FEAR_GREED_URL = "https://api.alternative.me/fng/"

# ---------------------------------------------------------------------------
# yfinance fetch parameters
# ---------------------------------------------------------------------------
YF_PERIOD_DAILY = "1y"     # 252 trading days for 200d SMA
YF_PERIOD_HOURLY = "60d"   # Max for hourly data
YF_INTERVAL_DAILY = "1d"
YF_INTERVAL_HOURLY = "1h"

# ---------------------------------------------------------------------------
# Strategy-specific parameters (tuned per asset signature)
# ---------------------------------------------------------------------------

# BTC-specific: Ichimoku tuned for crypto (traditional: 9/26/52, crypto: 20/60/120/30)
ICHIMOKU_PARAMS = {
    "BTC-USD":  {"tenkan": 20, "kijun": 60, "senkou_b": 120, "displacement": 30},
    "ETH-USD":  {"tenkan": 20, "kijun": 60, "senkou_b": 120, "displacement": 30},
    "default":  {"tenkan": 9,  "kijun": 26, "senkou_b": 52,  "displacement": 26},
}

# Wyckoff accumulation detection
WYCKOFF_PARAMS = {
    "vol_decline_pct": 0.40,     # Volume must decline 40%+ during accumulation
    "range_max_pct": 0.15,       # Price range < 15% during accumulation phase
    "min_accumulation_days": 14, # Minimum days in accumulation
    "spring_drop_pct": -0.03,    # Spring: brief dip below support
    "breakout_vol_mult": 2.0,    # Breakout volume >= 2x average
}

# Smart Money Concepts — order block / fair value gap
SMC_PARAMS = {
    "ob_lookback": 20,           # Order block search window
    "fvg_min_gap_pct": 0.005,    # Fair value gap minimum size (0.5%)
    "bos_lookback": 10,          # Break of structure lookback
}

# London session breakout (forex)
LONDON_BREAKOUT_PARAMS = {
    "asian_session_start_utc": 0,   # 00:00 UTC
    "asian_session_end_utc": 7,     # 07:00 UTC
    "london_open_utc": 7,           # 07:00 UTC
    "london_close_utc": 16,         # 16:00 UTC
    "breakout_buffer_pct": 0.001,   # 0.1% above/below Asian range
}

# Carry trade
CARRY_PARAMS = {
    "min_yield_diff": 1.5,       # Minimum rate differential (%)
    "momentum_period": 20,       # Days for momentum filter
    "momentum_threshold": 0.0,   # Must have positive momentum
}

# Regime detection
REGIME_PARAMS = {
    "sma_period": 200,           # Long-term trend
    "vol_period": 20,            # Realized volatility window
    "bull_threshold": 0.0,       # Price above 200d SMA = bull
    "high_vol_threshold": 0.25,  # 25% annualized vol = high volatility
}
