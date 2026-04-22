# Feature Drift Detection & Auto-Retraining System
## Multi-Asset Model Lifecycle Management

**Date:** 2026-04-22
**Scope:** Automated drift detection, retraining triggers, model promotion
**Asset Classes:** CRYPTO, FX, EQUITIES, COMMODITIES, BONDS, ETFs

---

## Executive Summary

This system automatically detects when feature distributions shift from training baselines, triggering model retraining and A/B validation before promoting to production. Prevents model degradation across all asset classes.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                     FEATURE DRIFT DETECTION PIPELINE                         │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  Production Inference                                                        │
│       │                                                                      │
│       ▼                                                                      │
│  ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐          │
│  │ Feature Capture │───▶│ Drift Detector  │───▶│ Drift Report    │          │
│  │ (Kafka/Redis)   │    │ (KS/Wasserstein)│    │ (MLflow logged) │          │
│  └─────────────────┘    └─────────────────┘    └─────────────────┘          │
│                               │                                              │
│                               ▼ (if drift > threshold)                        │
│  ┌──────────────────────────────────────────────────────────────┐           │
│  │                     RETRAINING PIPELINE                       │           │
│  │  ┌─────────────┐   ┌─────────────┐   ┌─────────────┐          │           │
│  │  │ Fetch New   │──▶│ Train Model │──▶│ Validate    │          │           │
│  │  │ Data        │   │ (Optuna)    │   │ (Backtest)  │          │           │
│  │  └─────────────┘   └─────────────┘   └─────────────┘          │           │
│  │                                              │                │           │
│  │                              ┌───────────────┴───────────────┐  │           │
│  │                              ▼                               ▼  │           │
│  │  ┌─────────────────┐   ┌─────────────────┐                     │           │
│  │  │ Register Shadow  │   │ Deploy to       │                     │           │
│  │  │ Model (10% traffic)│   │ Staging (100%)   │                     │           │
│  │  └─────────────────┘   └─────────────────┘                     │           │
│  │           │                       │                              │           │
│  │           ▼                       ▼                              │           │
│  │  ┌──────────────────────────────────────────────┐                │           │
│  │  │         A/B VALIDATION (7-14 days)            │                │           │
│  │  │  Compare: IR, Sharpe, Win Rate, Max DD      │                │           │
│  │  └──────────────────────────────────────────────┘                │           │
│  │                         │                                        │           │
│  │            ┌────────────┴────────────┐                           │           │
│  │            ▼                         ▼                           │           │
│  │     [Better metrics]         [Worse/Same]                      │           │
│  │            │                         │                           │           │
│  │            ▼                         ▼                           │           │
│  │    Promote to Production      Rollback/Archive                     │           │
│  │    (100% traffic)            (keep shadow)                       │           │
│  └──────────────────────────────────────────────────────────────────┘           │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 1. Core Implementation

```python
# services/drift_detection/drift_detector.py
"""
Feature drift detection for multi-asset prediction system.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Callable, Any
from datetime import datetime, timedelta
from collections import deque
import numpy as np
import pandas as pd
from scipy import stats
from scipy.spatial.distance import jensenshannon
import warnings
import mlflow
from mlflow.tracking import MlflowClient
import json
import threading


@dataclass
class DriftMetrics:
    """Container for drift detection results."""
    feature_name: str
    ks_statistic: float
    ks_pvalue: float
    wasserstein_distance: float
    jensen_shannon_div: float
    mean_shift: float
    std_shift: float
    correlation_shift: Optional[float] = None
    is_drifted: bool = False
    severity: str = "none"  # none, low, medium, high, critical
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class DriftReport:
    """Complete drift report for all features."""
    asset_class: str
    model_version: str
    timestamp: datetime
    overall_drift_score: float
    drifted_features: List[DriftMetrics]
    stable_features: List[DriftMetrics]
    recommendation: str  # "continue", "monitor", "retrain", "urgent_retrain"
    should_trigger_retraining: bool


class BaseDriftDetector(ABC):
    """Abstract base class for drift detectors."""

    @abstractmethod
    def fit(self, X: pd.DataFrame, y: Optional[pd.Series] = None):
        """Fit detector on training/reference data."""
        pass

    @abstractmethod
    def detect(self, X: pd.DataFrame) -> List[DriftMetrics]:
        """Detect drift in new data."""
        pass


class KSDriftDetector(BaseDriftDetector):
    """
    Kolmogorov-Smirnov based drift detection.
    Best for: Univariate feature drift, non-parametric.
    """

    def __init__(self,
                 significance_level: float = 0.01,
                 drift_threshold: float = 0.1,
                 min_samples: int = 100):
        self.significance = significance_level
        self.drift_threshold = drift_threshold
        self.min_samples = min_samples
        self.reference_data: Optional[pd.DataFrame] = None
        self.feature_stats: Dict[str, Dict] = {}

    def fit(self, X: pd.DataFrame, y: Optional[pd.Series] = None):
        """Store reference distribution."""
        self.reference_data = X.copy()

        for col in X.columns:
            self.feature_stats[col] = {
                'mean': X[col].mean(),
                'std': X[col].std(),
                'median': X[col].median(),
                'min': X[col].min(),
                'max': X[col].max(),
                'quantiles': X[col].quantile([0.25, 0.5, 0.75]).to_dict()
            }

        # Log to MLflow
        mlflow.log_param("drift_detector", "KS")
        mlflow.log_param("drift_significance", self.significance)
        mlflow.log_param("drift_threshold", self.drift_threshold)

    def detect(self, X: pd.DataFrame) -> List[DriftMetrics]:
        """Detect drift for each feature."""
        if self.reference_data is None:
            raise ValueError("Detector not fitted. Call fit() first.")

        if len(X) < self.min_samples:
            warnings.warn(f"Sample size {len(X)} below minimum {self.min_samples}")

        results = []

        for col in X.columns:
            if col not in self.reference_data.columns:
                continue

            # KS test
            ks_stat, p_value = stats.ks_2samp(
                self.reference_data[col].dropna(),
                X[col].dropna()
            )

            # Wasserstein distance
            w_dist = stats.wasserstein_distance(
                self.reference_data[col].dropna(),
                X[col].dropna()
            )

            # Jensen-Shannon divergence
            # Bin data for histogram comparison
            ref_hist, bins = np.histogram(
                self.reference_data[col].dropna(),
                bins=50,
                density=True
            )
            curr_hist, _ = np.histogram(X[col].dropna(), bins=bins, density=True)

            # Add small epsilon to avoid log(0)
            js_div = jensenshannon(ref_hist + 1e-10, curr_hist + 1e-10)

            # Mean and std shifts
            mean_shift = X[col].mean() - self.feature_stats[col]['mean']
            std_shift = X[col].std() - self.feature_stats[col]['std']

            # Determine if drifted
            is_drifted = (p_value < self.significance) or (ks_stat > self.drift_threshold)

            # Severity classification
            if is_drifted:
                if ks_stat > 0.3 or p_value < 0.001:
                    severity = "critical"
                elif ks_stat > 0.2 or p_value < 0.01:
                    severity = "high"
                elif ks_stat > 0.1:
                    severity = "medium"
                else:
                    severity = "low"
            else:
                severity = "none"

            metrics = DriftMetrics(
                feature_name=col,
                ks_statistic=ks_stat,
                ks_pvalue=p_value,
                wasserstein_distance=w_dist,
                jensen_shannon_div=js_div,
                mean_shift=mean_shift,
                std_shift=std_shift,
                is_drifted=is_drifted,
                severity=severity,
                timestamp=datetime.now()
            )
            results.append(metrics)

            # Log to MLflow
            mlflow.log_metric(f"drift_ks_{col}", ks_stat)
            mlflow.log_metric(f"drift_pvalue_{col}", p_value)

        return results


class MultivariateDriftDetector(BaseDriftDetector):
    """
    Multivariate drift detection using PCA and domain classifier.
    Best for: Capturing correlation shifts between features.
    """

    def __init__(self,
                 n_components: float = 0.95,
                 significance_level: float = 0.01):
        self.n_components = n_components
        self.significance = significance_level
        self.reference_pca = None
        self.reference_means = None
        self.reference_cov = None
        from sklearn.decomposition import PCA
        from sklearn.ensemble import RandomForestClassifier
        self.pca = PCA(n_components=n_components)
        self.classifier = RandomForestClassifier(n_estimators=50)

    def fit(self, X: pd.DataFrame, y: Optional[pd.Series] = None):
        """Fit PCA on reference data."""
        # Fit PCA
        self.pca.fit(X)
        X_pca = self.pca.transform(X)

        self.reference_means = np.mean(X_pca, axis=0)
        self.reference_cov = np.cov(X_pca.T)

        # Train domain classifier
        # Label: 0 = reference, 1 = current (will be updated)
        self.reference_sample_size = len(X)

        mlflow.log_param("drift_detector", "Multivariate_PCA")
        mlflow.log_param("pca_components", self.pca.n_components_)

    def detect(self, X: pd.DataFrame) -> List[DriftMetrics]:
        """Detect multivariate drift."""
        # Transform current data
        X_pca = self.pca.transform(X)

        # Hotelling's T-squared test
        current_mean = np.mean(X_pca, axis=0)

        # Mahalanobis distance
        inv_cov = np.linalg.inv(self.reference_cov + np.eye(len(self.reference_cov)) * 1e-6)
        diff = current_mean - self.reference_means
        t_squared = diff.T @ inv_cov @ diff

        # Convert to F-statistic
        n = len(X)
        p = len(self.reference_means)
        f_stat = t_squared * (n - p) / (p * (n - 1))

        # Approximate p-value
        p_value = 1 - stats.f.cdf(f_stat, p, n - p)

        is_drifted = p_value < self.significance

        metrics = DriftMetrics(
            feature_name="multivariate_composite",
            ks_statistic=t_squared,
            ks_pvalue=p_value,
            wasserstein_distance=np.nan,
            jensen_shannon_div=np.nan,
            mean_shift=np.linalg.norm(diff),
            std_shift=np.nan,
            correlation_shift=np.nan,  # Could compute correlation matrix distance
            is_drifted=is_drifted,
            severity="critical" if is_drifted and p_value < 0.001 else
                    "high" if is_drifted else "none",
            timestamp=datetime.now()
        )

        return [metrics]


class AssetClassDriftMonitor:
    """
    Per-asset-class drift monitoring with auto-retraining triggers.
    """

    def __init__(self,
                 mlflow_tracking_uri: str = "http://localhost:5000",
                 drift_threshold_pct: float = 0.20,  # 20% of features drifted
                 critical_threshold_pct: float = 0.05):  # 5% critical drift
        self.mlflow_uri = mlflow_tracking_uri
        self.drift_threshold = drift_threshold_pct
        self.critical_threshold = critical_threshold_pct

        # Per-asset-class detectors
        self.detectors: Dict[str, KSDriftDetector] = {}
        self.baselines: Dict[str, pd.DataFrame] = {}
        self.lock = threading.Lock()

        # Alert callbacks
        self.alert_handlers: List[Callable] = []

    def register_alert_handler(self, handler: Callable[[DriftReport], None]):
        """Register callback for drift alerts."""
        self.alert_handlers.append(handler)

    def fit_baseline(self,
                     asset_class: str,
                     X: pd.DataFrame,
                     model_version: str):
        """Fit baseline for an asset class."""
        detector = KSDriftDetector()
        detector.fit(X)

        with self.lock:
            self.detectors[asset_class] = detector
            self.baselines[asset_class] = X.copy()

        # Log baseline stats to MLflow
        mlflow.set_tracking_uri(self.mlflow_uri)
        with mlflow.start_run(run_name=f"baseline_{asset_class}_{model_version}"):
            mlflow.log_param("asset_class", asset_class)
            mlflow.log_param("model_version", model_version)
            mlflow.log_param("baseline_samples", len(X))
            mlflow.log_param("n_features", len(X.columns))

            for col in X.columns:
                mlflow.log_metric(f"baseline_mean_{col}", X[col].mean())
                mlflow.log_metric(f"baseline_std_{col}", X[col].std())

    def check_drift(self,
                   asset_class: str,
                   X_current: pd.DataFrame,
                   model_version: str) -> DriftReport:
        """Check for drift and generate report."""
        if asset_class not in self.detectors:
            raise ValueError(f"No baseline for asset class: {asset_class}")

        detector = self.detectors[asset_class]
        metrics = detector.detect(X_current)

        # Calculate overall drift score
        n_features = len(metrics)
        drifted = [m for m in metrics if m.is_drifted]
        critical = [m for m in metrics if m.severity == "critical"]

        drift_pct = len(drifted) / n_features if n_features > 0 else 0
        critical_pct = len(critical) / n_features if n_features > 0 else 0

        # Overall score (0 = no drift, 1 = all critical)
        overall_score = (drift_pct * 0.5) + (critical_pct * 0.5)

        # Determine recommendation
        if critical_pct >= self.critical_threshold:
            recommendation = "urgent_retrain"
            should_trigger = True
        elif drift_pct >= self.drift_threshold:
            recommendation = "retrain"
            should_trigger = True
        elif drift_pct >= 0.10:
            recommendation = "monitor"
            should_trigger = False
        else:
            recommendation = "continue"
            should_trigger = False

        report = DriftReport(
            asset_class=asset_class,
            model_version=model_version,
            timestamp=datetime.now(),
            overall_drift_score=overall_score,
            drifted_features=drifted,
            stable_features=[m for m in metrics if not m.is_drifted],
            recommendation=recommendation,
            should_trigger_retraining=should_trigger
        )

        # Log to MLflow
        self._log_drift_report(report)

        # Trigger alerts
        if should_trigger:
            for handler in self.alert_handlers:
                handler(report)

        return report

    def _log_drift_report(self, report: DriftReport):
        """Log drift report to MLflow."""
        mlflow.set_tracking_uri(self.mlflow_uri)
        with mlflow.start_run(run_name=f"drift_check_{report.asset_class}"):
            mlflow.log_param("asset_class", report.asset_class)
            mlflow.log_param("model_version", report.model_version)
            mlflow.log_param("recommendation", report.recommendation)

            mlflow.log_metric("drift_score", report.overall_drift_score)
            mlflow.log_metric("n_drifted_features", len(report.drifted_features))
            mlflow.log_metric("n_stable_features", len(report.stable_features))

            # Log detailed feature drift
            for metric in report.drifted_features:
                mlflow.log_metric(f"drift_ks_{metric.feature_name}", metric.ks_statistic)

            # Save report as artifact
            report_dict = {
                'asset_class': report.asset_class,
                'model_version': report.model_version,
                'timestamp': report.timestamp.isoformat(),
                'overall_drift_score': report.overall_drift_score,
                'recommendation': report.recommendation,
                'should_trigger_retraining': report.should_trigger_retraining,
                'drifted_features': [
                    {
                        'feature': m.feature_name,
                        'ks_stat': m.ks_statistic,
                        'p_value': m.ks_pvalue,
                        'severity': m.severity,
                        'mean_shift': m.mean_shift
                    }
                    for m in report.drifted_features
                ]
            }

            with open("drift_report.json", "w") as f:
                json.dump(report_dict, f, indent=2)

            mlflow.log_artifact("drift_report.json")


# Global monitor instance
_drift_monitor: Optional[AssetClassDriftMonitor] = None


def get_drift_monitor(tracking_uri: str = "http://localhost:5000") -> AssetClassDriftMonitor:
    """Get or create global drift monitor."""
    global _drift_monitor
    if _drift_monitor is None:
        _drift_monitor = AssetClassDriftMonitor(tracking_uri)
    return _drift_monitor
```

---

## 2. Auto-Retraining Pipeline

```python
# services/retraining/auto_retrainer.py
"""
Automated model retraining pipeline with A/B validation.
"""

import subprocess
import tempfile
import shutil
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Optional, Callable
import mlflow
from mlflow.tracking import MlflowClient
import requests


class ModelRetrainer:
    """
    Orchestrates model retraining with shadow deployment and A/B testing.
    """

    def __init__(self,
                 mlflow_tracking_uri: str = "http://localhost:5000",
                 training_script: str = "scripts/train_model.py",
                 validation_script: str = "scripts/validate_model.py",
                 shadow_traffic_pct: float = 10.0):
        self.mlflow_uri = mlflow_tracking_uri
        self.training_script = training_script
        self.validation_script = validation_script
        self.shadow_pct = shadow_traffic_pct
        self.client = MlflowClient(tracking_uri=mlflow_tracking_uri)

    def trigger_retraining(self,
                          asset_class: str,
                          trigger_reason: str,
                          baseline_model_version: str) -> str:
        """
        Trigger full retraining pipeline.
        Returns: new model version ID
        """
        print(f"🔄 Triggering retraining for {asset_class}: {trigger_reason}")

        # Step 1: Fetch fresh data
        data_path = self._fetch_training_data(asset_class)

        # Step 2: Train new model
        new_model_uri = self._train_model(asset_class, data_path, baseline_model_version)

        # Step 3: Validate with backtest
        validation_results = self._validate_model(asset_class, new_model_uri)

        # Step 4: Compare to baseline
        comparison = self._compare_to_baseline(
            asset_class,
            baseline_model_version,
            validation_results
        )

        # Step 5: Register as shadow model
        shadow_version = self._register_shadow_model(
            asset_class,
            new_model_uri,
            comparison
        )

        # Step 6: Deploy shadow (partial traffic)
        self._deploy_shadow(asset_class, shadow_version, self.shadow_pct)

        return shadow_version

    def _fetch_training_data(self, asset_class: str) -> str:
        """Fetch latest training data from databases."""
        output_path = f"/tmp/training_data_{asset_class}_{datetime.now().strftime('%Y%m%d')}"

        # Query TimescaleDB for historical data
        query = f"""
        SELECT timestamp, symbol, open, high, low, close, volume,
               ema_20, ema_50, rsi_14, bb_upper, bb_lower,
               macro_cpi_yoy, macro_fed_rate, macro_vix
        FROM market_data.ohlcv_features
        WHERE asset_class = '{asset_class}'
          AND timestamp >= NOW() - INTERVAL '2 years'
        ORDER BY timestamp
        """

        # Execute and save (pseudo-code)
        # df = pd.read_sql(query, timescale_engine)
        # df.to_parquet(f"{output_path}.parquet")

        return f"{output_path}.parquet"

    def _train_model(self,
                     asset_class: str,
                     data_path: str,
                     parent_version: str) -> str:
        """Train new model using Optuna for hyperparameter tuning."""

        cmd = [
            "python", self.training_script,
            "--asset-class", asset_class,
            "--data-path", data_path,
            "--parent-version", parent_version,
            "--optimization", "optuna",
            "--n-trials", "100"
        ]

        result = subprocess.run(cmd, capture_output=True, text=True)

        if result.returncode != 0:
            raise RuntimeError(f"Training failed: {result.stderr}")

        # Parse model URI from output
        model_uri = result.stdout.strip().split("\n")[-1]
        return model_uri

    def _validate_model(self, asset_class: str, model_uri: str) -> Dict:
        """Validate model with walk-forward backtest."""

        cmd = [
            "python", self.validation_script,
            "--asset-class", asset_class,
            "--model-uri", model_uri,
            "--test-period-days", "90",
            "--output", f"/tmp/validation_{asset_class}.json"
        ]

        subprocess.run(cmd, check=True)

        with open(f"/tmp/validation_{asset_class}.json") as f:
            import json
            return json.load(f)

    def _compare_to_baseline(self,
                             asset_class: str,
                             baseline_version: str,
                             new_results: Dict) -> Dict:
        """Compare new model to baseline."""

        # Fetch baseline metrics from MLflow
        baseline_run = self.client.get_run(baseline_version)
        baseline_metrics = baseline_run.data.metrics

        comparison = {
            'asset_class': asset_class,
            'baseline_version': baseline_version,
            'new_version': new_results['model_version'],
            'metrics_comparison': {}
        }

        # Compare key metrics
        for metric in ['sharpe_ratio', 'information_ratio', 'win_rate', 'max_drawdown']:
            baseline_val = baseline_metrics.get(metric, 0)
            new_val = new_results['metrics'].get(metric, 0)

            comparison['metrics_comparison'][metric] = {
                'baseline': baseline_val,
                'new': new_val,
                'improvement': new_val - baseline_val,
                'pct_change': ((new_val - baseline_val) / abs(baseline_val) * 100)
                               if baseline_val != 0 else 0
            }

        # Overall assessment
        improvements = sum(
            1 for m in comparison['metrics_comparison'].values()
            if m['improvement'] > 0
        )

        comparison['overall_better'] = improvements >= 3  # At least 3 metrics improved

        return comparison

    def _register_shadow_model(self,
                                 asset_class: str,
                                 model_uri: str,
                                 comparison: Dict) -> str:
        """Register model as shadow (candidate) version."""

        model_name = f"{asset_class}_predictor"

        # Register
        result = mlflow.register_model(model_uri, model_name)

        # Add tags
        self.client.set_registered_model_tag(
            model_name, "status", "shadow"
        )
        self.client.set_registered_model_tag(
            model_name, "parent_version", comparison['baseline_version']
        )
        self.client.set_registered_model_tag(
            model_name, "validation_results", str(comparison['metrics_comparison'])
        )

        return result.version

    def _deploy_shadow(self, asset_class: str, model_version: str, traffic_pct: float):
        """Deploy shadow model with partial traffic."""

        # Call deployment API
        deploy_url = "http://deployment-controller:8080/deploy"

        payload = {
            "asset_class": asset_class,
            "model_version": model_version,
            "traffic_split": {
                "shadow": traffic_pct,
                "production": 100 - traffic_pct
            },
            "shadow_mode": True  # Shadow doesn't affect real positions
        }

        response = requests.post(deploy_url, json=payload)
        response.raise_for_status()

        print(f"✅ Shadow model {model_version} deployed with {traffic_pct}% traffic")

    def promote_to_production(self,
                            asset_class: str,
                            shadow_version: str,
                            ab_test_duration_days: int = 7) -> bool:
        """
        Evaluate A/B test results and promote to production if better.
        Returns: True if promoted, False if rolled back
        """

        # Fetch A/B test results
        ab_results = self._fetch_ab_results(asset_class, shadow_version, ab_test_duration_days)

        shadow_metrics = ab_results['shadow']
        production_metrics = ab_results['production']

        # Statistical significance test
        from scipy import stats

        # Compare Sharpe ratios
        t_stat, p_value = stats.ttest_ind(
            shadow_metrics['daily_returns'],
            production_metrics['daily_returns']
        )

        shadow_better = (
            shadow_metrics['sharpe'] > production_metrics['sharpe'] and
            p_value < 0.05  # Statistically significant
        )

        if shadow_better:
            # Promote shadow to production
            self._promote_model(asset_class, shadow_version)
            print(f"✅ Model {shadow_version} promoted to production")
            return True
        else:
            # Rollback: keep production, archive shadow
            self._archive_model(asset_class, shadow_version)
            print(f"❌ Model {shadow_version} underperformed - archived")
            return False

    def _fetch_ab_results(self,
                         asset_class: str,
                         shadow_version: str,
                         duration_days: int) -> Dict:
        """Fetch A/B test results from monitoring system."""

        # Query Prometheus/tracking database
        end_time = datetime.now()
        start_time = end_time - timedelta(days=duration_days)

        # Pseudo-code for fetching metrics
        return {
            'shadow': {
                'sharpe': 1.5,
                'win_rate': 0.55,
                'daily_returns': [0.01, -0.005, 0.02, ...]  # Last N days
            },
            'production': {
                'sharpe': 1.2,
                'win_rate': 0.52,
                'daily_returns': [0.005, -0.01, 0.015, ...]
            }
        }

    def _promote_model(self, asset_class: str, version: str):
        """Promote shadow model to production."""
        model_name = f"{asset_class}_predictor"

        # Update MLflow stage
        self.client.transition_model_version_stage(
            name=model_name,
            version=version,
            stage="Production"
        )

        # Update traffic split to 100%
        deploy_url = "http://deployment-controller:8080/deploy"
        requests.post(deploy_url, json={
            "asset_class": asset_class,
            "model_version": version,
            "traffic_split": {"production": 100},
            "shadow_mode": False
        })

    def _archive_model(self, asset_class: str, version: str):
        """Archive underperforming shadow model."""
        model_name = f"{asset_class}_predictor"

        self.client.transition_model_version_stage(
            name=model_name,
            version=version,
            stage="Archived"
        )

        # Remove shadow deployment
        requests.post("http://deployment-controller:8080/remove-shadow", json={
            "asset_class": asset_class,
            "model_version": version
        })
```

---

## 3. Integration with Inference Pipeline

```python
# services/inference/drift_aware_predictor.py
"""
Inference wrapper that checks for drift before making predictions.
"""

from typing import Dict, Any
import numpy as np
import pandas as pd
from services.drift_detection.drift_detector import (
    get_drift_monitor, AssetClassDriftMonitor, DriftReport
)
from services.retraining.auto_retrainer import ModelRetrainer
import logging

logger = logging.getLogger(__name__)


class DriftAwarePredictor:
    """
    Wrapper that adds drift detection to any predictor.
    """

    def __init__(self,
                 base_predictor,
                 asset_class: str,
                 model_version: str,
                 drift_check_frequency: int = 100):
        self.predictor = base_predictor
        self.asset_class = asset_class
        self.model_version = model_version
        self.drift_monitor = get_drift_monitor()
        self.retrainer = ModelRetrainer()

        self.prediction_count = 0
        self.drift_check_frequency = drift_check_frequency
        self.last_drift_report: Optional[DriftReport] = None

        # Feature buffer for drift detection
        self.feature_buffer: List[Dict] = []

    def predict(self, features: Dict[str, float]) -> Dict[str, Any]:
        """
        Make prediction with drift check.
        """
        # Add to buffer
        self.feature_buffer.append(features)
        self.prediction_count += 1

        # Check drift every N predictions
        if self.prediction_count % self.drift_check_frequency == 0:
            self._check_and_handle_drift()

        # Check if we should use fallback model
        if (self.last_drift_report and
            self.last_drift_report.recommendation in ['urgent_retrain', 'retrain']):
            # Use more conservative prediction
            return self._conservative_prediction(features)

        # Normal prediction
        prediction = self.predictor.predict(features)
        prediction['drift_status'] = (
            self.last_drift_report.recommendation if self.last_drift_report else 'unknown'
        )

        return prediction

    def _check_and_handle_drift(self):
        """Check for drift and trigger retraining if needed."""
        if len(self.feature_buffer) < 100:
            return

        # Convert buffer to DataFrame
        df = pd.DataFrame(self.feature_buffer)

        # Check drift
        report = self.drift_monitor.check_drift(
            self.asset_class,
            df,
            self.model_version
        )

        self.last_drift_report = report
        self.feature_buffer = []  # Clear buffer

        logger.info(f"Drift check: {report.recommendation} (score: {report.overall_drift_score:.3f})")

        # Handle retraining
        if report.should_trigger_retraining:
            self._handle_retraining_trigger(report)

    def _handle_retraining_trigger(self, report: DriftReport):
        """Trigger async retraining."""
        logger.warning(f"Drift detected - triggering retraining for {self.asset_class}")

        # Start retraining in background (async)
        import threading
        thread = threading.Thread(
            target=self.retrainer.trigger_retraining,
            args=(
                self.asset_class,
                f"Drift detected: {report.recommendation}",
                self.model_version
            )
        )
        thread.daemon = True
        thread.start()

    def _conservative_prediction(self, features: Dict) -> Dict:
        """Make conservative prediction when drift detected."""
        prediction = self.predictor.predict(features)

        # Reduce confidence
        prediction['confidence'] *= 0.7
        prediction['position_size_multiplier'] = 0.5  # Half size
        prediction['drift_warning'] = True
        prediction['drift_status'] = self.last_drift_report.recommendation

        return prediction


# Factory function for creating drift-aware predictors
def create_predictor(asset_class: str,
                     model_version: str,
                     model_artifact_path: str) -> DriftAwarePredictor:
    """Create drift-aware predictor for an asset class."""

    # Load base model
    import mlflow.pyfunc
    base_model = mlflow.pyfunc.load_model(model_artifact_path)

    # Wrap with drift detection
    return DriftAwarePredictor(
        base_predictor=base_model,
        asset_class=asset_class,
        model_version=model_version
    )
```

---

## 4. Alerting Integration

```python
# services/alerts/drift_alerts.py
"""
Alert handlers for drift detection.
"""

from typing import Dict, Any
import requests
from datetime import datetime


def send_slack_drift_alert(report: Dict[str, Any], webhook_url: str):
    """Send drift alert to Slack."""

    severity_emoji = {
        'urgent_retrain': '🚨',
        'retrain': '⚠️',
        'monitor': '👁️',
        'continue': '✅'
    }

    drifted_features = report.get('drifted_features', [])
    top_drifted = sorted(
        drifted_features,
        key=lambda x: x['ks_stat'],
        reverse=True
    )[:5]

    fields = [
        {
            "title": "Asset Class",
            "value": report['asset_class'],
            "short": True
        },
        {
            "title": "Drift Score",
            "value": f"{report['overall_drift_score']:.3f}",
            "short": True
        },
        {
            "title": "Drifted Features",
            "value": f"{len(drifted_features)}",
            "short": True
        },
        {
            "title": "Top Drifted",
            "value": "\n".join([
                f"• {f['feature']}: KS={f['ks_stat']:.3f}"
                for f in top_drifted
            ]),
            "short": False
        }
    ]

    payload = {
        "channel": "#ml-monitoring",
        "username": "Drift-Detector",
        "icon_emoji": severity_emoji.get(report['recommendation'], '🔍'),
        "attachments": [
            {
                "color": "danger" if report['should_trigger_retraining'] else "warning",
                "title": f"{severity_emoji.get(report['recommendation'])} Feature Drift: {report['asset_class']}",
                "fields": fields,
                "footer": "HF Drift Detection System",
                "ts": int(datetime.now().timestamp()),
                "actions": [
                    {
                        "type": "button",
                        "text": "View MLflow",
                        "url": f"http://mlflow:5000/#/experiments/{report['asset_class']}"
                    },
                    {
                        "type": "button",
                        "text": "Trigger Retraining",
                        "url": f"http://retraining-controller:8080/trigger/{report['asset_class']}"
                    }
                ]
            }
        ]
    }

    requests.post(webhook_url, json=payload)


def send_pagerduty_alert(report: Dict[str, Any], routing_key: str):
    """Send critical drift alert to PagerDuty."""

    if not report['should_trigger_retraining']:
        return  # Only critical alerts

    import pdpyras
    session = pdpyras.EventsAPISession(routing_key)

    session.trigger(
        summary=f"CRITICAL: Feature drift in {report['asset_class']}",
        severity='critical',
        custom_details={
            'asset_class': report['asset_class'],
            'drift_score': report['overall_drift_score'],
            'drifted_features': len(report['drifted_features']),
            'model_version': report['model_version']
        }
    )
```

---

## 5. Configuration

```yaml
# config/drift_detection.yml
drift_detection:
  # Global settings
  check_frequency: 100  # Predictions between drift checks
  min_samples: 100      # Minimum samples for drift detection

  # Per-asset-class thresholds
  asset_classes:
    CRYPTO:
      ks_significance: 0.01
      drift_threshold: 0.15
      critical_threshold: 0.05
      # Crypto more sensitive due to volatility
      sensitivity_multiplier: 1.2

    FOREX:
      ks_significance: 0.01
      drift_threshold: 0.10
      critical_threshold: 0.03

    EQUITIES:
      ks_significance: 0.01
      drift_threshold: 0.10
      critical_threshold: 0.03

    COMMODITIES:
      ks_significance: 0.01
      drift_threshold: 0.12
      critical_threshold: 0.04

  # Retraining triggers
  retraining:
    auto_trigger: true
    shadow_traffic_pct: 10
    ab_test_duration_days: 7
    min_improvement_threshold: 0.05  # 5% improvement required

  # Alerting
  alerting:
    slack_webhook: "${SLACK_DRIFT_WEBHOOK}"
    pagerduty_key: "${PAGERDUTY_DRIFT_KEY}"
    notify_on: ['retrain', 'urgent_retrain']  # Don't notify on 'monitor'
```

---

## 6. Monitoring Dashboard

```python
# monitoring/grafana/dashboards/drift_detection.json (simplified)
"""
Grafana dashboard panels for drift monitoring:

1. Drift Score Time Series
   - Query: drift_score{asset_class="$asset_class"}
   - Alert threshold line at 0.20

2. Feature Drift Heatmap
   - Query: drift_ks_{feature}{asset_class="$asset_class"}
   - Color scale: green (no drift) → red (critical)

3. Drifted Features Count
   - Query: count(drift_is_drifted == 1)
   - Gauge visualization

4. Model Version Status
   - Query: model_version_status
   - Values: production, shadow, archived

5. A/B Test Comparison
   - Query: compare(shadow_sharpe, production_sharpe)
   - Side-by-side bar chart
"""
```

---

## 7. Deployment Checklist

- [ ] Fit baselines for all asset classes (one-time)
- [ ] Configure Slack webhook in environment
- [ ] Set up PagerDuty integration (optional)
- [ ] Verify MLflow logging is working
- [ ] Test retraining trigger on staging
- [ ] Validate A/B comparison logic
- [ ] Set up Grafana dashboard
- [ ] Document rollback procedures

---

## References

- `feedback_halt_flag_must_be_hardcoded.md` - HALT implementation
- `project_ml_roadmap_status.md` - ML implementation status
- `implementation/EDGE_MONITORING_ALERTING_SETUP.md` - Related monitoring system
