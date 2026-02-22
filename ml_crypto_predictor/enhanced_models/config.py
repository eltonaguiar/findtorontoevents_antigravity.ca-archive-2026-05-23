"""
Enhanced ML Config — 30 Crypto Pairs × 5 Timeframes × 4 Model Variants
========================================================================
Expanded pair bucket from 14 → 30 covering majors, alts, DeFi, meme, AI/data.
"""

from pathlib import Path

# ─── Paths ────────────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
MODELS_DIR = BASE_DIR / "models"
RESULTS_DIR = BASE_DIR / "results"
AB_TEST_DIR = BASE_DIR / "ab_tests"

for d in [DATA_DIR, MODELS_DIR, RESULTS_DIR, AB_TEST_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# ─── 30 Crypto Pairs ─────────────────────────────────────────────────────────
# Expanded to cover the full ecosystem: 10 majors, 8 alts, 6 DeFi, 6 meme/AI
CRYPTO_PAIRS = [
    # === Majors (10) ===
    "BTCUSDT",    # Bitcoin
    "ETHUSDT",    # Ethereum
    "BNBUSDT",    # BNB
    "SOLUSDT",    # Solana
    "XRPUSDT",    # XRP
    "ADAUSDT",    # Cardano
    "AVAXUSDT",   # Avalanche
    "DOTUSDT",    # Polkadot
    "LINKUSDT",   # Chainlink
    "NEARUSDT",   # NEAR Protocol
    # === Alt L1/L2 (8) ===
    "SUIUSDT",    # Sui
    "TIAUSDT",    # Celestia
    "INJUSDT",    # Injective
    "ARBUSDT",    # Arbitrum
    "APTUSDT",    # Aptos
    "ATOMUSDT",   # Cosmos
    "FILUSDT",    # Filecoin
    "TRXUSDT",    # Tron
    # === DeFi (6) ===
    "AAVEUSDT",   # Aave
    "MKRUSDT",    # Maker
    "UNIUSDT",    # Uniswap
    "JUPUSDT",    # Jupiter
    "RAYUSDT",    # Raydium
    "DYDXUSDT",   # dYdX
    # === Meme & AI (6) ===
    "DOGEUSDT",   # Dogecoin
    "SHIBUSDT",   # Shiba Inu
    "PEPEUSDT",   # Pepe
    "FETUSDT",    # Fetch.ai
    "RENDERUSDT", # Render
    "WIFUSDT",    # dogwifhat
]

# ─── Timeframes ───────────────────────────────────────────────────────────────
TIMEFRAMES = {
    "5m":  {"interval": "5m",  "limit": 1000, "seq_len": 48,   "horizon": 6,   "style": "scalp"},
    "15m": {"interval": "15m", "limit": 1000, "seq_len": 48,   "horizon": 8,   "style": "scalp"},
    "1h":  {"interval": "1h",  "limit": 1000, "seq_len": 60,   "horizon": 12,  "style": "intraday"},
    "4h":  {"interval": "4h",  "limit": 1000, "seq_len": 60,   "horizon": 12,  "style": "swing"},
    "1d":  {"interval": "1d",  "limit": 365,  "seq_len": 60,   "horizon": 5,   "style": "position"},
}

# ─── Model Variants (A/B/C/D Testing) ────────────────────────────────────────
MODEL_VARIANTS = {
    "A_xgboost": {
        "type": "xgboost",
        "description": "XGBoost gradient boosting — best for tabular features, trend prediction",
        "params": {
            "n_estimators": 500,
            "max_depth": 6,
            "learning_rate": 0.01,
            "subsample": 0.8,
            "colsample_bytree": 0.8,
            "reg_alpha": 0.1,
            "reg_lambda": 1.0,
            "gamma": 0.1,
            "min_child_weight": 5,
            "scale_pos_weight": 5.0,  # Handle class imbalance
        },
    },
    "B_lightgbm": {
        "type": "lightgbm",
        "description": "LightGBM — faster training, leaf-wise splits, better on noisy data",
        "params": {
            "n_estimators": 500,
            "max_depth": 7,
            "learning_rate": 0.01,
            "num_leaves": 63,
            "subsample": 0.8,
            "colsample_bytree": 0.8,
            "reg_alpha": 0.1,
            "reg_lambda": 1.0,
            "min_child_samples": 20,
            "is_unbalance": True,
        },
    },
    "C_random_forest": {
        "type": "random_forest",
        "description": "Random Forest — diverse trees, robust to noise, less overfitting",
        "params": {
            "n_estimators": 300,
            "max_depth": 12,
            "min_samples_split": 50,
            "min_samples_leaf": 20,
            "max_features": "sqrt",
            "class_weight": "balanced_subsample",
            "bootstrap": True,
        },
    },
    "D_ensemble_stack": {
        "type": "stacking",
        "description": "Stacking meta-learner — combines A+B+C with logistic regression",
        "base_models": ["A_xgboost", "B_lightgbm", "C_random_forest"],
        "meta_params": {
            "C": 1.0,
            "class_weight": "balanced",
            "max_iter": 1000,
        },
    },
}

# ─── Feature Engineering Config ───────────────────────────────────────────────
FEATURE_GROUPS = {
    "momentum": [
        "rsi_14", "rsi_7", "rsi_slope_5", "rsi_slope_10",
        "macd_hist", "macd_signal_cross", "macd_divergence",
        "roc_5", "roc_10", "roc_20",
        "williams_r_14", "cci_20",
        "stoch_k", "stoch_d", "stoch_cross",
    ],
    "volume": [
        "vol_ratio_20", "vol_ratio_5", "vol_spike_3x",
        "obv_slope", "obv_divergence",
        "vwap_distance", "volume_ma_ratio",
        "relative_volume_1h", "cumulative_delta_proxy",
    ],
    "volatility": [
        "atr_14", "atr_ratio", "atr_percentile_60",
        "bb_width", "bb_percentb", "bb_squeeze",
        "keltner_squeeze", "realized_vol_20",
        "high_low_range_pct", "close_to_high_pct",
    ],
    "trend": [
        "ema_5_20_cross", "ema_20_50_cross", "ema_50_200_cross",
        "price_vs_ema20", "price_vs_ema50", "price_vs_ema200",
        "adx_14", "di_plus", "di_minus",
        "aroon_up", "aroon_down",
        "supertrend_signal",
    ],
    "price_structure": [
        "higher_highs_3", "lower_lows_3",
        "inside_bar", "outside_bar",
        "doji_pattern", "engulfing_pattern",
        "consolidation_range_20", "price_compression",
        "distance_from_52w_high", "distance_from_52w_low",
    ],
    "market_context": [
        "btc_correlation_20", "btc_return_1h", "btc_return_24h",
        "fear_greed_index", "funding_rate",
        "hour_sin", "hour_cos",  # Time encoding
        "day_sin", "day_cos",
    ],
}

# V3 additional feature groups (25+ new features)
V3_FEATURE_GROUPS = {
    "order_flow": [
        "buy_pressure", "sell_pressure", "pressure_imbalance",
        "whale_buy_signal", "whale_sell_signal", "cvd_acceleration",
    ],
    "advanced_volatility": [
        "parkinson_vol_20", "garman_klass_vol_20", "vol_regime_ratio",
        "vol_of_vol", "vol_zscore",
    ],
    "multi_timeframe": [
        "htf_trend_slope", "htf_ema_alignment", "rsi_consistency",
        "rsi_cross_tf_divergence", "momentum_consistency", "htf_range_position",
    ],
    "macro_context": [
        "gold_correlation_20", "gold_return_24h", "gold_momentum_diff",
        "dxy_correlation_20", "dxy_return_24h",
        "btc_beta_20", "relative_strength_btc",
    ],
}

# Total features per observation
TOTAL_FEATURES = sum(len(v) for v in FEATURE_GROUPS.values())
V3_TOTAL_FEATURES = TOTAL_FEATURES + sum(len(v) for v in V3_FEATURE_GROUPS.values())

# ─── Regime Detection ─────────────────────────────────────────────────────────
REGIME_CONFIG = {
    "n_regimes": 4,
    "labels": ["bull_low_vol", "bull_high_vol", "bear_low_vol", "bear_high_vol"],
    "features": ["return_20d", "volatility_20d", "rsi_14", "adx_14"],
    "retrain_every_days": 30,
}

# ─── TP/SL Config (ATR-based, per style) ──────────────────────────────────────
TPSL_CONFIG = {
    "scalp":    {"tp_atr_mult": 1.5, "sl_atr_mult": 0.75, "max_hold_bars": 24},
    "intraday": {"tp_atr_mult": 2.5, "sl_atr_mult": 1.0,  "max_hold_bars": 24},
    "swing":    {"tp_atr_mult": 3.5, "sl_atr_mult": 1.5,  "max_hold_bars": 20},
    "position": {"tp_atr_mult": 4.0, "sl_atr_mult": 2.0,  "max_hold_bars": 10},
}

# ─── A/B Test Evaluation Metrics ──────────────────────────────────────────────
EVALUATION_METRICS = [
    "accuracy",
    "precision",
    "recall",
    "f1_score",
    "roc_auc",
    "sharpe_ratio",
    "profit_factor",
    "max_drawdown",
    "win_rate",
    "expectancy",
]

# Minimum samples to declare a winner in A/B test
AB_TEST_MIN_SAMPLES = 100
AB_TEST_CONFIDENCE = 0.95

# V3 model-specific config
V3_CONFIG = {
    "smote_target_ratio": 0.4,       # Target minority class ratio after SMOTE
    "adaptive_target_min": 0.15,     # Min positive rate for adaptive thresholds
    "adaptive_target_max": 0.30,     # Max positive rate for adaptive thresholds
    "purge_gap": 20,                 # Bars gap between train/test in purged CV
    "cv_folds": 4,                   # Number of walk-forward CV folds
    "bootstrap_samples": 1000,       # Bootstrap iterations for significance tests
}

# ─── Binance API Config ──────────────────────────────────────────────────────
BINANCE_SPOT_BASE = "https://api.binance.com"
BINANCE_FUTURES_BASE = "https://fapi.binance.com"
COINGECKO_BASE = "https://api.coingecko.com/api/v3"
FEAR_GREED_URL = "https://api.alternative.me/fng/"
