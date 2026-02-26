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
DAILY_TIMEFRAME = "1d"       # Multi-timeframe: daily for trend filter
HIST_DAYS = 365 * 2          # 2 years for training
SCAN_BARS = 300              # Bars to fetch for live scanning (≈12.5 days)
DAILY_SCAN_BARS = 60         # Daily bars for trend filter (≈2 months)
ATR_PERIOD = 14

# ── Risk parameters ──
CAPITAL = 10_000
RISK_PER_TRADE = 0.02        # 2% base per trade (dynamically adjusted by vol_targeted_risk())
MIN_CONFIDENCE = 0.55        # ensemble prob floor
MIN_EDGE_MULT = 2.0          # prob must exceed 2× total cost
RSI_OB_LONG_BLOCK = 80       # Block new LONGs when RSI-14 >= this (crypto-tuned: 80 not 70)
RSI_OS_SHORT_BLOCK = 20      # Block new SHORTs when RSI-14 <= this (oversold)
MAX_CONCURRENT_PICKS = 10
TOP_K = 5                    # top-gainer bucket size

# ── Volatility-targeted sizing (Sharpe upgrade Feb 26 2026) ──
TARGET_DAILY_PORT_VOL = 0.008   # 0.8% daily portfolio vol target (conservative)
VOL_RISK_FLOOR = 0.005          # minimum risk per trade (0.5%)
VOL_RISK_CAP = 0.04             # maximum risk per trade (4%)
KELLY_FRACTION = 0.5            # half-Kelly for safety

# ── TP/SL multipliers (ATR-based, tiered exit) ──
# Feb 26 2026: Widened SL 1.5x→2.0x ATR and TPs proportionally to reduce
# stop-hunting by crypto wicks. Same root cause as Alpha Engine regression
# (89% of losses were SL_HIT). R:R preserved: TP1/SL still 1:1, TP2/SL still 2:1.
TP1_ATR_MULT = 2.0           # TP1 = entry ± 2.0×ATR → close 50% (was 1.5×ATR)
TP2_ATR_MULT = 4.0           # TP2 = entry ± 4.0×ATR → close 25%, rest = runner (was 3.0×ATR)
TP1_CLOSE_PCT = 0.50         # Close 50% at TP1
TP2_CLOSE_PCT = 0.25         # Close 25% at TP2 (remaining 25% = runner)
SL_ATR_MULT = 2.0            # Stop Loss = entry ∓ 2.0×ATR (was 1.5×ATR)
# Legacy alias for backward compat (used in ATR-edge guard)
TP_ATR_MULT = TP1_ATR_MULT

# ── Trailing stop ──
TRAILING_TRIGGER_ATR = 1.0   # After +1×ATR move, lock breakeven
TRAILING_BUFFER_ATR = 0.1    # Buffer above breakeven (10% of ATR)
RUNNER_TRAIL_ATR = 1.5       # Runner trailing stop: 1.5×ATR from peak price

# ── Time-based exit ──
MAX_HOLD_HOURS = 24          # Close at market after 24h if no TP/SL hit

# ── Multi-timeframe trend filter (KIMI research: +142% Sharpe) ──
DAILY_MA_PERIOD = 50         # Daily 50-period moving average for trend direction
MTF_REQUIRE_TREND = True     # Require daily trend alignment for new entries

# ── Session-aware execution ──
# US+EU overlap: 14:00-20:00 UTC = deepest liquidity, tightest spreads
# Asian low-liq: 22:00-06:00 UTC = require extra confirmation
SESSION_LOW_LIQ_HOURS = list(range(22, 24)) + list(range(0, 6))  # UTC hours
SESSION_LOW_LIQ_CONF_BOOST = 0.03  # Require +3% higher confidence in low-liq

# ── Volume confirmation ──
MIN_VOL_RATIO = 1.0          # Minimum volume ratio (vs 24-bar average) for entry

# ── Vol-of-vol filter (Sharpe booster +0.27, Feb 26 2026) ──
# Skip trades when 24h volatility-of-volatility > 75th percentile of 90 days.
# When ATR itself is spiking chaotically, all models lose edge.
VOV_LOOKBACK = 24            # 24 bars (24h) for short-term ATR std
VOV_BASELINE = 2160          # 90 days of hourly bars for percentile baseline
VOV_PERCENTILE_GATE = 75     # Block when vol-of-vol > 75th percentile

# ── Intraday seasonality gate (Sharpe booster +0.24, Feb 26 2026) ──
# Only enter during London+NY overlap (deepest liquidity, tightest spreads).
# Research: entries 01:00-11:00 UTC produce +0.24 Sharpe vs all-hours.
SEASONALITY_ENTRY_START = 1  # UTC hour start (inclusive)
SEASONALITY_ENTRY_END = 20   # UTC hour end (exclusive) — 01:00 to 20:00 UTC
SEASONALITY_ENABLED = True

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
VERSION = "1.4.0"
SYSTEM_NAME = "Mercury2"
