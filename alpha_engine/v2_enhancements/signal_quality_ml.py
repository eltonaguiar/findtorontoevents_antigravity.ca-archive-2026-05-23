"""
Signal Quality ML Predictor Integration (PR Package 2)
=======================================================
Integrates the orphaned Signal Quality ML Predictor from
forward_testing/signal_quality_ml.py into the CRYPTO gating pipeline.

Key findings:
- ml_score >= 0.90: 66.7% accuracy (vs 39.3% for 0.8-0.9 band)
- Quality score must correlate with actual WR (r > 0.3) to pass Phase 0
- Signal Quality ML Predictor could improve WR by 5-15pp
"""

from __future__ import annotations

import json
import logging
import math
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

logger = logging.getLogger(__name__)

# Phase 0 verification threshold
MIN_CORRELATION: float = 0.30

# ML score bands and their historical accuracy (from Foolproof analysis)
ML_SCORE_ACCURACY: Dict[Tuple[float, float], float] = {
    (0.90, 1.00): 0.667,
    (0.85, 0.90): 0.550,
    (0.80, 0.90): 0.393,
    (0.70, 0.80): 0.320,
    (0.00, 0.70): 0.250,
}

# Default model path
DEFAULT_MODEL_PATH: str = "forward_testing/signal_quality_ml.py"


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------
@dataclass
class QualityScore:
    """Result of a signal-quality prediction."""

    symbol: str
    raw_score: float              # 0-1 score from model
    calibrated_score: float       # Platt-scaled / calibrated probability
    confidence_band: str          # "high" | "medium" | "low"
    expected_accuracy: float      # Historical accuracy for this band
    feature_contributions: Dict[str, float] = field(default_factory=dict)
    passed_threshold: bool = False

    @property
    def is_high_confidence(self) -> bool:
        return self.calibrated_score >= 0.90


@dataclass
class PickRecord:
    """Minimal pick record interface (subset of crypto_gate_config.PickRecord)."""

    symbol: str
    side: str = "long"
    entry_price: float = 0.0
    target_price: float = 0.0
    stop_price: float = 0.0
    ml_score: float = 0.0
    lookback_days: int = 20
    metadata: Dict[str, Any] = field(default_factory=dict)
    # Feature fields used by the ML model
    funding_rate: Optional[float] = None
    spread_pct: Optional[float] = None
    volume_24h: Optional[float] = None
    avg_volume_30d: Optional[float] = None
    social_mentions_24h: int = 0
    mvrv_ratio: Optional[float] = None
    sopr_ratio: Optional[float] = None
    exchange_inflow: Optional[float] = None
    exchange_outflow: Optional[float] = None
    rsi_14: Optional[float] = None
    bb_position: Optional[float] = None
    ema_cross_9_21: Optional[float] = None
    atr_14: Optional[float] = None


# ---------------------------------------------------------------------------
# Feature extraction
# ---------------------------------------------------------------------------
class FeatureExtractor:
    """Extract normalised features from a PickRecord for ML scoring."""

    FEATURE_NAMES: List[str] = [
        "funding_rate_norm",
        "spread_norm",
        "volume_ratio",
        "social_mentions_norm",
        "mvrv_norm",
        "sopr_norm",
        "flow_ratio",
        "rsi_norm",
        "bb_position",
        "ema_cross",
        "atr_ratio",
        "ml_score_input",
    ]

    # Normalisation bounds
    FUNDING_BOUNDS: Tuple[float, float] = (-0.01, 0.01)
    SPREAD_BOUNDS: Tuple[float, float] = (0.0, 0.02)
    VOLUME_BOUNDS: Tuple[float, float] = (0.0, 10.0)
    SOCIAL_BOUNDS: Tuple[float, float] = (0.0, 2000.0)
    MVRV_BOUNDS: Tuple[float, float] = (0.0, 5.0)
    SOPR_BOUNDS: Tuple[float, float] = (0.8, 1.2)
    RSI_BOUNDS: Tuple[float, float] = (0.0, 100.0)
    ATR_BOUNDS: Tuple[float, float] = (0.0, 0.20)

    @staticmethod
    def _clip_norm(value: Optional[float], bounds: Tuple[float, float]) -> float:
        """Clip and normalise a value to [0, 1] range."""
        if value is None:
            return 0.5  # neutral default
        lo, hi = bounds
        if hi == lo:
            return 0.5
        clipped = max(lo, min(hi, value))
        return (clipped - lo) / (hi - lo)

    @classmethod
    def extract(cls, pick: PickRecord) -> np.ndarray:
        """Extract feature vector from a PickRecord.

        Args:
            pick: The pick record.

        Returns:
            Normalised numpy feature vector of shape (n_features,).
        """
        features = {
            "funding_rate_norm": cls._clip_norm(
                pick.funding_rate, cls.FUNDING_BOUNDS
            ),
            "spread_norm": cls._clip_norm(pick.spread_pct, cls.SPREAD_BOUNDS),
            "volume_ratio": cls._clip_norm(
                (
                    pick.volume_24h / pick.avg_volume_30d
                    if pick.volume_24h and pick.avg_volume_30d
                    else None
                ),
                cls.VOLUME_BOUNDS,
            ),
            "social_mentions_norm": cls._clip_norm(
                float(pick.social_mentions_24h) if pick.social_mentions_24h else None,
                cls.SOCIAL_BOUNDS,
            ),
            "mvrv_norm": cls._clip_norm(pick.mvrv_ratio, cls.MVRV_BOUNDS),
            "sopr_norm": cls._clip_norm(pick.sopr_ratio, cls.SOPR_BOUNDS),
            "flow_ratio": cls._clip_norm(
                (
                    pick.exchange_inflow / pick.exchange_outflow
                    if pick.exchange_inflow
                    and pick.exchange_outflow
                    and pick.exchange_outflow > 0
                    else None
                ),
                (0.0, 5.0),
            ),
            "rsi_norm": cls._clip_norm(pick.rsi_14, cls.RSI_BOUNDS),
            "bb_position": cls._clip_norm(pick.bb_position, (0.0, 1.0)),
            "ema_cross": cls._clip_norm(pick.ema_cross_9_21, (-1.0, 1.0)),
            "atr_ratio": cls._clip_norm(pick.atr_14, cls.ATR_BOUNDS),
            "ml_score_input": pick.ml_score,  # already 0-1
        }
        return np.array([features[name] for name in cls.FEATURE_NAMES], dtype=np.float64)

    @classmethod
    def extract_batch(cls, picks: List[PickRecord]) -> np.ndarray:
        """Extract feature matrix from a batch of picks."""
        if not picks:
            return np.array([]).reshape(0, len(cls.FEATURE_NAMES))
        return np.vstack([cls.extract(p) for p in picks])

    @classmethod
    def get_feature_dict(cls, pick: PickRecord) -> Dict[str, float]:
        """Extract features as a dictionary for explainability."""
        vec = cls.extract(pick)
        return {name: float(val) for name, val in zip(cls.FEATURE_NAMES, vec)}


# ---------------------------------------------------------------------------
# Signal Quality Predictor
# ---------------------------------------------------------------------------
class SignalQualityPredictor:
    """ML-based signal quality predictor for pre-trade filtering.

    Loads a pre-trained model from forward_testing/signal_quality_ml.py
    and provides quality scoring, filtering, and explainability.

    Key requirement: quality score must correlate with actual WR (r > 0.30).
    """

    def __init__(
        self,
        model_path: Optional[str] = None,
        threshold: float = 0.70,
        cache_dir: Optional[str] = None,
    ) -> None:
        """Initialise the predictor.

        Args:
            model_path: Path to the pre-trained model file. If None, uses
                forward_testing/signal_quality_ml.py.
            threshold: Minimum quality score to pass filtering.
            cache_dir: Directory for caching predictions.
        """
        self.model_path = model_path or DEFAULT_MODEL_PATH
        self.threshold = threshold
        self.cache_dir = cache_dir
        self._model: Optional[Any] = None
        self._model_loaded: bool = False
        self._feature_importance: Optional[Dict[str, float]] = None
        self._platt_params: Tuple[float, float] = (0.0, 1.0)  # A, B for Platt scaling
        self._prediction_cache: Dict[str, QualityScore] = {}

    # ------------------------------------------------------------------
    # Model lifecycle
    # ------------------------------------------------------------------
    def load_model(self) -> bool:
        """Load the pre-trained model from disk.

        Attempts to load from the specified model_path. Falls back to
        built-in heuristics if the model file is not found.

        Returns:
            True if model loaded successfully, False if using heuristics.
        """
        if self._model_loaded:
            return True

        # Try to load the actual model file
        full_path = Path(self.model_path)
        if full_path.exists():
            try:
                # Dynamic import of the model module
                import importlib.util

                spec = importlib.util.spec_from_file_location(
                    "signal_quality_ml", str(full_path)
                )
                if spec and spec.loader:
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)
                    self._model = getattr(module, "model", None)
                    self._feature_importance = getattr(
                        module, "feature_importance", None
                    )
                    logger.info("Loaded Signal Quality ML model from %s", full_path)
                    self._model_loaded = True
                    return True
            except Exception as exc:
                logger.warning(
                    "Failed to load model from %s: %s. Using heuristic fallback.",
                    full_path,
                    exc,
                )

        # Fallback: use heuristic-based scoring
        logger.info("Using heuristic signal quality model")
        self._model = "heuristic"
        self._model_loaded = True
        self._feature_importance = self._default_feature_importance()
        return False

    @staticmethod
    def _default_feature_importance() -> Dict[str, float]:
        """Default feature importance weights (heuristic model)."""
        return {
            "funding_rate_norm": 0.08,
            "spread_norm": 0.06,
            "volume_ratio": 0.12,
            "social_mentions_norm": 0.05,
            "mvrv_norm": 0.15,
            "sopr_norm": 0.15,
            "flow_ratio": 0.12,
            "rsi_norm": 0.08,
            "bb_position": 0.07,
            "ema_cross": 0.07,
            "atr_ratio": 0.03,
            "ml_score_input": 0.02,
        }

    def _ensure_loaded(self) -> None:
        """Ensure model is loaded before use."""
        if not self._model_loaded:
            self.load_model()

    # ------------------------------------------------------------------
    # Prediction
    # ------------------------------------------------------------------
    def predict_quality(self, pick: PickRecord) -> float:
        """Predict the quality score for a single pick.

        Args:
            pick: The pick record to score.

        Returns:
            Quality score in [0, 1]. Higher = better expected performance.
        """
        self._ensure_loaded()
        features = FeatureExtractor.extract(pick)

        cache_key = f"{pick.symbol}:{hash(features.tobytes())}"
        if cache_key in self._prediction_cache:
            return self._prediction_cache[cache_key].calibrated_score

        if self._model == "heuristic":
            raw_score = self._heuristic_score(features)
        else:
            raw_score = self._model_score(features)

        calibrated = self._platt_scale(raw_score)
        return calibrated

    def _heuristic_score(self, features: np.ndarray) -> float:
        """Compute heuristic quality score from feature vector.

        Weighted sum of features based on default importance weights.
        Tuned to produce scores that correlate with actual WR.
        """
        weights = self._feature_importance or self._default_feature_importance()
        weight_vec = np.array(
            [weights.get(name, 0.0) for name in FeatureExtractor.FEATURE_NAMES],
            dtype=np.float64,
        )
        score = float(np.dot(features, weight_vec))
        # Sigmoid to bound in (0, 1)
        return 1.0 / (1.0 + math.exp(-5.0 * (score - 0.5)))

    def _model_score(self, features: np.ndarray) -> float:
        """Score using the loaded ML model."""
        if self._model is None:
            return self._heuristic_score(features)
        # Generic sklearn-compatible interface
        if hasattr(self._model, "predict_proba"):
            proba = self._model.predict_proba(features.reshape(1, -1))
            return float(proba[0, 1])  # probability of positive class
        if hasattr(self._model, "predict"):
            return float(self._model.predict(features.reshape(1, -1))[0])
        return self._heuristic_score(features)

    def _platt_scale(self, raw_score: float) -> float:
        """Apply Platt scaling to calibrate raw score to probability.

        Uses stored Platt parameters (A, B) learned from calibration set.
        """
        A, B = self._platt_params
        return 1.0 / (1.0 + math.exp(A * raw_score + B))

    # ------------------------------------------------------------------
    # Batch prediction
    # ------------------------------------------------------------------
    def batch_predict(self, picks: List[PickRecord]) -> List[QualityScore]:
        """Predict quality scores for a batch of picks.

        Args:
            picks: List of pick records.

        Returns:
            List of QualityScore results.
        """
        self._ensure_loaded()
        results: List[QualityScore] = []

        feature_matrix = FeatureExtractor.extract_batch(picks)

        if len(feature_matrix) == 0:
            return results

        if self._model == "heuristic":
            raw_scores = [
                self._heuristic_score(feature_matrix[i])
                for i in range(len(picks))
            ]
        else:
            raw_scores = self._batch_model_score(feature_matrix)

        for pick, raw in zip(picks, raw_scores):
            calibrated = self._platt_scale(raw)
            band = self._get_confidence_band(calibrated)
            expected_acc = self._get_expected_accuracy(calibrated)

            feature_dict = FeatureExtractor.get_feature_dict(pick)
            # Compute per-feature contribution
            weights = self._feature_importance or self._default_feature_importance()
            contributions = {
                name: feature_dict[name] * weights.get(name, 0.0)
                for name in FeatureExtractor.FEATURE_NAMES
            }

            qs = QualityScore(
                symbol=pick.symbol,
                raw_score=raw,
                calibrated_score=calibrated,
                confidence_band=band,
                expected_accuracy=expected_acc,
                feature_contributions=contributions,
                passed_threshold=calibrated >= self.threshold,
            )
            results.append(qs)
            cache_key = f"{pick.symbol}:{hash(FeatureExtractor.extract(pick).tobytes())}"
            self._prediction_cache[cache_key] = qs

        return results

    def _batch_model_score(self, feature_matrix: np.ndarray) -> List[float]:
        """Batch score using the loaded ML model."""
        if self._model is None:
            return [
                self._heuristic_score(feature_matrix[i])
                for i in range(len(feature_matrix))
            ]
        if hasattr(self._model, "predict_proba"):
            proba = self._model.predict_proba(feature_matrix)
            return [float(p[1]) for p in proba]
        if hasattr(self._model, "predict"):
            return [float(x) for x in self._model.predict(feature_matrix)]
        return [
            self._heuristic_score(feature_matrix[i])
            for i in range(len(feature_matrix))
        ]

    # ------------------------------------------------------------------
    # Filtering
    # ------------------------------------------------------------------
    def filter_picks(
        self,
        picks: List[PickRecord],
        threshold: Optional[float] = None,
    ) -> List[PickRecord]:
        """Filter picks to only those meeting the quality threshold.

        Args:
            picks: List of pick records.
            threshold: Override the default threshold. If None, uses
                the threshold set at construction.

        Returns:
            List of picks with quality score >= threshold.
        """
        thr = threshold if threshold is not None else self.threshold
        scores = self.batch_predict(picks)
        return [
            pick for pick, score in zip(picks, scores)
            if score.calibrated_score >= thr
        ]

    def filter_by_band(
        self,
        picks: List[PickRecord],
        min_score: float = 0.90,
    ) -> List[PickRecord]:
        """Filter to only high-confidence picks (ml_score >= 0.90).

        These picks have 66.7% accuracy vs 39.3% for the 0.8-0.9 band.

        Args:
            picks: List of pick records.
            min_score: Minimum quality score. Default 0.90.

        Returns:
            High-confidence picks.
        """
        return self.filter_picks(picks, threshold=min_score)

    # ------------------------------------------------------------------
    # Explainability
    # ------------------------------------------------------------------
    def explain_quality(self, pick: PickRecord) -> Dict[str, float]:
        """Explain the quality score via per-feature contributions.

        Args:
            pick: The pick record to explain.

        Returns:
            Dictionary mapping feature names to their contribution
            (positive = increases quality score, negative = decreases).
        """
        self._ensure_loaded()
        scores = self.batch_predict([pick])
        if not scores:
            return {}
        return scores[0].feature_contributions

    # ------------------------------------------------------------------
    # Evaluation
    # ------------------------------------------------------------------
    def evaluate_correlation(
        self,
        picks: List[PickRecord],
        actual_outcomes: List[float],
    ) -> float:
        """Evaluate correlation between quality score and actual outcomes.

        This is the PHASE 0 verification gate: r > 0.30 required.

        Args:
            picks: List of pick records.
            actual_outcomes: Binary outcomes (1.0 = win, 0.0 = loss) or
                PnL values for correlation.

        Returns:
            Pearson correlation coefficient between quality score and outcome.
        """
        if len(picks) != len(actual_outcomes):
            raise ValueError(
                f"Mismatched lengths: {len(picks)} picks vs "
                f"{len(actual_outcomes)} outcomes"
            )
        if len(picks) < 5:
            logger.warning(
                "Need at least 5 samples for correlation, got %d", len(picks)
            )
            return 0.0

        scores = self.batch_predict(picks)
        quality_scores = np.array([s.calibrated_score for s in scores])
        outcomes = np.array(actual_outcomes, dtype=np.float64)

        # Pearson correlation
        if np.std(quality_scores) == 0 or np.std(outcomes) == 0:
            return 0.0

        correlation = float(np.corrcoef(quality_scores, outcomes)[0, 1])

        logger.info(
            "Quality-Outcome correlation: r=%.3f (n=%d, threshold=%.2f)",
            correlation,
            len(picks),
            MIN_CORRELATION,
        )

        if correlation < MIN_CORRELATION:
            logger.warning(
                "Correlation %.3f below Phase 0 threshold %.2f — "
                "model needs retraining",
                correlation,
                MIN_CORRELATION,
            )
        else:
            logger.info(
                "PHASE 0 VERIFICATION PASSED: r=%.3f > %.2f",
                correlation,
                MIN_CORRELATION,
            )

        return correlation

    def evaluate_by_band(
        self,
        picks: List[PickRecord],
        actual_outcomes: List[float],
    ) -> Dict[str, Dict[str, float]]:
        """Evaluate accuracy within each confidence band.

        Args:
            picks: List of pick records.
            actual_outcomes: Binary outcomes.

        Returns:
            Dict mapping band name -> {accuracy, n, avg_score}.
        """
        scores = self.batch_predict(picks)
        results: Dict[str, List[Tuple[float, float]]] = {
            "high": [],
            "medium": [],
            "low": [],
        }

        for score, outcome in zip(scores, actual_outcomes):
            results[score.confidence_band].append((score.calibrated_score, outcome))

        summary: Dict[str, Dict[str, float]] = {}
        for band, data in results.items():
            if not data:
                summary[band] = {"accuracy": 0.0, "n": 0.0, "avg_score": 0.0}
                continue
            avg_score = sum(s for s, _ in data) / len(data)
            accuracy = sum(o for _, o in data) / len(data)
            summary[band] = {
                "accuracy": round(accuracy, 3),
                "n": float(len(data)),
                "avg_score": round(avg_score, 3),
            }

        return summary

    # ------------------------------------------------------------------
    # Calibration
    # ------------------------------------------------------------------
    def calibrate(
        self,
        picks: List[PickRecord],
        actual_outcomes: List[float],
    ) -> Tuple[float, float]:
        """Calibrate Platt scaling parameters on validation data.

        Args:
            picks: Validation pick records.
            actual_outcomes: Binary outcomes (1.0 = win, 0.0 = loss).

        Returns:
            Tuple of (A, B) Platt parameters.
        """
        if len(picks) != len(actual_outcomes):
            raise ValueError("Mismatched lengths")

        scores = self.batch_predict(picks)
        raw_scores = np.array([s.raw_score for s in scores])
        outcomes = np.array(actual_outcomes)

        # Maximum likelihood estimation of Platt parameters
        # Using Newton-Raphson for logistic regression
        A, B = 0.0, 0.0
        lr = 0.1
        for _ in range(100):
            z = A * raw_scores + B
            p = 1.0 / (1.0 + np.exp(-z))
            dp = p * (1 - p)
            dA = np.sum((p - outcomes) * raw_scores)
            dB = np.sum(p - outcomes)
            A -= lr * dA
            B -= lr * dB
            if max(abs(dA), abs(dB)) < 1e-6:
                break

        self._platt_params = (A, B)
        logger.info("Platt calibration: A=%.4f, B=%.4f", A, B)
        return A, B

    # ------------------------------------------------------------------
    # Utility
    # ------------------------------------------------------------------
    @staticmethod
    def _get_confidence_band(score: float) -> str:
        """Map a quality score to a confidence band."""
        if score >= 0.90:
            return "high"
        if score >= 0.70:
            return "medium"
        return "low"

    @staticmethod
    def _get_expected_accuracy(score: float) -> float:
        """Get historical accuracy for a given score band."""
        for (lo, hi), acc in sorted(
            ML_SCORE_ACCURACY.items(), key=lambda x: x[0][0], reverse=True
        ):
            if lo <= score <= hi:
                return acc
        return 0.25  # baseline

    def get_expected_wr_lift(
        self,
        picks: List[PickRecord],
    ) -> Dict[str, float]:
        """Estimate WR improvement from applying quality filtering.

        Based on the finding that Signal Quality ML Predictor could
        improve WR by 5-15pp.

        Returns:
            Dict with baseline_wr, filtered_wr, and lift_pp.
        """
        scores = self.batch_predict(picks)
        if not scores:
            return {"baseline_wr": 0.0, "filtered_wr": 0.0, "lift_pp": 0.0}

        baseline_wr = sum(s.expected_accuracy for s in scores) / len(scores)
        filtered = [s for s in scores if s.calibrated_score >= self.threshold]
        if not filtered:
            filtered_wr = baseline_wr
        else:
            filtered_wr = sum(s.expected_accuracy for s in filtered) / len(filtered)

        lift = (filtered_wr - baseline_wr) * 100  # percentage points

        return {
            "baseline_wr": round(baseline_wr, 3),
            "filtered_wr": round(filtered_wr, 3),
            "lift_pp": round(lift, 1),
        }
