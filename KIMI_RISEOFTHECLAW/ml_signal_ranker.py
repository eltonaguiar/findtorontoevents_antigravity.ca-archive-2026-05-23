"""
ml_signal_ranker.py -- KIMI Rise of the Claw v11.0
Random Forest Signal Ranking Engine

Learns which algorithms/symbols/regimes produce winning trades.
- Warm-start heuristic mode when < 50 closed picks
- Auto-trains RF model when >= 50 closed picks
- Injects win_probability weights into live_scanner.py all_data dict
- Outputs: data/ml_weights.json, data/rf_model.pkl, data/ml_training_stats.json
"""

import json
import logging
import warnings
import numpy as np
import pandas as pd
from pathlib import Path
from datetime import datetime, timezone
from typing import Optional

warnings.filterwarnings("ignore")
logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).parent / "data"
MODEL_PATH = DATA_DIR / "rf_model.pkl"
WEIGHTS_PATH = DATA_DIR / "ml_weights.json"
STATS_PATH = DATA_DIR / "ml_training_stats.json"

MIN_SAMPLES_FOR_ML = 50  # Below this, use heuristic
MIN_SAMPLES_PER_CLASS = 5  # Minimum wins AND losses for training

# Category encoding
CAT_MAP = {"stock": 0, "crypto": 1, "meme": 2, "penny": 3, "forex": 4}
TIER_MAP = {"TIER_1": 1, "SCOUT": 0}
REGIME_MAP = {"bull": 1, "neutral": 0, "bear": -1}
CRYPTO_REGIME_MAP = {"risk_on": 1, "neutral": 0, "defensive": -1}

# Top symbols to encode (rest -> 99)
TOP_SYMBOLS = [
    "BTC-USD",
    "ETH-USD",
    "SOL-USD",
    "AVAX-USD",
    "BNB-USD",
    "AAPL",
    "MSFT",
    "NVDA",
    "TSLA",
    "META",
    "GOOGL",
    "AMZN",
    "SPY",
    "QQQ",
    "DOGE-USD",
    "SHIB-USD",
    "PEPE-USD",
    "EURUSD=X",
    "GBPUSD=X",
    "USDJPY=X",
    "LINK-USD",
    "XRP-USD",
    "ADA-USD",
    "MATIC-USD",
]
SYM_MAP = {sym: i for i, sym in enumerate(TOP_SYMBOLS)}


def _encode_symbol(sym: str) -> int:
    return SYM_MAP.get(sym, 99)


class MLSignalRanker:
    """
    Two-mode signal ranker:
    1. Heuristic mode (< 50 closed picks): weights based on tournament Sharpe + WR + tier
    2. ML mode (>= 50 closed picks): RandomForest trained on closed pick features
    """

    def __init__(self, data_dir=None):
        self.data_dir = Path(data_dir) if data_dir else DATA_DIR
        self.model = None
        self.is_trained = False
        self.weights: dict = {}
        self._load_or_train()

    def _load_existing_model(self) -> bool:
        """Try to load a previously trained model."""
        try:
            import joblib
            if MODEL_PATH.exists():
                self.model = joblib.load(MODEL_PATH)
                self.is_trained = True
                logger.info("Loaded existing RF model from disk")
                return True
        except Exception as e:
            logger.debug(f"Could not load model: {e}")
        return False

    def _load_closed_picks(self) -> pd.DataFrame:
        """Extract all closed picks from live_competition.json."""
        comp_path = self.data_dir / "live_competition.json"
        if not comp_path.exists():
            return pd.DataFrame()
        try:
            with open(comp_path) as f:
                comp = json.load(f)
        except Exception:
            return pd.DataFrame()
        records = []
        for algo in comp.get("algorithms", []):
            algo_id = algo.get("id", "")
            category = algo.get("category", "stock")
            tier = algo.get("tier", "SCOUT")
            for pick in algo.get("closedPicks", []):
                # Derive status from exitReason/pnl if no explicit status field
                status = pick.get("status", "")
                if not status or status == "OPEN":
                    exit_reason = (pick.get("exitReason") or "").upper()
                    pnl = pick.get("pnl", pick.get("pnl_pct", 0)) or 0
                    if "TAKE_PROFIT" in exit_reason:
                        status = "WON"
                    elif "STOP_LOSS" in exit_reason:
                        status = "LOST"
                    elif "EXPIRED" in exit_reason or "MAX_HOLD" in exit_reason:
                        status = "WON" if pnl > 0 else "LOST"
                    elif pick.get("exitDate"):
                        # Has an exit date = closed trade, derive from PnL
                        status = "WON" if pnl > 0 else "LOST"
                    else:
                        continue  # Truly unclosed, skip
                if status not in ("WON", "LOST", "EXPIRED"):
                    continue
                # Use returnPct (percentage) if available, fall back to pnl_pct
                pnl_pct = pick.get("returnPct", pick.get("grossReturnPct",
                          pick.get("pnl_pct", 0))) or 0
                records.append({
                    "algo_id": algo_id,
                    "symbol": pick.get("symbol", ""),
                    "category": category,
                    "tier": tier,
                    "entry_price": pick.get("entryPrice", 0),
                    "exit_price": pick.get("currentPrice", pick.get("exitPrice", 0)),
                    "pnl_pct": pnl_pct,
                    "status": status,
                    "won": 1 if status == "WON" else 0,
                    "reason": pick.get("reason", ""),
                    "algo_drought": algo.get("droughtScans", 0),
                })
        return pd.DataFrame(records)

    def _load_tournament_stats(self) -> dict:
        """Load current tournament scores per algo."""
        t_path = self.data_dir / "tournament.json"
        if not t_path.exists():
            return {}
        try:
            with open(t_path) as f:
                t = json.load(f)
            stats = {}
            for r in t.get("rankings", []):
                stats[r["id"]] = {
                    "score": r.get("score", 46.0),
                    "sharpe": r.get("sharpe", 0.0),
                    "win_rate": r.get("winRate", 50.0) / 100,
                    "closed_picks": r.get("closedPicks", 0),
                    "kelly": r.get("kellyFraction", 0.0),
                    "tier": r.get("tier", "SCOUT"),
                    "category": r.get("category", "stock"),
                    "drought": r.get("droughtScans", 0),
                }
            return stats
        except Exception:
            return {}

    def _load_regime_cache(self) -> dict:
        """Load current market regime."""
        cache_paths = [
            self.data_dir.parent.parent / "STOCKS" / "competition" / ".regime_cache.json",
            Path("STOCKS/competition/.regime_cache.json"),
        ]
        for p in cache_paths:
            if p.exists():
                try:
                    with open(p) as f:
                        return json.load(f)
                except Exception:
                    pass
        return {"regime": "neutral", "crypto_regime": "neutral",
                "hmm_confidence": 0.5, "vol_20d": 0.01}

    def _build_features(self, df: pd.DataFrame, tournament_stats: dict) -> pd.DataFrame:
        """Build feature matrix from closed picks."""
        regime = self._load_regime_cache()
        features = []
        for _, row in df.iterrows():
            algo_stats = tournament_stats.get(row["algo_id"], {})
            feat = {
                "algo_id_enc": hash(row["algo_id"]) % 1000,
                "category_enc": CAT_MAP.get(row["category"], 0),
                "symbol_enc": _encode_symbol(row["symbol"]),
                "tier_enc": TIER_MAP.get(row["tier"], 0),
                "algo_wr": algo_stats.get("win_rate", 0.5),
                "algo_sharpe": min(algo_stats.get("sharpe", 0.0), 5.0),
                "algo_drought": row.get("algo_drought", 0),
                "algo_closed": algo_stats.get("closed_picks", 0),
                "algo_kelly": algo_stats.get("kelly", 0.0),
                "regime_enc": REGIME_MAP.get(regime.get("regime", "neutral"), 0),
                "crypto_regime_enc": CRYPTO_REGIME_MAP.get(regime.get("crypto_regime", "neutral"), 0),
                "hmm_confidence": regime.get("hmm_confidence", 0.5),
                "vol_20d": regime.get("vol_20d", 0.01),
                "btc_eth_ratio": regime.get("btc_eth_ratio", 1.0),
            }
            features.append(feat)
        return pd.DataFrame(features)

    def train_if_ready(self) -> bool:
        """Train RF model if enough closed picks available."""
        df = self._load_closed_picks()
        if len(df) < MIN_SAMPLES_FOR_ML:
            logger.info(f"ML ranker: heuristic mode ({len(df)} closed picks, need {MIN_SAMPLES_FOR_ML})")
            self.is_trained = False
            self._compute_heuristic_weights()
            return False
        wins = int(df["won"].sum())
        losses = len(df) - wins
        if wins < MIN_SAMPLES_PER_CLASS or losses < MIN_SAMPLES_PER_CLASS:
            logger.info(f"ML ranker: class imbalance (wins={wins}, losses={losses}), using heuristic")
            self._compute_heuristic_weights()
            return False
        return self._train_model(df)

    def _train_model(self, df: pd.DataFrame) -> bool:
        """Train RandomForest on closed picks."""
        try:
            from sklearn.ensemble import RandomForestClassifier
            from sklearn.model_selection import cross_val_score, TimeSeriesSplit
            import joblib
            t_stats = self._load_tournament_stats()
            X = self._build_features(df, t_stats)
            y = df["won"].values
            wins = int(y.sum())
            model = RandomForestClassifier(
                n_estimators=200,
                max_depth=8,
                min_samples_leaf=3,
                class_weight="balanced",
                random_state=42,
                n_jobs=-1,
            )
            # TimeSeriesSplit prevents look-ahead bias in trading data. Fixed 2026-03-13
            cv_scores = cross_val_score(model, X, y, cv=TimeSeriesSplit(n_splits=5), scoring="roc_auc")
            avg_auc = cv_scores.mean()
            model.fit(X, y)
            self.model = model
            self.is_trained = True
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            joblib.dump(model, MODEL_PATH)
            feat_importance = dict(zip(X.columns, model.feature_importances_.tolist()))
            stats = {
                "trained_at": datetime.now(timezone.utc).isoformat(),
                "n_samples": len(df),
                "n_wins": int(y.sum()),
                "n_losses": int(len(y) - y.sum()),
                "cv_auc_mean": round(float(avg_auc), 4),
                "cv_auc_std": round(float(cv_scores.std()), 4),
                "feature_importances": feat_importance,
                "mode": "random_forest",
            }
            with open(STATS_PATH, "w") as f:
                json.dump(stats, f, indent=2)
            logger.info(f"RF model trained: {len(df)} samples, AUC={avg_auc:.3f}")
            self._compute_ml_weights(df, t_stats)
            return True
        except Exception as e:
            logger.warning(f"RF training failed: {e}, falling back to heuristic")
            self._compute_heuristic_weights()
            return False

    def _compute_heuristic_weights(self):
        """Heuristic weights based on Sharpe + WR + tier (no ML)."""
        t_stats = self._load_tournament_stats()
        weights = {}
        for algo_id, stats in t_stats.items():
            tier = stats.get("tier", "")
            tier_bonus = 0.25 if tier == "TIER_1" else (-0.05 if tier == "SCOUT" else 0.0)
            wr = stats.get("win_rate", 0.5)
            sharpe = min(stats.get("sharpe", 0.0), 3.0) / 3.0
            drought = stats.get("drought", 0)
            drought_pen = min(drought * 0.01, 0.2)  # Penalize droughts
            score = 0.5 + (wr - 0.5) * 0.4 + sharpe * 0.3 + tier_bonus - drought_pen
            weights[algo_id] = {"overall": round(min(max(score, 0.1), 0.95), 3), "mode": "heuristic"}
        self.weights = weights
        self._save_weights(weights)

    def _compute_ml_weights(self, df: pd.DataFrame, t_stats: dict):
        """Compute per-algo ML win probabilities."""
        weights = {}
        for algo_id in t_stats:
            regime = self._load_regime_cache()
            algo_stats = t_stats.get(algo_id, {})
            feat_row = {
                "algo_id_enc": hash(algo_id) % 1000,
                "category_enc": CAT_MAP.get(algo_stats.get("category", "stock"), 0),
                "symbol_enc": 99,
                "tier_enc": TIER_MAP.get(algo_stats.get("tier", "SCOUT"), 0),
                "algo_wr": algo_stats.get("win_rate", 0.5),
                "algo_sharpe": min(algo_stats.get("sharpe", 0.0), 5.0),
                "algo_drought": algo_stats.get("drought", 0),
                "algo_closed": algo_stats.get("closed_picks", 0),
                "algo_kelly": algo_stats.get("kelly", 0.0),
                "regime_enc": REGIME_MAP.get(regime.get("regime", "neutral"), 0),
                "crypto_regime_enc": CRYPTO_REGIME_MAP.get(regime.get("crypto_regime", "neutral"), 0),
                "hmm_confidence": regime.get("hmm_confidence", 0.5),
                "vol_20d": regime.get("vol_20d", 0.01),
                "btc_eth_ratio": regime.get("btc_eth_ratio", 1.0),
            }
            X = pd.DataFrame([feat_row])
            try:
                prob = float(self.model.predict_proba(X)[0][1])
                weights[algo_id] = {"overall": round(prob, 3), "mode": "random_forest"}
            except Exception:
                weights[algo_id] = {"overall": 0.5, "mode": "error"}
        self.weights = weights
        self._save_weights(weights)

    def _save_weights(self, weights: dict):
        """Save weights to data/ml_weights.json."""
        out = {
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "mode": "random_forest" if self.is_trained else "heuristic",
            "algo_weights": weights,
        }
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(WEIGHTS_PATH, "w") as f:
            json.dump(out, f, indent=2)

    def _load_or_train(self):
        """Load existing model or compute weights."""
        if not self._load_existing_model():
            self.train_if_ready()
        else:
            self._compute_ml_weights(pd.DataFrame(), self._load_tournament_stats())

    def get_weights(self) -> dict:
        """Return current weights dict for injection into all_data."""
        if not self.weights:
            self._compute_heuristic_weights()
        return self.weights

    def get_allocation_multiplier(self, algo_id: str) -> float:
        """Return allocation multiplier based on ML win probability (0.5x - 1.5x)."""
        weights = self.get_weights()
        prob = weights.get(algo_id, {}).get("overall", 0.5)
        multiplier = 0.5 + prob  # prob=0.5 -> 1.0x, prob=0.8 -> 1.3x, prob=0.3 -> 0.8x
        return round(min(max(multiplier, 0.5), 1.5), 2)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("MLSignalRanker -- testing...")
    ranker = MLSignalRanker()
    weights = ranker.get_weights()
    mode = "random_forest" if ranker.is_trained else "heuristic"
    print(f"Mode: {mode}")
    print(f"Algorithms weighted: {len(weights)}")
    if weights:
        top = sorted(weights.items(), key=lambda x: x[1].get("overall", 0), reverse=True)[:5]
        print("Top 5 by win probability:")
        for algo_id, w_item in top:
            ov = w_item.get("overall", 0)
            print(f"  {algo_id}: {ov:.3f}")
    print(f"Weights saved to {WEIGHTS_PATH}")