"""All constants for the Crypto Signal Engine."""
from pathlib import Path

# Paths
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
MODEL_DIR = DATA_DIR / "models"
DOCS_DIR = BASE_DIR / "docs"

# Assets — day-trade (core 3, most liquid)
DAYTRADE_SYMBOLS = ["BTCUSDT", "ETHUSDT", "BNBUSDT"]

# Assets — top-gainer prediction (all Binance-listed)
TOP_GAINER_SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT",
    "DOGEUSDT", "ADAUSDT", "AVAXUSDT", "TRXUSDT", "DOTUSDT",
    "LINKUSDT", "LTCUSDT", "BCHUSDT", "SHIBUSDT", "INJUSDT",
    "SUIUSDT", "ARBUSDT", "OPUSDT", "SEIUSDT", "DYDXUSDT",
    "APEUSDT", "ALGOUSDT", "HBARUSDT", "WLDUSDT", "STRKUSDT",
    "ZROUSDT", "ZKUSDT", "AAVEUSDT", "CHZUSDT", "ETCUSDT",
    "WUSDT", "JTOUSDT", "FETUSDT", "TIAUSDT",
]

# Timeframe
TIMEFRAME = "1h"
HIST_BARS = 2000  # ~83 days of 1h candles

# Model
ATR_PERIOD = 14
LABEL_HORIZON = 4  # predict 4 bars (4h) ahead

# Validation gates
DSR_GATE = 0.75
PSR_GATE = 0.75
TARGET_SR = 2.0

# Risk engine
MIN_CONF = 0.55          # minimum for any signal
MIN_CONF_PREMIUM = 0.70  # premium / Discord quality
MIN_EDGE_MULT = 2.0      # prob must exceed 2x total cost
CAPITAL = 10_000
RISK_PER_TRADE = 0.01    # 1% equity per trade

# Costs (round-trip)
ROUND_TRIP_FEE = 0.002   # 0.20% maker fee
SLIPPAGE_MAP = {
    "BTCUSDT": 0.0003, "ETHUSDT": 0.0003, "BNBUSDT": 0.0005,
    "SOLUSDT": 0.0005, "XRPUSDT": 0.0007,
}
DEFAULT_SLIPPAGE = 0.001

# XGBoost hyperparameters — three model variants
XGB_CONFIGS = {
    "conservative": {
        "max_depth": 3, "learning_rate": 0.05, "n_estimators": 150,
        "reg_alpha": 1.0, "reg_lambda": 1.0,
    },
    "aggressive": {
        "max_depth": 6, "learning_rate": 0.1, "n_estimators": 250,
        "reg_alpha": 0.1, "reg_lambda": 0.1,
    },
    "balanced": {
        "max_depth": 4, "learning_rate": 0.07, "n_estimators": 200,
        "reg_alpha": 0.5, "reg_lambda": 0.5,
    },
}

# LightGBM top-gainer regressor hyperparameters
LGB_CONFIG = {
    "objective": "regression",
    "learning_rate": 0.05,
    "num_leaves": 31,
    "n_estimators": 400,
    "subsample": 0.8,
    "colsample_bytree": 0.9,
}

# Feature list (12 core features)
FEATURES = [
    "ret_1h", "ret_4h", "ret_24h",
    "rsi_14", "macd", "atr", "bb_width",
    "vol_ratio", "above_200", "fng", "btc_dom", "funding_z",
]

TOP_GAINER_FEATURES = FEATURES + ["pair_id"]

# Strategy descriptions (human-readable explanations for each pick)
STRATEGY_DESCRIPTIONS = {
    "LONG": (
        "Bullish signal: XGBoost ensemble (3 models: conservative, aggressive, balanced) "
        "predicts upward price movement in next 4 hours. Entry confirmed by trend guard "
        "(price above 200-period SMA or extreme fear F&G < 20). "
        "TP (Take Profit) = entry + 3x ATR (Average True Range). "
        "SL (Stop Loss) = entry - 2x ATR. "
        "Position sized at 1% equity risk."
    ),
    "SHORT": (
        "Bearish signal: RSI (Relative Strength Index) > 70 (overbought) AND "
        "price below 200-period SMA (Simple Moving Average) — classic bearish divergence. "
        "XGBoost ensemble confirms downward probability. "
        "TP (Take Profit) = entry - 3x ATR (Average True Range). "
        "SL (Stop Loss) = entry + 2x ATR. "
        "Position sized at 1% equity risk."
    ),
}

# Guard descriptions (explain each filter)
GUARD_DESCRIPTIONS = {
    "confidence": "Model confidence must be >= {threshold}% (ensemble average of 3 XGBoost model probabilities)",
    "cost_edge": "Predicted probability must exceed 2x total trading cost (fee + slippage) to ensure positive expected value",
    "trend": "Price must be above 200-period SMA (bullish trend) OR Fear & Greed Index < 20 (extreme fear = contrarian buy)",
    "funding": "Funding rate z-score must be within +/- 2 standard deviations (avoids extreme leverage conditions)",
    "atr_edge": "Take-profit distance (3x ATR) must exceed 2x total cost (ensures reward covers expenses)",
}
