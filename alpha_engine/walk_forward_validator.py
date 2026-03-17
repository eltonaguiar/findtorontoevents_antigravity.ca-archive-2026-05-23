"""
ALPHA_ENGINE — Walk-Forward Out-of-Sample Validation
======================================================
Anchored expanding-window walk-forward validation for the ML signal ranker.
Required by ChatGPT and Mercury before live ML deployment: "Don't skip
validation. Walk-forward OOS is non-negotiable before live deployment."

Protocol (anchored expanding window):
  - min_train_size: 50 picks (minimum to train ML — matches MLSignalRanker)
  - test_window: 20 picks (each fold tests on 20 unseen picks)
  - gap: 5 picks (prevents lookahead from TP/SL resolution lag)
  - Advance by test_window each fold; training window grows each iteration

Metrics per fold:
  - Accuracy, Precision, Recall, F1
  - Brier score (calibration — lower is better)
  - Expected calibration error (ECE)
  - Profit factor (sum of winning PnL / abs sum of losing PnL)
  - Heuristic baseline accuracy (to measure ML uplift)

Aggregate metrics:
  - Mean +/- std of all fold metrics
  - Worst-fold performance (stress test)
  - Cumulative equity curve across OOS folds
  - ML vs heuristic comparison per fold

Usage:
    python walk_forward_validator.py
    python walk_forward_validator.py --min-train 30 --test-window 15 --gap 3
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import numpy as np

# ---------------------------------------------------------------------------
# Transaction cost constant: 0.1% per side (0.2% round trip)
# Applied to each trade's PnL in fold evaluation for realistic backtesting.
# ---------------------------------------------------------------------------
TRANSACTION_COST_PCT = 0.002  # 0.2% round-trip (taker fee on most exchanges)

# ---------------------------------------------------------------------------
# Resolve imports — this file lives in alpha_engine/
# ---------------------------------------------------------------------------
_ENGINE_DIR = Path(__file__).resolve().parent
if str(_ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(_ENGINE_DIR))

from config import DATA_DIR

# ---------------------------------------------------------------------------
# Constants inlined from ml_ranker.py to avoid pulling in pandas at import
# ---------------------------------------------------------------------------
CATEGORY_MAP = {"crypto": 0, "forex": 1, "stock": 2, "penny": 3, "meme": 4}
REGIME_MAP = {"bull": 1, "neutral": 0, "bear": -1, "risk_on": 1, "risk_off": -1}


def _parse_signal_ts(signal: dict) -> Optional[datetime]:
    """Return a datetime from any timestamp field in the signal, or None."""
    for key in ("generated_at", "entry_time", "created_at", "timestamp"):
        val = signal.get(key)
        if val:
            try:
                if isinstance(val, datetime):
                    return val
                return datetime.fromisoformat(str(val).replace("Z", "+00:00"))
            except Exception:
                continue
    return None


def _ts_hour(signal: dict) -> float:
    """Hour-of-day (UTC) when the signal was generated, 0-23."""
    ts = _parse_signal_ts(signal)
    return float((ts or datetime.now(timezone.utc)).hour)


def _ts_dow(signal: dict) -> float:
    """Day-of-week (Mon=0 ... Sun=6) when the signal was generated."""
    ts = _parse_signal_ts(signal)
    return float((ts or datetime.now(timezone.utc)).weekday())


# ---------------------------------------------------------------------------
# Model availability (mirrors ml_ranker.py)
# ---------------------------------------------------------------------------
try:
    import xgboost as xgb
    _HAS_XGBOOST = True
except ImportError:
    _HAS_XGBOOST = False

try:
    import lightgbm as lgb
    _HAS_LIGHTGBM = True
except ImportError:
    _HAS_LIGHTGBM = False


class WalkForwardValidator:
    """
    Walk-forward OOS validation for the ML signal ranker.

    Uses an anchored expanding window: train on all data up to time T,
    skip a gap to avoid lookahead, then test on the next test_window picks.
    Advances by test_window picks each fold.
    """

    CLOSED_PICKS_PATH = DATA_DIR / "closed_picks.json"
    REPORT_PATH = DATA_DIR / "walk_forward_report.json"

    def __init__(
        self,
        min_train: int = 50,
        test_window: int = 20,
        gap: int = 5,
    ):
        self.min_train = min_train
        self.test_window = test_window
        self.gap = gap

    # ------------------------------------------------------------------
    # Data loading
    # ------------------------------------------------------------------

    def _load_closed_picks(self, path: Optional[Path] = None) -> list[dict]:
        """Load and sort closed picks chronologically."""
        fpath = path or self.CLOSED_PICKS_PATH
        if not fpath.exists():
            return []

        with open(fpath, "r") as f:
            picks = json.load(f)

        # Sort by timestamp (or closed_at, or entry_date) — chronological
        def sort_key(p: dict) -> str:
            for field in ("closed_at", "timestamp", "exit_date", "entry_date"):
                val = p.get(field)
                if val:
                    return str(val)
            return ""

        picks.sort(key=sort_key)
        return picks

    # ------------------------------------------------------------------
    # Feature engineering (standalone — no database dependency)
    # ------------------------------------------------------------------

    def _build_strategy_stats(self, picks: list[dict]) -> dict[str, dict]:
        """
        Build per-strategy stats from a list of picks (training set only).
        Mirrors what database.compute_strategy_stats() returns, but from
        raw pick dicts so we don't need a DB connection.
        """
        from collections import defaultdict

        strat_pnls: dict[str, list[float]] = defaultdict(list)
        for p in picks:
            strat = p.get("strategy", "unknown")
            pnl = p.get("pnl_pct")
            if pnl is not None:
                strat_pnls[strat].append(float(pnl))

        stats = {}
        for strat, pnls in strat_pnls.items():
            if not pnls:
                stats[strat] = {"win_rate": 0.5, "sharpe": 0, "closed_picks": 0}
                continue

            arr = np.array(pnls)
            wins = int(np.sum(arr > 0))
            wr = wins / len(arr)
            sharpe = (
                float(arr.mean() / arr.std() * np.sqrt(252))
                if arr.std() > 0
                else 0.0
            )
            stats[strat] = {
                "strategy": strat,
                "win_rate": wr,
                "sharpe": sharpe,
                "closed_picks": len(arr),
            }
        return stats

    def _build_strategy_encoder(self, picks: list[dict]) -> dict[str, int]:
        """Build label encoding for strategy names from training data."""
        strategies = sorted(set(p.get("strategy", "unknown") for p in picks))
        return {s: i for i, s in enumerate(strategies)}

    def _pick_to_features(
        self,
        pick: dict,
        strategy_encoder: dict[str, int],
        strategy_stats: dict[str, dict],
    ) -> Optional[np.ndarray]:
        """
        Convert a closed pick dict to a feature vector.
        Mirrors MLSignalRanker._signal_to_features() but works from raw dicts
        without importing ml_ranker (avoids pandas dependency at import time).
        """
        strat = pick.get("strategy", "unknown")
        cat = pick.get("category", "")
        stats = strategy_stats.get(strat, {})

        try:
            hour = _ts_hour(pick)
            feat = [
                strategy_encoder.get(strat, -1),
                CATEGORY_MAP.get(cat, 2),
                pick.get("confidence", 0.5) or 0.5,
                (pick.get("rsi_at_entry", 50) or 50) / 100.0,
                min(pick.get("volume_ratio", 1.0) or 1.0, 10.0) / 10.0,
                min(pick.get("risk_reward", 1.5) or 1.5, 5.0) / 5.0,
                min(pick.get("atr_at_entry", 0) or 0, 1000) / 1000.0,
                hour / 23.0,
                _ts_dow(pick) / 6.0,
                REGIME_MAP.get(
                    (pick.get("regime_at_entry") or "neutral"), 0
                ),
                0.0,  # entry_distance_sma placeholder
                stats.get("win_rate", 0.5),
                min(max(stats.get("sharpe", 0), -3), 3) / 3.0,
                min(stats.get("closed_picks", 0), 100) / 100.0,
                0.0,  # pnl_momentum placeholder
                0.0,  # signal_convergence placeholder
                0.0,  # category_momentum placeholder
                0.5,  # bb_pct_b placeholder
                # --- v2 features ---
                max(0, min(pick.get("spread_pct", 0.001) or 0.001, 0.05)),
                max(0, min(pick.get("wick_ratio", 0.5) or 0.5, 1.0)),
                min(pick.get("consecutive_losses", 0) or 0, 20) / 20.0,
                max(-1, min(pick.get("strategy_pnl_last10", 0) or 0, 1)),
                max(0, min(pick.get("market_fear_greed", 0.5) or 0.5, 1.0)),
                max(-0.01, min(pick.get("funding_rate", 0) or 0, 0.01)) / 0.01,
                max(-1, min(pick.get("entry_distance_vwap", 0) or 0, 1)),
                # --- Phase 3 features ---
                math.cos(2 * math.pi * hour / 24.0),
                math.sin(2 * math.pi * hour / 24.0),
                max(-1, min(pick.get("ema_position", 0) or 0, 1)),
                max(-1, min(pick.get("orderbook_imbalance", 0) or 0, 1)),
                max(-1, min(pick.get("cvd_divergence", 0) or 0, 1)),
            ]
            return np.array(feat, dtype=np.float64)
        except Exception:
            return None

    def _pick_to_label(self, pick: dict) -> int:
        """Convert a closed pick to binary label (1=win, 0=loss)."""
        status = pick.get("status", "")
        if status == "WON":
            return 1
        elif status == "LOST":
            return 0
        else:
            pnl = float(pick.get("pnl_pct", 0) or 0)
            return 1 if pnl > 0 else 0

    # ------------------------------------------------------------------
    # Heuristic baseline scorer
    # ------------------------------------------------------------------

    def _heuristic_predict(
        self, pick: dict, strategy_stats: dict[str, dict]
    ) -> float:
        """
        Heuristic prediction matching MLSignalRanker._heuristic_score().
        Inlined here to avoid importing ml_ranker (pandas dependency).
        Returns a probability estimate 0-1.
        """
        stats = strategy_stats.get(pick.get("strategy", ""), {})
        score = 0.50

        conf = pick.get("confidence", 0.5) or 0.5
        score += (conf - 0.5) * 0.3

        rr = pick.get("risk_reward", 1.5) or 1.5
        if rr > 3.0:
            score += 0.10
        elif rr > 2.0:
            score += 0.05

        rsi_val = pick.get("rsi_at_entry", 50) or 50
        if 30 <= rsi_val <= 55:
            score += 0.05
        elif rsi_val > 75:
            score -= 0.10

        vol_r = pick.get("volume_ratio", 1.0) or 1.0
        if vol_r > 2.0:
            score += 0.05

        if stats:
            wr = stats.get("win_rate", 0)
            if wr > 0.6:
                score += 0.08
            elif wr > 0.5:
                score += 0.04
            sharpe = stats.get("sharpe", 0)
            if sharpe > 1.0:
                score += 0.05

        # Regime alignment
        regime = (pick.get("regime_at_entry") or "neutral").lower()
        direction = (
            pick.get("signal_type") or pick.get("direction") or ""
        ).upper()
        if regime in ("bear", "risk_off") and direction == "SHORT":
            score += 0.08
        elif regime in ("bull", "risk_on") and direction in ("BUY", "LONG"):
            score += 0.08
        elif regime in ("bear", "risk_off") and direction in ("BUY", "LONG"):
            score -= 0.12

        # Funding rate
        funding = pick.get("funding_rate", 0) or 0
        if funding > 0.0001 and direction == "SHORT":
            score += 0.06
        elif funding < -0.0001 and direction in ("BUY", "LONG"):
            score += 0.06

        # Time of day
        hour = _ts_hour(pick)
        if hour in (0, 8, 16):
            score += 0.03
        elif 6 <= hour <= 8:
            score -= 0.03

        return max(0.0, min(1.0, round(score, 3)))

    # ------------------------------------------------------------------
    # Single fold execution
    # ------------------------------------------------------------------

    def _train_model(
        self, X_train: np.ndarray, y_train: np.ndarray
    ):
        """
        Train a model on the given data, mirroring MLSignalRanker.train().
        Returns the fitted Pipeline.
        """
        from sklearn.pipeline import Pipeline
        from sklearn.preprocessing import StandardScaler

        if _HAS_XGBOOST:
            estimator = xgb.XGBClassifier(
                n_estimators=300,
                max_depth=6,
                learning_rate=0.05,
                subsample=0.8,
                colsample_bytree=0.8,
                scale_pos_weight=max(
                    1, sum(y_train == 0) / max(1, sum(y_train == 1))
                ),
                random_state=42,
                n_jobs=-1,
                verbosity=0,
                eval_metric="logloss",
            )
            step_name = "xgb"
        elif _HAS_LIGHTGBM:
            estimator = lgb.LGBMClassifier(
                n_estimators=300,
                max_depth=6,
                learning_rate=0.05,
                num_leaves=31,
                min_child_samples=5,
                subsample=0.8,
                colsample_bytree=0.8,
                class_weight="balanced",
                random_state=42,
                n_jobs=-1,
                verbose=-1,
            )
            step_name = "lgbm"
        else:
            from sklearn.ensemble import RandomForestClassifier

            estimator = RandomForestClassifier(
                n_estimators=200,
                max_depth=8,
                min_samples_split=5,
                min_samples_leaf=2,
                class_weight="balanced",
                random_state=42,
                n_jobs=-1,
            )
            step_name = "rf"

        model = Pipeline([("scaler", StandardScaler()), (step_name, estimator)])
        model.fit(X_train, y_train)
        return model

    def _single_fold(
        self,
        train_picks: list[dict],
        test_picks: list[dict],
        fold_num: int,
    ) -> dict:
        """
        Execute a single walk-forward fold:
        1. Build features from train_picks
        2. Train ML model
        3. Score test_picks with both ML and heuristic
        4. Compute metrics
        """
        # Build encoder and stats from training data only (no lookahead)
        strategy_encoder = self._build_strategy_encoder(train_picks)
        strategy_stats = self._build_strategy_stats(train_picks)

        # Build training features
        X_train_list, y_train_list = [], []
        for p in train_picks:
            feat = self._pick_to_features(p, strategy_encoder, strategy_stats)
            if feat is not None:
                X_train_list.append(feat)
                y_train_list.append(self._pick_to_label(p))

        if len(X_train_list) < self.min_train:
            return {
                "fold": fold_num,
                "status": "skipped",
                "reason": f"Only {len(X_train_list)} usable training samples",
            }

        X_train = np.array(X_train_list)
        y_train = np.array(y_train_list)

        # Check for class balance — need both classes
        unique_classes = np.unique(y_train)
        if len(unique_classes) < 2:
            return {
                "fold": fold_num,
                "status": "skipped",
                "reason": f"Only one class in training data (class={unique_classes[0]})",
            }

        # Train model
        model = self._train_model(X_train, y_train)

        # Score test picks
        y_true, y_prob_ml, y_prob_heuristic, pnl_list = [], [], [], []

        for p in test_picks:
            feat = self._pick_to_features(p, strategy_encoder, strategy_stats)
            if feat is None:
                continue

            label = self._pick_to_label(p)
            y_true.append(label)

            # ML prediction
            try:
                proba = model.predict_proba(feat.reshape(1, -1))[0]
                win_prob = float(proba[1]) if len(proba) > 1 else float(proba[0])
            except Exception:
                win_prob = 0.5
            y_prob_ml.append(win_prob)

            # Heuristic baseline
            h_prob = self._heuristic_predict(p, strategy_stats)
            y_prob_heuristic.append(h_prob)

            # PnL for profit factor
            pnl = float(p.get("pnl_pct", 0) or 0)
            pnl_list.append(pnl)

        if not y_true:
            return {
                "fold": fold_num,
                "status": "skipped",
                "reason": "No valid test samples after feature engineering",
            }

        y_true = np.array(y_true)
        y_prob_ml = np.array(y_prob_ml)
        y_prob_heuristic = np.array(y_prob_heuristic)
        pnl_arr_raw = np.array(pnl_list)

        # Compute in-sample (IS) accuracy for WFE ratio
        try:
            is_proba = model.predict_proba(X_train)
            is_win_prob = is_proba[:, 1] if is_proba.shape[1] > 1 else is_proba[:, 0]
            is_pred = (is_win_prob >= 0.5).astype(int)
            is_accuracy = float(np.mean(is_pred == y_train))
            is_sharpe_vals = []
            for p_idx, p in enumerate(train_picks):
                pnl_val = float(p.get("pnl_pct", 0) or 0)
                is_sharpe_vals.append(pnl_val)
            is_arr = np.array(is_sharpe_vals)
            is_sharpe = float(is_arr.mean() / is_arr.std() * np.sqrt(252)) if len(is_arr) > 1 and is_arr.std() > 0 else 0.0
        except Exception:
            is_accuracy = 0.5
            is_sharpe = 0.0

        # Apply transaction costs: deduct 0.2% round-trip from each trade's PnL
        pnl_arr = pnl_arr_raw - TRANSACTION_COST_PCT

        # Compute metrics for ML (cost-adjusted PnL)
        ml_metrics = self._compute_metrics(
            y_true, y_prob_ml, pnl_arr, threshold=0.5
        )

        # Also compute raw (no-cost) ML metrics for comparison logging
        ml_metrics_raw = self._compute_metrics(
            y_true, y_prob_ml, pnl_arr_raw, threshold=0.5
        )

        # Compute metrics for heuristic baseline (cost-adjusted)
        heuristic_metrics = self._compute_metrics(
            y_true, y_prob_heuristic, pnl_arr, threshold=0.5
        )

        # Log cost impact per fold
        raw_pf = ml_metrics_raw.get("profit_factor", 0)
        adj_pf = ml_metrics.get("profit_factor", 0)
        raw_pf_str = f"{raw_pf:.2f}" if raw_pf != "inf" else "inf"
        adj_pf_str = f"{adj_pf:.2f}" if adj_pf != "inf" else "inf"
        print(
            f"  Fold {fold_num}: PF raw={raw_pf_str} cost-adjusted={adj_pf_str} "
            f"(txn cost={TRANSACTION_COST_PCT:.1%}/trade, {len(y_true)} trades)"
        )

        return {
            "fold": fold_num,
            "status": "ok",
            "train_size": len(X_train),
            "test_size": len(y_true),
            "train_class_balance": {
                "wins": int(y_train.sum()),
                "losses": int(len(y_train) - y_train.sum()),
            },
            "test_class_balance": {
                "wins": int(y_true.sum()),
                "losses": int(len(y_true) - y_true.sum()),
            },
            "ml": ml_metrics,
            "ml_raw": ml_metrics_raw,
            "heuristic": heuristic_metrics,
            "ml_uplift_accuracy": round(
                ml_metrics["accuracy"] - heuristic_metrics["accuracy"], 4
            ),
            "test_pnl_sum": round(float(pnl_arr.sum()), 6),
            "test_pnl_sum_raw": round(float(pnl_arr_raw.sum()), 6),
            "transaction_cost_pct": TRANSACTION_COST_PCT,
            "is_accuracy": round(is_accuracy, 4),
            "is_sharpe": round(is_sharpe, 4),
        }

    def _compute_metrics(
        self,
        y_true: np.ndarray,
        y_prob: np.ndarray,
        pnl_arr: np.ndarray,
        threshold: float = 0.5,
    ) -> dict:
        """Compute classification and trading metrics for a fold."""
        n = len(y_true)
        y_pred = (y_prob >= threshold).astype(int)

        # Basic classification
        tp = int(np.sum((y_pred == 1) & (y_true == 1)))
        fp = int(np.sum((y_pred == 1) & (y_true == 0)))
        tn = int(np.sum((y_pred == 0) & (y_true == 0)))
        fn = int(np.sum((y_pred == 0) & (y_true == 1)))

        accuracy = (tp + tn) / n if n > 0 else 0
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0
        f1 = (
            2 * precision * recall / (precision + recall)
            if (precision + recall) > 0
            else 0
        )

        # Brier score: mean squared error of probability estimates
        brier = float(np.mean((y_prob - y_true) ** 2))

        # Expected Calibration Error (5 bins)
        ece = self._expected_calibration_error(y_true, y_prob, n_bins=5)

        # Profit factor: for picks the model predicts as wins (prob >= threshold)
        selected = y_pred == 1
        if selected.any():
            selected_pnl = pnl_arr[selected]
            wins_pnl = float(selected_pnl[selected_pnl > 0].sum())
            losses_pnl = float(abs(selected_pnl[selected_pnl <= 0].sum()))
            profit_factor = (
                wins_pnl / losses_pnl if losses_pnl > 0 else float("inf")
            )
        else:
            profit_factor = 0.0

        return {
            "accuracy": round(accuracy, 4),
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            "brier_score": round(brier, 4),
            "ece": round(ece, 4),
            "profit_factor": round(profit_factor, 4) if profit_factor != float("inf") else "inf",
            "confusion": {"tp": tp, "fp": fp, "tn": tn, "fn": fn},
        }

    @staticmethod
    def _expected_calibration_error(
        y_true: np.ndarray, y_prob: np.ndarray, n_bins: int = 5
    ) -> float:
        """
        Expected Calibration Error: measures how well predicted probabilities
        match actual frequencies. Lower is better.
        """
        bin_edges = np.linspace(0, 1, n_bins + 1)
        ece = 0.0
        total = len(y_true)
        if total == 0:
            return 0.0

        for i in range(n_bins):
            mask = (y_prob >= bin_edges[i]) & (y_prob < bin_edges[i + 1])
            # Include upper edge in last bin
            if i == n_bins - 1:
                mask = (y_prob >= bin_edges[i]) & (y_prob <= bin_edges[i + 1])

            bin_count = int(mask.sum())
            if bin_count == 0:
                continue

            bin_accuracy = float(y_true[mask].mean())
            bin_confidence = float(y_prob[mask].mean())
            ece += (bin_count / total) * abs(bin_accuracy - bin_confidence)

        return ece

    # ------------------------------------------------------------------
    # Main runner
    # ------------------------------------------------------------------

    def run(self, picks_data: list[dict]) -> dict:
        """
        Run all walk-forward folds on the provided picks data.
        Picks must be sorted chronologically (oldest first).

        Returns a dict with per-fold results, aggregate metrics, and
        a cumulative equity curve.
        """
        n = len(picks_data)

        if n < self.min_train + self.gap + self.test_window:
            return {
                "status": "insufficient_data",
                "message": (
                    f"Insufficient data for walk-forward validation. "
                    f"Need at least {self.min_train + self.gap + self.test_window} "
                    f"closed picks (have {n}). "
                    f"Breakdown: {self.min_train} train + {self.gap} gap + "
                    f"{self.test_window} test."
                ),
                "total_picks": n,
                "required": self.min_train + self.gap + self.test_window,
                "folds": [],
            }

        folds = []
        fold_num = 0

        # Anchored expanding window
        train_end = self.min_train
        while True:
            test_start = train_end + self.gap
            test_end = test_start + self.test_window

            if test_end > n:
                # Not enough data for a full test window — use what's left
                # if at least 5 picks remain
                if test_start < n and (n - test_start) >= 5:
                    test_end = n
                else:
                    break

            train_picks = picks_data[:train_end]
            test_picks = picks_data[test_start:test_end]

            fold_result = self._single_fold(train_picks, test_picks, fold_num)
            folds.append(fold_result)

            fold_num += 1
            train_end += self.test_window

            if test_end >= n:
                break

        # Aggregate results
        valid_folds = [f for f in folds if f.get("status") == "ok"]
        aggregate = self._aggregate_metrics(valid_folds)

        # Walk-Forward Efficiency (WFE): OOS metric / IS metric
        # WFE < 0.5 suggests overfitting; WFE near 1.0 = robust
        wfe = 0.0
        if valid_folds:
            oos_accs = [f.get("ml", {}).get("accuracy", 0) for f in valid_folds if f.get("ml", {}).get("accuracy") is not None]
            is_accs = [f.get("is_accuracy", 0) for f in valid_folds if f.get("is_accuracy")]
            mean_oos_metric = float(np.mean(oos_accs)) if oos_accs else 0.0
            mean_is_metric = float(np.mean(is_accs)) if is_accs else 0.0
            wfe = mean_oos_metric / max(mean_is_metric, 1e-6)
            logging.info(f"Walk-Forward Efficiency: {wfe:.3f} (< 0.5 = likely overfit)")

        # Cumulative equity curve across OOS folds
        equity_curve = self._build_equity_curve(picks_data, valid_folds)

        return {
            "status": "complete",
            "wfe": round(wfe, 4),
            "total_picks": n,
            "total_folds": len(folds),
            "valid_folds": len(valid_folds),
            "skipped_folds": len(folds) - len(valid_folds),
            "parameters": {
                "min_train": self.min_train,
                "test_window": self.test_window,
                "gap": self.gap,
            },
            "model_type": (
                "XGBoost" if _HAS_XGBOOST
                else "LightGBM" if _HAS_LIGHTGBM
                else "RandomForest"
            ),
            "folds": folds,
            "aggregate": aggregate,
            "equity_curve": equity_curve,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    def run_from_file(self, path: Optional[Path] = None) -> dict:
        """Load closed picks from JSON and run walk-forward validation."""
        picks = self._load_closed_picks(path)
        if not picks:
            return {
                "status": "no_data",
                "message": (
                    f"No closed picks found at "
                    f"{path or self.CLOSED_PICKS_PATH}. "
                    f"Need at least {self.min_train} closed picks."
                ),
                "folds": [],
            }
        return self.run(picks)

    # ------------------------------------------------------------------
    # Aggregation
    # ------------------------------------------------------------------

    def _aggregate_metrics(self, valid_folds: list[dict]) -> dict:
        """Compute aggregate statistics across all valid folds."""
        if not valid_folds:
            return {"status": "no_valid_folds"}

        def _agg(key: str, source: str = "ml") -> dict:
            vals = []
            for f in valid_folds:
                v = f.get(source, {}).get(key)
                if v is not None and v != "inf":
                    vals.append(float(v))
            if not vals:
                return {"mean": None, "std": None, "min": None, "max": None}
            arr = np.array(vals)
            return {
                "mean": round(float(arr.mean()), 4),
                "std": round(float(arr.std()), 4),
                "min": round(float(arr.min()), 4),
                "max": round(float(arr.max()), 4),
            }

        # ML metrics
        ml_agg = {
            metric: _agg(metric, "ml")
            for metric in [
                "accuracy", "precision", "recall", "f1",
                "brier_score", "ece", "profit_factor",
            ]
        }

        # Heuristic metrics
        heuristic_agg = {
            metric: _agg(metric, "heuristic")
            for metric in ["accuracy", "precision", "recall", "f1"]
        }

        # Uplift
        uplift_vals = [f.get("ml_uplift_accuracy", 0) for f in valid_folds]
        uplift_arr = np.array(uplift_vals)

        # Flags
        worst_fold_acc = ml_agg["accuracy"]["min"]
        any_below_random = worst_fold_acc is not None and worst_fold_acc < 0.5

        return {
            "ml": ml_agg,
            "heuristic": heuristic_agg,
            "ml_uplift_accuracy": {
                "mean": round(float(uplift_arr.mean()), 4),
                "std": round(float(uplift_arr.std()), 4),
                "min": round(float(uplift_arr.min()), 4),
                "max": round(float(uplift_arr.max()), 4),
            },
            "worst_fold_accuracy": worst_fold_acc,
            "any_fold_below_random": any_below_random,
            "verdict": self._verdict(ml_agg, heuristic_agg, any_below_random),
        }

    @staticmethod
    def _verdict(
        ml_agg: dict, heuristic_agg: dict, any_below_random: bool
    ) -> str:
        """Generate a human-readable verdict on ML readiness."""
        ml_acc = ml_agg.get("accuracy", {}).get("mean")
        h_acc = heuristic_agg.get("accuracy", {}).get("mean")

        if ml_acc is None:
            return "INCONCLUSIVE: No valid ML metrics to evaluate."

        if any_below_random:
            return (
                "FAIL: At least one fold has accuracy below 50% (worse than "
                "random). ML model is not ready for live deployment. "
                "Investigate feature leakage or insufficient data."
            )

        if h_acc is not None and ml_acc <= h_acc:
            return (
                f"MARGINAL: ML accuracy ({ml_acc:.1%}) does not exceed "
                f"heuristic baseline ({h_acc:.1%}). The heuristic is "
                f"sufficient for now. Collect more data before switching to ML."
            )

        if ml_acc < 0.55:
            return (
                f"WEAK: ML accuracy ({ml_acc:.1%}) is above random but "
                f"below the 55% minimum for confident live deployment. "
                f"Continue collecting data."
            )

        return (
            f"PASS: ML accuracy ({ml_acc:.1%}) exceeds heuristic baseline"
            + (f" ({h_acc:.1%})" if h_acc else "")
            + " across walk-forward folds. Model is a candidate for live "
            "deployment with continued monitoring."
        )

    def _build_equity_curve(
        self, all_picks: list[dict], valid_folds: list[dict]
    ) -> list[dict]:
        """
        Build cumulative equity curve from OOS test picks only.
        Each point is a pick that was in an OOS test window.
        """
        # Determine which pick indices were in test windows
        curve = []
        cumulative_pnl = 0.0
        train_end = self.min_train
        n = len(all_picks)

        for fold in valid_folds:
            fold_num = fold["fold"]
            test_start = self.min_train + fold_num * self.test_window + self.gap
            test_end = test_start + fold.get("test_size", self.test_window)

            for i in range(test_start, min(test_end, n)):
                pick = all_picks[i]
                pnl_raw = float(pick.get("pnl_pct", 0) or 0)
                pnl = pnl_raw - TRANSACTION_COST_PCT  # Cost-adjusted
                cumulative_pnl += pnl
                curve.append({
                    "index": i,
                    "fold": fold_num,
                    "strategy": pick.get("strategy", ""),
                    "symbol": pick.get("symbol", ""),
                    "pnl_pct": round(pnl, 6),
                    "pnl_pct_raw": round(pnl_raw, 6),
                    "cumulative_pnl_pct": round(cumulative_pnl, 6),
                    "status": pick.get("status", ""),
                })

        return curve

    # ------------------------------------------------------------------
    # Report formatting
    # ------------------------------------------------------------------

    def report(self, results: dict) -> str:
        """Generate a human-readable report from walk-forward results."""
        lines = []
        lines.append("=" * 70)
        lines.append("  WALK-FORWARD OUT-OF-SAMPLE VALIDATION REPORT")
        lines.append("=" * 70)
        lines.append("")

        status = results.get("status")
        if status in ("insufficient_data", "no_data"):
            lines.append(f"  STATUS: {results.get('message', 'No data')}")
            lines.append("")
            return "\n".join(lines)

        lines.append(f"  Generated: {results.get('generated_at', 'N/A')}")
        lines.append(f"  Model: {results.get('model_type', 'N/A')}")
        lines.append(f"  Total picks: {results.get('total_picks', 0)}")
        lines.append(
            f"  Parameters: min_train={results['parameters']['min_train']}, "
            f"test_window={results['parameters']['test_window']}, "
            f"gap={results['parameters']['gap']}"
        )
        lines.append(
            f"  Folds: {results.get('valid_folds', 0)} valid / "
            f"{results.get('total_folds', 0)} total"
        )
        lines.append("")

        # Per-fold table
        lines.append("-" * 70)
        lines.append("  PER-FOLD RESULTS")
        lines.append("-" * 70)
        lines.append(
            f"  {'Fold':>4}  {'Train':>5}  {'Test':>4}  "
            f"{'ML Acc':>6}  {'H Acc':>6}  {'Uplift':>7}  "
            f"{'Brier':>5}  {'PF':>6}  {'PnL%':>7}"
        )
        lines.append("  " + "-" * 64)

        for f in results.get("folds", []):
            if f.get("status") != "ok":
                lines.append(
                    f"  {f['fold']:>4}  [SKIPPED: {f.get('reason', 'unknown')}]"
                )
                continue

            ml = f["ml"]
            h = f["heuristic"]
            pf_str = (
                f"{ml['profit_factor']:>6.2f}"
                if ml["profit_factor"] != "inf"
                else "   inf"
            )
            lines.append(
                f"  {f['fold']:>4}  {f['train_size']:>5}  {f['test_size']:>4}  "
                f"{ml['accuracy']:>6.1%}  {h['accuracy']:>6.1%}  "
                f"{f['ml_uplift_accuracy']:>+7.1%}  "
                f"{ml['brier_score']:>5.3f}  {pf_str}  "
                f"{f['test_pnl_sum']:>+7.2%}"
            )

        lines.append("")

        # Aggregate
        agg = results.get("aggregate", {})
        if agg.get("status") == "no_valid_folds":
            lines.append("  No valid folds to aggregate.")
        else:
            lines.append("-" * 70)
            lines.append("  AGGREGATE METRICS")
            lines.append("-" * 70)

            ml_agg = agg.get("ml", {})
            h_agg = agg.get("heuristic", {})

            def _fmt(d: dict) -> str:
                if d.get("mean") is None:
                    return "N/A"
                return f"{d['mean']:.4f} +/- {d['std']:.4f} [{d['min']:.4f}, {d['max']:.4f}]"

            lines.append(f"  ML Accuracy:     {_fmt(ml_agg.get('accuracy', {}))}")
            lines.append(f"  ML Precision:    {_fmt(ml_agg.get('precision', {}))}")
            lines.append(f"  ML Recall:       {_fmt(ml_agg.get('recall', {}))}")
            lines.append(f"  ML F1:           {_fmt(ml_agg.get('f1', {}))}")
            lines.append(f"  ML Brier Score:  {_fmt(ml_agg.get('brier_score', {}))}")
            lines.append(f"  ML ECE:          {_fmt(ml_agg.get('ece', {}))}")
            lines.append(f"  ML Profit Factor:{_fmt(ml_agg.get('profit_factor', {}))}")
            lines.append("")
            lines.append(f"  Heuristic Acc:   {_fmt(h_agg.get('accuracy', {}))}")
            lines.append(f"  Heuristic F1:    {_fmt(h_agg.get('f1', {}))}")
            lines.append("")
            lines.append(f"  ML Uplift:       {_fmt(agg.get('ml_uplift_accuracy', {}))}")
            lines.append(
                f"  Worst fold acc:  "
                f"{agg.get('worst_fold_accuracy', 'N/A')}"
            )
            lines.append(
                f"  Any fold < 50%:  "
                f"{'YES (WARNING)' if agg.get('any_fold_below_random') else 'No'}"
            )

            lines.append("")
            lines.append("-" * 70)
            lines.append("  VERDICT")
            lines.append("-" * 70)
            lines.append(f"  {agg.get('verdict', 'N/A')}")

        # Equity curve summary
        curve = results.get("equity_curve", [])
        if curve:
            final_pnl = curve[-1]["cumulative_pnl_pct"]
            lines.append("")
            lines.append("-" * 70)
            lines.append("  OOS EQUITY CURVE SUMMARY")
            lines.append("-" * 70)
            lines.append(f"  Total OOS picks: {len(curve)}")
            lines.append(f"  Cumulative OOS PnL: {final_pnl:+.4%}")
            wins = sum(1 for c in curve if c["pnl_pct"] > 0)
            losses = sum(1 for c in curve if c["pnl_pct"] <= 0)
            lines.append(f"  OOS Win/Loss: {wins}/{losses}")

        lines.append("")
        lines.append("=" * 70)
        return "\n".join(lines)

    def save_report(self, results: dict, path: Optional[str] = None) -> str:
        """Save full results as JSON. Returns the path written to."""
        fpath = Path(path) if path else self.REPORT_PATH
        fpath.parent.mkdir(parents=True, exist_ok=True)
        with open(fpath, "w") as f:
            json.dump(results, f, indent=2, default=str)
        return str(fpath)


# ===========================================================================
# Strategy-Level Walk-Forward Validator
# ===========================================================================
# Validates per-strategy performance claims by splitting closed picks into
# rolling train/test windows. A strategy is only "validated" if its OOS
# (test) win rate matches in-sample (train) within acceptable bounds.
# ===========================================================================


class StrategyWalkForwardValidator:
    """
    Per-strategy rolling walk-forward validator.

    Unlike the ML-focused WalkForwardValidator above (which validates
    the ML ranker model), this class validates individual *strategy*
    performance claims to detect overfitting at the strategy level.

    Splits each strategy's closed picks into rolling train/test windows
    and checks whether out-of-sample win rates degrade beyond acceptable
    limits.
    """

    RESULTS_PATH = DATA_DIR / "walk_forward_results.json"

    def __init__(
        self,
        train_window: int = 30,
        test_window: int = 15,
        step_size: int = 10,
        min_folds: int = 3,
        max_degradation: float = 0.15,
    ):
        self.train_window = train_window
        self.test_window = test_window
        self.step_size = step_size
        self.min_folds = min_folds
        self.max_degradation = max_degradation

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def validate_strategy(self, strategy_name: str, picks: list[dict]) -> dict:
        """
        Run walk-forward validation on a single strategy's closed picks.

        Args:
            strategy_name: Name of the strategy being validated.
            picks: List of closed pick dicts. Each must have at minimum:
                   - 'entry_date' or 'exit_date' or 'timestamp' (for sorting)
                   - 'status' ('WON' or 'LOST')
                   - 'pnl_pct' (optional, for PnL-based metrics)

        Returns:
            dict with validation results including per-fold breakdown.
        """
        sorted_picks = self._sort_picks(picks)
        n = len(sorted_picks)

        total_needed = self.train_window + self.test_window
        if n < total_needed:
            return self._insufficient_data_result(
                strategy_name, n, reason="too_few_trades"
            )

        # Build rolling folds
        folds = []
        start = 0
        while start + total_needed <= n:
            train_start = start
            train_end = start + self.train_window
            test_start = train_end
            test_end = test_start + self.test_window

            train_picks = sorted_picks[train_start:train_end]
            test_picks = sorted_picks[test_start:test_end]

            train_wr = self._compute_win_rate(train_picks)
            test_wr = self._compute_win_rate(test_picks)
            train_pnl = self._compute_avg_pnl(train_picks)
            test_pnl = self._compute_avg_pnl(test_picks)

            fold = {
                "fold": len(folds) + 1,
                "train_range": [train_start, train_end],
                "test_range": [test_start, test_end],
                "train_size": len(train_picks),
                "test_size": len(test_picks),
                "train_wr": round(train_wr, 4),
                "test_wr": round(test_wr, 4),
                "wr_degradation": round(train_wr - test_wr, 4),
                "train_avg_pnl": round(train_pnl, 6),
                "test_avg_pnl": round(test_pnl, 6),
            }
            folds.append(fold)
            start += self.step_size

        n_folds = len(folds)
        if n_folds < self.min_folds:
            return self._insufficient_data_result(
                strategy_name, n,
                reason="too_few_folds",
                n_folds=n_folds,
            )

        # Aggregate fold metrics
        train_wrs = [f["train_wr"] for f in folds]
        test_wrs = [f["test_wr"] for f in folds]
        degradations = [f["wr_degradation"] for f in folds]

        train_wr_avg = sum(train_wrs) / n_folds
        test_wr_avg = sum(test_wrs) / n_folds
        degradation_avg = sum(degradations) / n_folds
        worst_degradation = max(degradations)

        # Consistency: fraction of folds with acceptable degradation
        acceptable_folds = sum(
            1 for d in degradations if d < self.max_degradation
        )
        consistency = acceptable_folds / n_folds

        verdict = self._determine_verdict(
            degradation_avg, worst_degradation, consistency
        )

        return {
            "strategy": strategy_name,
            "n_picks": n,
            "n_folds": n_folds,
            "train_window": self.train_window,
            "test_window": self.test_window,
            "step_size": self.step_size,
            "train_wr_avg": round(train_wr_avg, 4),
            "test_wr_avg": round(test_wr_avg, 4),
            "degradation": round(degradation_avg, 4),
            "worst_degradation": round(worst_degradation, 4),
            "consistency": round(consistency, 4),
            "verdict": verdict,
            "folds": folds,
        }

    def validate_all_strategies(self, picks: list[dict]) -> dict:
        """
        Run walk-forward validation on all strategies found in the picks.

        Args:
            picks: List of all closed picks (mixed strategies).

        Returns:
            dict with per-strategy results, summary stats, and rankings.
        """
        from collections import defaultdict as _defaultdict

        by_strategy: dict[str, list[dict]] = _defaultdict(list)
        for p in picks:
            strat = p.get("strategy", "unknown")
            by_strategy[strat].append(p)

        results = {}
        for strat_name in sorted(by_strategy.keys()):
            results[strat_name] = self.validate_strategy(
                strat_name, by_strategy[strat_name]
            )

        # Build rankings (validated first, then by degradation)
        rankings = []
        for name, res in results.items():
            rankings.append({
                "strategy": name,
                "n_picks": res["n_picks"],
                "n_folds": res["n_folds"],
                "train_wr_avg": res.get("train_wr_avg", 0),
                "test_wr_avg": res.get("test_wr_avg", 0),
                "degradation": res.get("degradation", 0),
                "consistency": res.get("consistency", 0),
                "verdict": res["verdict"],
            })

        verdict_order = {
            "VALIDATED": 0, "MARGINAL": 1, "OVERFITTED": 2,
            "INSUFFICIENT_DATA": 3,
        }
        rankings.sort(
            key=lambda x: (verdict_order.get(x["verdict"], 9), x["degradation"])
        )

        validated_count = sum(1 for r in rankings if r["verdict"] == "VALIDATED")
        overfitted_count = sum(1 for r in rankings if r["verdict"] == "OVERFITTED")
        marginal_count = sum(1 for r in rankings if r["verdict"] == "MARGINAL")
        insufficient_count = sum(
            1 for r in rankings if r["verdict"] == "INSUFFICIENT_DATA"
        )

        return {
            "strategies": results,
            "strategy_rankings": rankings,
            "total_strategies": len(results),
            "total_picks_analyzed": len(picks),
            "validated_count": validated_count,
            "marginal_count": marginal_count,
            "overfitted_count": overfitted_count,
            "insufficient_data_count": insufficient_count,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def generate_report(self) -> dict:
        """
        Load picks from SQLite database (or JSON fallback), run validation
        on all strategies, save results to data/walk_forward_results.json.

        Returns:
            dict with all validation results.
        """
        picks = self._load_picks()

        if not picks:
            print("No closed picks found. Nothing to validate.")
            return {"error": "no_data", "strategies": {}, "total_picks_analyzed": 0}

        print(f"Loaded {len(picks)} closed picks for strategy walk-forward validation.")

        import time as _time
        start = _time.time()
        results = self.validate_all_strategies(picks)
        elapsed = _time.time() - start
        results["elapsed_seconds"] = round(elapsed, 2)

        # Print human-readable report
        report_text = self._format_report(results)
        print(report_text)

        # Save JSON results
        self.RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(self.RESULTS_PATH, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2, default=str)

        print(f"\nResults saved to {self.RESULTS_PATH}")
        return results

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _sort_picks(picks: list[dict]) -> list[dict]:
        """Sort picks chronologically by the best available timestamp field."""
        def _sort_key(p: dict) -> str:
            for key in ("entry_date", "exit_date", "timestamp", "created_at"):
                val = p.get(key)
                if val:
                    return str(val)
            return ""

        return sorted(picks, key=_sort_key)

    @staticmethod
    def _compute_win_rate(picks: list[dict]) -> float:
        """Compute win rate from a list of picks."""
        if not picks:
            return 0.0
        wins = sum(1 for p in picks if p.get("status") == "WON")
        return wins / len(picks)

    @staticmethod
    def _compute_avg_pnl(picks: list[dict]) -> float:
        """Compute average PnL % from a list of picks."""
        pnls = [
            p.get("pnl_pct", 0.0)
            for p in picks
            if p.get("pnl_pct") is not None
        ]
        if not pnls:
            return 0.0
        return sum(pnls) / len(pnls)

    def _determine_verdict(
        self,
        degradation_avg: float,
        worst_degradation: float,
        consistency: float,
    ) -> str:
        """
        Determine the walk-forward verdict for a strategy.

        VALIDATED:   avg degradation < max_degradation AND consistency >= 0.6
        MARGINAL:    avg degradation < 2x max_degradation AND consistency >= 0.4
        OVERFITTED:  otherwise (OOS performance collapses)
        """
        if degradation_avg < self.max_degradation and consistency >= 0.6:
            return "VALIDATED"
        if degradation_avg < self.max_degradation * 2 and consistency >= 0.4:
            return "MARGINAL"
        return "OVERFITTED"

    @staticmethod
    def _insufficient_data_result(
        strategy_name: str,
        n_picks: int,
        reason: str = "too_few_trades",
        n_folds: int = 0,
    ) -> dict:
        """Return a minimal result for strategies with insufficient data."""
        return {
            "strategy": strategy_name,
            "n_picks": n_picks,
            "n_folds": n_folds,
            "train_window": 0,
            "test_window": 0,
            "step_size": 0,
            "train_wr_avg": 0.0,
            "test_wr_avg": 0.0,
            "degradation": 0.0,
            "worst_degradation": 0.0,
            "consistency": 0.0,
            "verdict": "INSUFFICIENT_DATA",
            "reason": reason,
            "folds": [],
        }

    def _load_picks(self) -> list[dict]:
        """
        Load closed picks from SQLite database, falling back to JSON files.

        Priority:
        1. SQLiteStore.get_closed_picks() (alpha_engine/database.py)
        2. alpha_engine/data/closed_picks.json
        3. alpha_engine/data/strategy_performance.json
        """
        # Try SQLite first
        try:
            from database import SQLiteStore
            db = SQLiteStore()
            picks = db.get_closed_picks(limit=5000)
            db.close()
            if picks:
                print(f"  [source] SQLite database ({len(picks)} picks)")
                return picks
        except Exception as e:
            print(f"  [source] SQLite unavailable ({e}), trying JSON fallback...")

        # Fallback: closed_picks.json
        closed_json = DATA_DIR / "closed_picks.json"
        if closed_json.exists():
            try:
                with open(closed_json, "r", encoding="utf-8") as f:
                    picks = json.load(f)
                if picks:
                    print(f"  [source] closed_picks.json ({len(picks)} picks)")
                    return picks
            except (json.JSONDecodeError, OSError) as e:
                print(f"  Failed to load closed_picks.json: {e}")

        # Fallback: strategy_performance.json
        perf_json = DATA_DIR / "strategy_performance.json"
        if perf_json.exists():
            try:
                with open(perf_json, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, list) and data:
                    print(
                        f"  [source] strategy_performance.json ({len(data)} picks)"
                    )
                    return data
            except (json.JSONDecodeError, OSError) as e:
                print(f"  Failed to load strategy_performance.json: {e}")

        return []

    def _format_report(self, results: dict) -> str:
        """Generate human-readable strategy walk-forward validation report."""
        lines = []
        lines.append("=" * 72)
        lines.append("WALK-FORWARD OUT-OF-SAMPLE VALIDATION (STRATEGY-LEVEL)")
        lines.append("=" * 72)
        lines.append(
            f"Parameters: train={self.train_window} | test={self.test_window} | "
            f"step={self.step_size} | min_folds={self.min_folds} | "
            f"max_degradation={self.max_degradation:.0%}"
        )
        lines.append(
            f"Total strategies analyzed: {results.get('total_strategies', 0)}"
        )
        lines.append(
            f"Total picks analyzed:      {results.get('total_picks_analyzed', 0)}"
        )
        lines.append(
            f"Validated (OOS confirmed):  {results.get('validated_count', 0)}"
        )
        lines.append(
            f"Marginal (borderline):      {results.get('marginal_count', 0)}"
        )
        lines.append(
            f"Overfitted (OOS collapse):  {results.get('overfitted_count', 0)}"
        )
        lines.append(
            f"Insufficient data:          {results.get('insufficient_data_count', 0)}"
        )
        lines.append("")

        # Rankings table
        rankings = results.get("strategy_rankings", [])
        if rankings:
            lines.append("-" * 72)
            lines.append("STRATEGY RANKINGS (by walk-forward verdict)")
            lines.append("-" * 72)
            header = (
                f"{'Rank':<5} {'Strategy':<32} {'Picks':<6} {'Folds':<6} "
                f"{'Train':<7} {'Test':<7} {'Degrad':<7} {'Verdict'}"
            )
            lines.append(header)
            lines.append("-" * 90)

            for i, r in enumerate(rankings, 1):
                train_str = (
                    f"{r['train_wr_avg'] * 100:.1f}%"
                    if r["train_wr_avg"]
                    else "N/A"
                )
                test_str = (
                    f"{r['test_wr_avg'] * 100:.1f}%"
                    if r["test_wr_avg"]
                    else "N/A"
                )
                degrad_str = (
                    f"{r['degradation'] * 100:+.1f}%"
                    if r["n_folds"] > 0
                    else "N/A"
                )
                lines.append(
                    f"{i:<5} {r['strategy']:<32} {r['n_picks']:<6} "
                    f"{r['n_folds']:<6} {train_str:<7} {test_str:<7} "
                    f"{degrad_str:<7} {r['verdict']}"
                )
            lines.append("")

        # Detailed fold breakdown for non-insufficient strategies
        strategies = results.get("strategies", {})
        detailed = {
            k: v
            for k, v in strategies.items()
            if v.get("verdict") != "INSUFFICIENT_DATA" and v.get("folds")
        }
        if detailed:
            lines.append("=" * 72)
            lines.append("DETAILED FOLD BREAKDOWN")
            lines.append("=" * 72)
            for name in sorted(detailed.keys()):
                res = detailed[name]
                lines.append("")
                lines.append(f"--- {name} ({res['verdict']}) ---")
                lines.append(
                    f"  Picks: {res['n_picks']} | Folds: {res['n_folds']} | "
                    f"Consistency: {res['consistency'] * 100:.0f}%"
                )
                lines.append(
                    f"  {'Fold':<5} {'Train WR':<10} {'Test WR':<10} "
                    f"{'Degradation':<12}"
                )
                for fold in res["folds"]:
                    lines.append(
                        f"  {fold['fold']:<5} "
                        f"{fold['train_wr'] * 100:>6.1f}%   "
                        f"{fold['test_wr'] * 100:>6.1f}%   "
                        f"{fold['wr_degradation'] * 100:>+7.1f}%"
                    )

        lines.append("")
        lines.append("=" * 72)
        lines.append("END OF WALK-FORWARD REPORT")
        lines.append("=" * 72)

        return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(
        description="Walk-forward OOS validation for Alpha Engine"
    )
    parser.add_argument(
        "--mode", choices=["ml", "strategy", "both"], default="both",
        help="Validation mode: 'ml' (ML ranker), 'strategy' (per-strategy WR), or 'both' (default: both)",
    )
    parser.add_argument(
        "--min-train", type=int, default=50,
        help="ML mode: minimum training samples per fold (default: 50)",
    )
    parser.add_argument(
        "--test-window", type=int, default=20,
        help="ML mode: picks per test window (default: 20)",
    )
    parser.add_argument(
        "--gap", type=int, default=5,
        help="ML mode: gap picks between train and test (default: 5)",
    )
    parser.add_argument(
        "--train-window", type=int, default=30,
        help="Strategy mode: training window size (default: 30)",
    )
    parser.add_argument(
        "--strat-test-window", type=int, default=15,
        help="Strategy mode: test window size (default: 15)",
    )
    parser.add_argument(
        "--step-size", type=int, default=10,
        help="Strategy mode: step size between folds (default: 10)",
    )
    parser.add_argument(
        "--max-degradation", type=float, default=0.15,
        help="Strategy mode: max allowed WR degradation (default: 0.15 = 15%%)",
    )
    parser.add_argument(
        "--data", type=str, default=None,
        help="Path to closed_picks.json (default: alpha_engine/data/closed_picks.json)",
    )
    parser.add_argument(
        "--save", action="store_true", default=True,
        help="Save JSON reports to alpha_engine/data/ (default: True)",
    )
    args = parser.parse_args()

    run_ml = args.mode in ("ml", "both")
    run_strategy = args.mode in ("strategy", "both")

    # --- ML Walk-Forward ---
    if run_ml:
        print("")
        print("=" * 72)
        print("  PHASE 1: ML Ranker Walk-Forward Validation")
        print("=" * 72)
        ml_validator = WalkForwardValidator(
            min_train=args.min_train,
            test_window=args.test_window,
            gap=args.gap,
        )
        data_path = Path(args.data) if args.data else None
        ml_results = ml_validator.run_from_file(data_path)
        print(ml_validator.report(ml_results))

        if args.save:
            saved = ml_validator.save_report(ml_results)
            print(f"\n  ML report saved to: {saved}")

    # --- Strategy-Level Walk-Forward ---
    if run_strategy:
        print("")
        print("=" * 72)
        print("  PHASE 2: Strategy-Level Walk-Forward Validation")
        print("=" * 72)
        strat_validator = StrategyWalkForwardValidator(
            train_window=args.train_window,
            test_window=args.strat_test_window,
            step_size=args.step_size,
            max_degradation=args.max_degradation,
        )
        strat_results = strat_validator.generate_report()

        # Summary for CI
        total = strat_results.get("total_strategies", 0)
        validated = strat_results.get("validated_count", 0)
        overfitted = strat_results.get("overfitted_count", 0)
        if total > 0:
            print(
                f"\n  Strategy validation: {validated}/{total} validated, "
                f"{overfitted}/{total} overfitted"
            )


if __name__ == "__main__":
    main()
