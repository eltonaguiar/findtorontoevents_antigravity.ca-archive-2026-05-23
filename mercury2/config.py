# -*- coding: utf-8 -*-
"""Mercury 2 — Configuration."""

import os, pathlib

# ── Paths ──
BASE_DIR = pathlib.Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
MODEL_DIR = BASE_DIR / "models"
DATA_DIR.mkdir(exist_ok=True)
MODEL_DIR.mkdir(exist_ok=True)

# ── Symbol universe (20 Binance majors) ──
# Universe rotated Feb 26 2026: LTC/BCH/DOT → NEAR/RENDER/TAO (AI narrative momentum)
SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT",
    "DOGEUSDT", "ADAUSDT", "AVAXUSDT", "TRXUSDT", "NEARUSDT",
    "LINKUSDT", "RENDERUSDT", "TAOUSDT", "SHIBUSDT", "INJUSDT",
    "SUIUSDT", "ARBUSDT", "OPUSDT", "AAVEUSDT", "FETUSDT",
]

# ── Timeframe & history ──
TIMEFRAME = "1h"
HIST_DAYS = 365 * 2          # 2 years for training
SCAN_BARS = 300              # Bars to fetch for live scanning (≈12.5 days)
ATR_PERIOD = 14

# ── Risk parameters ──
CAPITAL = 10_000
RISK_PER_TRADE = 0.02        # 2% base per trade (dynamically adjusted by vol_targeted_risk())
MIN_CONFIDENCE = 0.55        # ensemble prob floor
MIN_EDGE_MULT = 2.0          # prob must exceed 2× total cost
RSI_OB_LONG_BLOCK = 70       # Block new LONGs when RSI-14 >= this (overbought)
MAX_CONCURRENT_PICKS = 10
TOP_K = 5                    # top-gainer bucket size

# ── Volatility-targeted sizing (Sharpe upgrade Feb 26 2026) ──
TARGET_DAILY_PORT_VOL = 0.008   # 0.8% daily portfolio vol target (conservative)
VOL_RISK_FLOOR = 0.005          # minimum risk per trade (0.5%)
VOL_RISK_CAP = 0.04             # maximum risk per trade (4%)
KELLY_FRACTION = 0.5            # half-Kelly for safety

# ── TP/SL multipliers (ATR-based) ──
TP_ATR_MULT = 2.0            # Take Profit = entry ± 2×ATR (was 3×ATR — tighter for faster hits)
SL_ATR_MULT = 1.5            # Stop Loss = entry ∓ 1.5×ATR (was 2×ATR — tighter R:R=1.33)

# ── Trailing stop ──
TRAILING_TRIGGER_ATR = 1.0   # After +1×ATR move, lock breakeven
TRAILING_BUFFER_ATR = 0.1    # Buffer above breakeven (10% of ATR)

# ── Time-based exit ──
MAX_HOLD_HOURS = 24          # Close at market after 24h if no TP/SL hit

# ── Cost model (round-trip) ──
ROUND_TRIP_FEE = 0.002       # 0.20% maker-only
SLIPPAGE = {
    "BTCUSDT": 0.0003, "ETHUSDT": 0.0003, "SOLUSDT": 0.0005,
    "BNBUSDT": 0.0005, "XRPUSDT": 0.0007, "DOGEUSDT": 0.001,
    "ADAUSDT": 0.001, "AVAXUSDT": 0.001, "TRXUSDT": 0.001,
    "NEARUSDT": 0.001, "LINKUSDT": 0.001, "RENDERUSDT": 0.001,
    "TAOUSDT": 0.001, "SHIBUSDT": 0.001, "INJUSDT": 0.001,
    "SUIUSDT": 0.001, "ARBUSDT": 0.001, "OPUSDT": 0.001,
    "AAVEUSDT": 0.001, "FETUSDT": 0.001,
}

def round_trip_cost(symbol: str) -> float:
    return ROUND_TRIP_FEE + 2 * SLIPPAGE.get(symbol, 0.001)

# ── Validation gates ──
DSR_GATE = 0.60
PSR_GATE = 0.60
TARGET_SHARPE = 2.0

# ── XGBoost ensemble hyperparams ──
ENSEMBLE_PARAMS = {
    "conservative": {"max_depth": 3, "learning_rate": 0.05, "n_estimators": 150, "reg_alpha": 1.0, "reg_lambda": 1.0},
    "aggressive":   {"max_depth": 6, "learning_rate": 0.10, "n_estimators": 250, "reg_alpha": 0.1, "reg_lambda": 0.1},
    "balanced":     {"max_depth": 4, "learning_rate": 0.07, "n_estimators": 200, "reg_alpha": 0.0, "reg_lambda": 1.0},
}

# ── LightGBM top-gainer params ──
TOP_GAINER_PARAMS = {
    "objective": "regression",
    "learning_rate": 0.05,
    "num_leaves": 31,
    "n_estimators": 400,
    "max_depth": -1,
    "subsample": 0.8,
    "colsample_bytree": 0.9,
    "verbose": -1,
}

# ── Features ──
FEATURE_COLS = [
    "ret_1h", "ret_4h", "ret_24h",
    "rsi_14", "macd",
    "atr", "bb_width",
    "vol_ratio", "above_200",
    "fng", "btc_dom",
    "pair_id",
]

# ── Discord ──
DISCORD_WEBHOOK = os.environ.get("DISCORD_WEBHOOK_URL", "")

# ── Version ──
VERSION = "1.2.0"
SYSTEM_NAME = "Mercury2"
