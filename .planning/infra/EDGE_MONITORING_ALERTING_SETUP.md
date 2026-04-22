# Edge Monitoring & Alerting Implementation Guide
## Mercury 2 Best Practices → Actionable Implementation

**Date:** 2026-04-22
**Source:** Mercury 2 monitoring/alerting playbook
**Scope:** Live trading environment (crypto/FX/equities/commodities)

---

## Executive Summary

This document translates Mercury 2's monitoring best practices into concrete implementation steps for the Antigravity HF system. **Critical gaps identified:** real-time edge metrics service, Prometheus/Grafana stack, feature drift detection, and automated trading pause.

---

## Current HF System State

| Component | Status | Gap |
|-----------|--------|-----|
| Performance metrics | Partial | Manual dashboard only, no real-time streaming |
| Alerting | **MISSING** | No automated alerts on edge degradation |
| Feature drift | **MISSING** | No distribution comparison vs training window |
| Auto-mitigation | **MISSING** | HALT flag exists but not auto-triggered (`feedback_halt_flag_must_be_hardcoded.md`) |
| Prometheus/Grafana | **MISSING** | No observability stack |

---

## Phase 1: Edge Metrics Service (Days 1-3)

### 1.1 Implementation: Rolling Statistics Microservice

```python
# services/edge_metrics_service.py
from collections import deque
from dataclasses import dataclass
from typing import Optional, Dict, List
import numpy as np
from datetime import datetime, timedelta
import json


@dataclass
class EdgeMetrics:
    """Container for edge calculation results."""
    timestamp: datetime
    information_ratio: float
    sharpe_ratio: float
    sharpe_to_benchmark: float
    alpha_decay_slope: float
    probability_of_ruin: float
    turnover_adjusted_return: float
    benchmark_sharpe: float
    is_degraded: bool
    degradation_reason: Optional[str] = None


class RollingEdgeCalculator:
    """
    Incremental rolling statistics for edge metrics.
    Optimized for high-frequency updates without full window rescans.
    """

    def __init__(self, window_days: int = 30, benchmark_returns: Optional[List[float]] = None):
        self.window = window_days
        self.returns = deque(maxlen=window_days)
        self.benchmark_returns = deque(maxlen=window_days) if benchmark_returns else None

        # Running statistics
        self.sum_returns = 0.0
        self.sum_sq_returns = 0.0
        self.sum_benchmark = 0.0
        self.sum_sq_benchmark = 0.0
        self.sum_excess = 0.0
        self.sum_sq_excess = 0.0

        # Alpha decay tracking
        self.cumulative_pnl: List[float] = []
        self.timestamps: List[datetime] = []

    def add_daily_return(self, strategy_return: float,
                         benchmark_return: float = 0.0) -> EdgeMetrics:
        """Add daily return and recalculate all metrics."""

        # Remove oldest if at capacity
        if len(self.returns) == self.window:
            old_ret = self.returns.popleft()
            self.sum_returns -= old_ret
            self.sum_sq_returns -= old_ret * old_ret

            if self.benchmark_returns:
                old_bench = self.benchmark_returns.popleft()
                self.sum_benchmark -= old_bench
                self.sum_sq_benchmark -= old_bench * old_bench
                excess = old_ret - old_bench
                self.sum_excess -= excess
                self.sum_sq_excess -= excess * excess

        # Add new
        self.returns.append(strategy_return)
        self.sum_returns += strategy_return
        self.sum_sq_returns += strategy_return * strategy_return

        if self.benchmark_returns is not None:
            self.benchmark_returns.append(benchmark_return)
            self.sum_benchmark += benchmark_return
            self.sum_sq_benchmark += benchmark_return * benchmark_return
            excess = strategy_return - benchmark_return
            self.sum_excess += excess
            self.sum_sq_excess += excess * excess

        # Update cumulative tracking for alpha decay
        if self.cumulative_pnl:
            self.cumulative_pnl.append(self.cumulative_pnl[-1] + strategy_return)
        else:
            self.cumulative_pnl.append(strategy_return)
        self.timestamps.append(datetime.now())

        return self._calculate_metrics()

    def _calculate_metrics(self) -> EdgeMetrics:
        """Calculate all edge metrics from current state."""
        n = len(self.returns)
        if n < 10:
            return EdgeMetrics(
                timestamp=datetime.now(),
                information_ratio=0.0,
                sharpe_ratio=0.0,
                sharpe_to_benchmark=0.0,
                alpha_decay_slope=0.0,
                probability_of_ruin=0.0,
                turnover_adjusted_return=0.0,
                benchmark_sharpe=0.0,
                is_degraded=False
            )

        # Basic statistics
        mean_ret = self.sum_returns / n
        variance_ret = (self.sum_sq_returns / n) - (mean_ret ** 2)
        std_ret = np.sqrt(variance_ret) if variance_ret > 0 else 0.0001

        # Sharpe (annualized, assuming daily)
        sharpe = (mean_ret / std_ret) * np.sqrt(252) if std_ret > 0 else 0

        # Information Ratio
        if self.benchmark_returns and len(self.benchmark_returns) == n:
            mean_excess = self.sum_excess / n
            variance_excess = (self.sum_sq_excess / n) - (mean_excess ** 2)
            std_excess = np.sqrt(variance_excess) if variance_excess > 0 else 0.0001
            ir = (mean_excess / std_excess) * np.sqrt(252) if std_excess > 0 else 0

            mean_bench = self.sum_benchmark / n
            variance_bench = (self.sum_sq_benchmark / n) - (mean_bench ** 2)
            std_bench = np.sqrt(variance_bench) if variance_bench > 0 else 0.0001
            bench_sharpe = (mean_bench / std_bench) * np.sqrt(252) if std_bench > 0 else 0
            sharpe_to_bench = sharpe / bench_sharpe if bench_sharpe > 0 else 0
        else:
            ir = sharpe
            sharpe_to_bench = 1.0
            bench_sharpe = 0.0

        # Alpha decay (linear regression on cumulative P&L)
        alpha_slope = self._calculate_alpha_decay()

        # Probability of ruin (Monte Carlo simplified)
        por = self._calculate_probability_of_ruin(mean_ret, std_ret)

        # Degradation check
        is_degraded, reason = self._check_degradation(ir, sharpe_to_bench, por, alpha_slope)

        return EdgeMetrics(
            timestamp=datetime.now(),
            information_ratio=ir,
            sharpe_ratio=sharpe,
            sharpe_to_benchmark=sharpe_to_bench,
            alpha_decay_slope=alpha_slope,
            probability_of_ruin=por,
            turnover_adjusted_return=mean_ret,  # Simplified
            benchmark_sharpe=bench_sharpe,
            is_degraded=is_degraded,
            degradation_reason=reason
        )

    def _calculate_alpha_decay(self) -> float:
        """Linear regression slope of cumulative P&L."""
        if len(self.cumulative_pnl) < 10:
            return 0.0

        # Use last 30 days only
        y = np.array(self.cumulative_pnl[-self.window:])
        x = np.arange(len(y))

        # Simple linear regression: slope = Cov(x,y) / Var(x)
        x_mean = np.mean(x)
        y_mean = np.mean(y)
        covariance = np.mean((x - x_mean) * (y - y_mean))
        variance = np.mean((x - x_mean) ** 2)

        return covariance / variance if variance > 0 else 0.0

    def _calculate_probability_of_ruin(self, mean: float, std: float,
                                       capital: float = 1.0,
                                       ruin_threshold: float = 0.5) -> float:
        """
        Simplified probability of ruin using normal distribution.
        More sophisticated: Monte Carlo simulation of GBM paths.
        """
        if std <= 0:
            return 0.0 if mean > 0 else 1.0

        # Distance to ruin in standard deviations
        z_score = (ruin_threshold - capital) / (std * np.sqrt(252))

        # Simplified - use Monte Carlo for production
        return max(0, min(1, 1 - stats.norm.cdf(z_score)))

    def _check_degradation(self, ir: float, sharpe_ratio: float,
                           por: float, alpha_slope: float) -> tuple:
        """Check if edge has degraded based on thresholds."""

        # Thresholds from Mercury 2
        IR_THRESHOLD_SOFT = 0.8
        IR_THRESHOLD_HARD = 0.5
        POR_THRESHOLD = 0.05
        ALPHA_DECAY_THRESHOLD = -0.001

        reasons = []

        if ir < IR_THRESHOLD_HARD:
            reasons.append(f"IR ({ir:.3f}) below hard threshold ({IR_THRESHOLD_HARD})")
        elif ir < IR_THRESHOLD_SOFT:
            reasons.append(f"IR ({ir:.3f}) below soft threshold ({IR_THRESHOLD_SOFT})")

        if por > POR_THRESHOLD:
            reasons.append(f"PoR ({por:.3%}) exceeds threshold ({POR_THRESHOLD:.1%})")

        if alpha_slope < ALPHA_DECAY_THRESHOLD:
            reasons.append(f"Alpha decay ({alpha_slope:.6f}) negative")

        return len(reasons) > 0, "; ".join(reasons) if reasons else None


# FastAPI service wrapper
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="HF Edge Metrics Service")

# Per-strategy calculators
_calculators: Dict[str, RollingEdgeCalculator] = {}


class ReturnInput(BaseModel):
    strategy: str
    strategy_return: float
    benchmark_return: float = 0.0
    timestamp: Optional[datetime] = None


@app.post("/metrics/update")
async def update_metrics(input: ReturnInput):
    """Submit daily return and get updated metrics."""
    if input.strategy not in _calculators:
        _calculators[input.strategy] = RollingEdgeCalculator(window_days=30)

    calc = _calculators[input.strategy]
    metrics = calc.add_daily_return(input.strategy_return, input.benchmark_return)

    # Push to Prometheus (see Phase 2)
    _push_to_prometheus(metrics, input.strategy)

    return metrics


@app.get("/metrics/{strategy}")
async def get_metrics(strategy: str):
    """Get current metrics for a strategy."""
    if strategy not in _calculators:
        raise HTTPException(status_code=404, detail="Strategy not found")

    return _calculators[strategy]._calculate_metrics()


def _push_to_prometheus(metrics: EdgeMetrics, strategy: str):
    """Push metrics to Prometheus pushgateway (see Phase 2)."""
    # Implementation in Phase 2
    pass


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)
```

### 1.2 Deployment Configuration

```yaml
# docker-compose.edge-metrics.yml
version: '3.8'

services:
  edge-metrics:
    build:
      context: .
      dockerfile: Dockerfile.edge-metrics
    container_name: hf_edge_metrics
    ports:
      - "8080:8080"
    environment:
      - PROMETHEUS_PUSHGATEWAY=http://pushgateway:9091
      - ALERT_MANAGER_URL=http://alertmanager:9093
      - DEFAULT_WINDOW_DAYS=30
    volumes:
      - ./data/edge_metrics:/data
    restart: unless-stopped
    networks:
      - monitoring

networks:
  monitoring:
    external: true
```

---

## Phase 2: Prometheus + Alertmanager Setup (Days 4-6)

### 2.1 Prometheus Configuration

```yaml
# monitoring/prometheus/prometheus.yml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

rule_files:
  - "edge_degradation_rules.yml"

alerting:
  alertmanagers:
    - static_configs:
        - targets: ['alertmanager:9093']

scrape_configs:
  # Edge metrics service
  - job_name: 'edge-metrics'
    static_configs:
      - targets: ['edge-metrics:8080']
    metrics_path: /metrics

  # Trading system
  - job_name: 'hf-trading'
    static_configs:
      - targets: ['alpha-engine:8000']

  # Node exporter (hardware metrics)
  - job_name: 'node'
    static_configs:
      - targets: ['node-exporter:9100']
```

### 2.2 Alert Rules (Edge Degradation)

```yaml
# monitoring/prometheus/edge_degradation_rules.yml
groups:
  - name: edge_degradation
    rules:
      # Information Ratio soft degradation
      - alert: EdgeDegradationSoftIR
        expr: information_ratio < 0.8
        for: 2d
        labels:
          severity: warning
          strategy: "{{ $labels.strategy }}"
        annotations:
          summary: "Soft edge degradation for {{ $labels.strategy }}"
          description: "IR {{ $value | printf \"%.3f\" }} below 0.8 for 2 days"
          runbook_url: "https://wiki.internal/edge-degradation-soft"
          dashboard_url: "http://grafana:3000/d/edge-metrics?var-strategy={{ $labels.strategy }}"

      # Information Ratio hard degradation
      - alert: EdgeDegradationHardIR
        expr: information_ratio < 0.5
        for: 1d
        labels:
          severity: critical
          strategy: "{{ $labels.strategy }}"
        annotations:
          summary: "CRITICAL: Edge degradation for {{ $labels.strategy }}"
          description: "IR {{ $value | printf \"%.3f\" }} below 0.5 - AUTO-PAUSE triggered"
          action: "Trading auto-paused. Manual review required."

      # Probability of ruin
      - alert: ProbabilityOfRuinHigh
        expr: probability_of_ruin > 0.05
        for: 1d
        labels:
          severity: critical
        annotations:
          summary: "PoR {{ $value | printf \"%.1f%%\" }} exceeds 5% threshold"
          description: "Risk of hitting stop-loss within 90 days is elevated"

      # Alpha decay
      - alert: AlphaDecayNegative
        expr: alpha_decay_slope < -0.001
        for: 3d
        labels:
          severity: warning
        annotations:
          summary: "Alpha decay detected"
          description: "Slope {{ $value | printf \"%.6f\" }} indicates declining edge"

      # Sharpe ratio vs benchmark
      - alert: SharpeUnderperformance
        expr: sharpe_to_benchmark < 0.8
        for: 5d
        labels:
          severity: warning
        annotations:
          summary: "Strategy underperforming benchmark"
          description: "Sharpe ratio {{ $value | printf \"%.2f\" }}x of benchmark"

      # Feature drift (placeholder - see Phase 3)
      - alert: FeatureDriftDetected
        expr: ks_test_pvalue < 0.01
        for: 1h
        labels:
          severity: warning
        annotations:
          summary: "Feature drift detected"
          description: "KS test p-value {{ $value }} indicates distribution shift"

      # System health
      - alert: EdgeMetricsServiceDown
        expr: up{job="edge-metrics"} == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Edge metrics service is DOWN"
          description: "Cannot calculate edge metrics - trading should halt"

      # Latency spike
      - alert: HighLatency
        expr: histogram_quantile(0.95, rate(signal_processing_duration_seconds_bucket[5m])) > 0.5
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "95th percentile latency > 500ms"
          description: "Signal processing latency elevated"
```

### 2.3 Alertmanager Configuration with Slack

```yaml
# monitoring/alertmanager/alertmanager.yml
global:
  slack_api_url: 'YOUR_SLACK_WEBHOOK_URL'
  smtp_smarthost: 'localhost:587'
  smtp_from: 'alerts@findtorontoevents.ca'

route:
  receiver: 'default'
  group_by: ['alertname', 'strategy', 'severity']
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    # Critical alerts go to PagerDuty + Slack + Email
    - match:
        severity: critical
      receiver: 'critical-alerts'
      continue: true

    # Warning alerts go to Slack only
    - match:
        severity: warning
      receiver: 'slack-warning'
      continue: true

    # Feature drift to ML team
    - match:
        alertname: FeatureDriftDetected
      receiver: 'ml-team-slack'

receivers:
  - name: 'default'
    slack_configs:
      - channel: '#trading-alerts'
        title: '{{ .GroupLabels.alertname }}'
        text: '{{ .CommonAnnotations.summary }}'

  - name: 'critical-alerts'
    slack_configs:
      - channel: '#trading-critical'
        title: '🚨 CRITICAL: {{ .GroupLabels.alertname }}'
        text: |
          {{ range .Alerts }}
          *Strategy:* {{ .Labels.strategy }}
          *Severity:* {{ .Labels.severity }}
          *Description:* {{ .Annotations.description }}
          *Dashboard:* {{ .Annotations.dashboard_url }}
          *Action:* {{ .Annotations.action }}
          {{ end }}
        actions:
          - type: button
            text: 'View Dashboard'
            url: '{{ .CommonAnnotations.dashboard_url }}'
          - type: button
            text: 'Acknowledge'
            url: '{{ .ExternalURL }}/api/alertmanager/ack'
    pagerduty_configs:
      - service_key: 'YOUR_PAGERDUTY_KEY'
        severity: critical
        description: '{{ .CommonAnnotations.summary }}'
    email_configs:
      - to: 'trading-team@findtorontoevents.ca'
        subject: '[CRITICAL] {{ .GroupLabels.alertname }}'

  - name: 'slack-warning'
    slack_configs:
      - channel: '#trading-warnings'
        title: '⚠️ {{ .GroupLabels.alertname }}'
        text: |
          {{ range .Alerts }}
          *Strategy:* {{ .Labels.strategy }}
          *Value:* {{ .Value }}
          *Description:* {{ .Annotations.description }}
          {{ end }}

  - name: 'ml-team-slack'
    slack_configs:
      - channel: '#ml-monitoring'
        title: '🔬 Feature Drift: {{ .GroupLabels.strategy }}'
        text: |
          Feature distribution has shifted vs training window.
          Consider model retraining.

          Dashboard: http://grafana:3000/d/feature-drift

inhibit_rules:
  - source_match:
      severity: 'critical'
    target_match:
      severity: 'warning'
    equal: ['alertname', 'strategy']
```

### 2.4 Slack Webhook Payload Examples

```python
# tests/test_slack_integration.py
"""Test Slack webhook payloads for edge degradation alerts."""

import requests
import json
from datetime import datetime


SLACK_WEBHOOK_URL = "YOUR_SLACK_WEBHOOK_URL"


def send_soft_degradation_alert(strategy: str, ir: float, days: int = 2):
    """Send soft degradation warning to Slack."""

    payload = {
        "channel": "#trading-warnings",
        "username": "HF-Edge-Monitor",
        "icon_emoji": ":warning:",
        "attachments": [
            {
                "color": "warning",
                "title": f"⚠️ Soft Edge Degradation: {strategy}",
                "fields": [
                    {
                        "title": "Information Ratio",
                        "value": f"{ir:.3f} (threshold: 0.8)",
                        "short": True
                    },
                    {
                        "title": "Duration",
                        "value": f"{days} consecutive days",
                        "short": True
                    },
                    {
                        "title": "Action Required",
                        "value": "Monitor closely. Review strategy parameters.",
                        "short": False
                    }
                ],
                "footer": "HF Edge Monitoring",
                "ts": int(datetime.now().timestamp()),
                "actions": [
                    {
                        "type": "button",
                        "text": "View Dashboard",
                        "url": f"http://grafana:3000/d/edge-metrics?var-strategy={strategy}"
                    },
                    {
                        "type": "button",
                        "text": "View Strategy",
                        "url": f"https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/tree/main/alpha_engine/{strategy}"
                    }
                ]
            }
        ]
    }

    response = requests.post(SLACK_WEBHOOK_URL, json=payload)
    return response.status_code == 200


def send_hard_degradation_alert(strategy: str, ir: float, por: float):
    """Send hard degradation alert (auto-pause triggered)."""

    payload = {
        "channel": "#trading-critical",
        "username": "HF-Edge-Monitor",
        "icon_emoji": ":rotating_light:",
        "text": f"@channel CRITICAL: Trading AUTO-PAUSED for {strategy}",
        "attachments": [
            {
                "color": "danger",
                "title": f"🚨 Trading Auto-Paused: {strategy}",
                "fields": [
                    {
                        "title": "Information Ratio",
                        "value": f"{ir:.3f} (threshold: 0.5)",
                        "short": True
                    },
                    {
                        "title": "Probability of Ruin",
                        "value": f"{por:.1%} (threshold: 5%)",
                        "short": True
                    },
                    {
                        "title": "Status",
                        "value": "⏸️ TRADING PAUSED",
                        "short": True
                    },
                    {
                        "title": "Manual Action Required",
                        "value": "1. Review strategy\n2. Check for regime shift\n3. Reset or retire strategy",
                        "short": False
                    }
                ],
                "footer": "HF Edge Monitoring | Auto-mitigation triggered",
                "ts": int(datetime.now().timestamp()),
                "actions": [
                    {
                        "type": "button",
                        "text": "Resume Trading (CAUTION)",
                        "style": "danger",
                        "url": f"http://trading-control:8080/api/resume/{strategy}"
                    },
                    {
                        "type": "button",
                        "text": "View Audit Dashboard",
                        "url": "https://findtorontoevents.ca/audit"
                    }
                ]
            }
        ]
    }

    response = requests.post(SLACK_WEBHOOK_URL, json=payload)
    return response.status_code == 200


def send_daily_summary(strategies: list):
    """Send daily edge metrics summary."""

    fields = []
    for strat in strategies:
        status_emoji = "🟢" if strat['ir'] > 0.8 else "🟡" if strat['ir'] > 0.5 else "🔴"
        fields.append({
            "title": f"{status_emoji} {strat['name']}",
            "value": f"IR: {strat['ir']:.3f} | Sharpe: {strat['sharpe']:.2f}",
            "short": True
        })

    payload = {
        "channel": "#trading-daily",
        "username": "HF-Edge-Monitor",
        "icon_emoji": ":chart_with_upwards_trend:",
        "attachments": [
            {
                "color": "good",
                "title": f"📊 Daily Edge Summary - {datetime.now().strftime('%Y-%m-%d')}",
                "fields": fields,
                "footer": "HF Edge Monitoring",
                "ts": int(datetime.now().timestamp())
            }
        ]
    }

    response = requests.post(SLACK_WEBHOOK_URL, json=payload)
    return response.status_code == 200


# Example usage
if __name__ == "__main__":
    # Test soft degradation
    send_soft_degradation_alert("ml_crypto_predictor", ir=0.72, days=2)

    # Test hard degradation
    send_hard_degradation_alert("quan_engine_scalp", ir=0.41, por=0.08)
```

---

## Phase 3: Feature Drift Detection (Days 7-10)

### 3.1 Implementation: Feature Drift Detector

```python
# services/feature_drift_detector.py
from scipy import stats
from typing import Dict, List, Tuple
import numpy as np
import pandas as pd
from dataclasses import dataclass
import mlflow


@dataclass
class DriftReport:
    feature_name: str
    ks_statistic: float
    p_value: float
    is_drift: bool
    mean_shift: float
    std_shift: float


class FeatureDriftDetector:
    """
    Detect distribution drift between training and production features.
    Uses Kolmogorov-Smirnov test and Wasserstein distance.
    """

    def __init__(self, significance_level: float = 0.01):
        self.significance = significance_level
        self.baseline_distributions: Dict[str, np.ndarray] = {}

    def fit_baseline(self, X: pd.DataFrame):
        """Store training distributions as baseline."""
        for col in X.columns:
            self.baseline_distributions[col] = X[col].values.copy()

        # Log to MLflow
        mlflow.log_param("drift_detector_baseline_samples", len(X))
        mlflow.log_param("drift_detector_features", list(X.columns))
        mlflow.log_param("drift_significance_level", self.significance)

    def detect_drift(self, X_current: pd.DataFrame) -> List[DriftReport]:
        """Compare current features to baseline."""
        reports = []

        for col in X_current.columns:
            if col not in self.baseline_distributions:
                continue

            baseline = self.baseline_distributions[col]
            current = X_current[col].values

            # KS test
            ks_stat, p_value = stats.ks_2samp(baseline, current)

            # Distribution shifts
            mean_shift = np.mean(current) - np.mean(baseline)
            std_shift = np.std(current) - np.std(baseline)

            report = DriftReport(
                feature_name=col,
                ks_statistic=ks_stat,
                p_value=p_value,
                is_drift=p_value < self.significance,
                mean_shift=mean_shift,
                std_shift=std_shift
            )
            reports.append(report)

            # Log to MLflow
            mlflow.log_metric(f"drift_ks_{col}", ks_stat)
            mlflow.log_metric(f"drift_pvalue_{col}", p_value)

        return reports

    def get_drift_summary(self, reports: List[DriftReport]) -> Dict:
        """Summary statistics for drift detection."""
        drifted = [r for r in reports if r.is_drift]

        return {
            "total_features": len(reports),
            "drifted_features": len(drifted),
            "drift_rate": len(drifted) / len(reports) if reports else 0,
            "most_drifted": sorted(reports, key=lambda x: x.ks_statistic, reverse=True)[:5],
            "should_retrain": len(drifted) > len(reports) * 0.2  # Retrain if >20% drift
        }


# Integration with HF system
def check_feature_drift_before_prediction(pick: dict, detector: FeatureDriftDetector) -> bool:
    """
    Check for drift before making prediction.
    Returns True if safe to proceed, False if drift detected.
    """
    # Extract features from pick
    features = pd.DataFrame([{
        'score': pick.get('score', 0),
        'confidence': pick.get('confidence', 0),
        'elite_score': pick.get('elite_score', 0),
        'darwin_score': pick.get('darwin_score', 0)
    }])

    reports = detector.detect_drift(features)
    summary = detector.get_drift_summary(reports)

    if summary['should_retrain']:
        # Log and alert
        print(f"WARNING: Feature drift detected for {pick['symbol']} - consider model retraining")
        return False

    return True
```

### 3.2 MLflow Integration

```python
# services/mlflow_tracker.py
import mlflow
from mlflow.tracking import MlflowClient
import os


class HFMLflowTracker:
    """MLflow integration for experiment tracking and drift detection."""

    def __init__(self, tracking_uri: str = "http://localhost:5000"):
        mlflow.set_tracking_uri(tracking_uri)
        self.client = MlflowClient()

    def log_strategy_metrics(self, strategy: str, metrics: dict, step: int = None):
        """Log strategy performance metrics."""
        with mlflow.start_run(run_name=f"{strategy}_{datetime.now().strftime('%Y%m%d')}"):
            mlflow.set_tag("strategy", strategy)
            mlflow.set_tag("asset_class", metrics.get('asset_class', 'unknown'))

            for key, value in metrics.items():
                if isinstance(value, (int, float)):
                    mlflow.log_metric(key, value, step=step)

            # Log model artifacts if available
            if 'model_path' in metrics:
                mlflow.log_artifact(metrics['model_path'])

    def register_model_version(self, model_name: str, model_path: str, metrics: dict):
        """Register new model version with performance gate."""
        # Only register if metrics pass threshold
        if metrics.get('sharpe', 0) < 1.0:
            print(f"Model {model_name} failed Sharpe threshold - not registering")
            return None

        result = mlflow.register_model(model_path, model_name)

        # Add tags for filtering
        self.client.set_registered_model_tag(
            model_name, "sharpe", str(metrics.get('sharpe', 0))
        )
        self.client.set_registered_model_tag(
            model_name, "win_rate", str(metrics.get('win_rate', 0))
        )

        return result

    def get_production_model(self, model_name: str):
        """Get currently deployed production model."""
        versions = self.client.search_model_versions(f"name='{model_name}'")
        for v in versions:
            if v.current_stage == "Production":
                return v
        return None
```

---

## Phase 4: Automated Mitigation (Days 11-14)

### 4.1 Trading Pause/Resume Controller

```python
# services/trading_controller.py
from enum import Enum
from typing import Optional
import json
import os


class TradingState(Enum):
    ACTIVE = "active"
    PAUSED = "paused"
    DEGRADED = "degraded"


class TradingController:
    """
    Central controller for auto-mitigation actions.
    Implements HALT flag handling as per feedback_halt_flag_must_be_hardcoded.md
    """

    STATE_FILE = "/data/trading_state.json"

    def __init__(self):
        self.state: Dict[str, TradingState] = {}
        self._load_state()

    def _load_state(self):
        """Load state from disk."""
        if os.path.exists(self.STATE_FILE):
            with open(self.STATE_FILE) as f:
                data = json.load(f)
                self.state = {k: TradingState(v) for k, v in data.items()}

    def _save_state(self):
        """Persist state to disk."""
        os.makedirs(os.path.dirname(self.STATE_FILE), exist_ok=True)
        with open(self.STATE_FILE, 'w') as f:
            json.dump({k: v.value for k, v in self.state.items()}, f)

    def pause_strategy(self, strategy: str, reason: str) -> bool:
        """
        Pause trading for a strategy.
        Returns True if successfully paused.
        """
        # HARD REFUSE FILLS - as per feedback_halt_flag_must_be_hardcoded.md
        self.state[strategy] = TradingState.PAUSED
        self._save_state()

        # Log the action
        print(f"[TRADING CONTROLLER] Strategy {strategy} PAUSED: {reason}")

        # Notify ( webhook to Slack/PagerDuty )
        self._notify_pause(strategy, reason)

        return True

    def resume_strategy(self, strategy: str, authorized_by: str) -> bool:
        """
        Resume trading for a strategy.
        Requires explicit authorization.
        """
        if strategy not in self.state:
            return False

        self.state[strategy] = TradingState.ACTIVE
        self._save_state()

        print(f"[TRADING CONTROLLER] Strategy {strategy} RESUMED by {authorized_by}")

        self._notify_resume(strategy, authorized_by)

        return True

    def degrade_strategy(self, strategy: str, reason: str):
        """
        Mark strategy as degraded (reduced position sizing).
        """
        self.state[strategy] = TradingState.DEGRADED
        self._save_state()

        print(f"[TRADING CONTROLLER] Strategy {strategy} DEGRADED: {reason}")

    def can_trade(self, strategy: str) -> bool:
        """Check if strategy is allowed to trade."""
        state = self.state.get(strategy, TradingState.ACTIVE)
        return state == TradingState.ACTIVE

    def get_position_size_multiplier(self, strategy: str) -> float:
        """
        Get position size adjustment based on state.
        ACTIVE: 1.0 (full size)
        DEGRADED: 0.5 (half size)
        PAUSED: 0.0 (no trades)
        """
        state = self.state.get(strategy, TradingState.ACTIVE)
        multipliers = {
            TradingState.ACTIVE: 1.0,
            TradingState.DEGRADED: 0.5,
            TradingState.PAUSED: 0.0
        }
        return multipliers.get(state, 0.0)

    def _notify_pause(self, strategy: str, reason: str):
        """Send pause notification."""
        # Implement webhook to Slack/PagerDuty
        pass

    def _notify_resume(self, strategy: str, authorized_by: str):
        """Send resume notification."""
        pass


# Hook into existing execution logic
def check_trading_allowed(pick: dict, controller: TradingController) -> bool:
    """
    Gate function to be called before executing any trade.
    Returns True if trading allowed, False if blocked.
    """
    strategy = pick.get('strategy', 'unknown')

    if not controller.can_trade(strategy):
        print(f"TRADE BLOCKED: Strategy {strategy} is {controller.state.get(strategy)}")
        return False

    # Apply position sizing multiplier
    multiplier = controller.get_position_size_multiplier(strategy)
    pick['position_size_multiplier'] = multiplier

    return True
```

### 4.2 Integration with Existing HF System

```python
# alpha_engine/execution_enhanced.py
"""
Enhanced execution with edge monitoring and auto-mitigation.
To be integrated with existing execution logic.
"""

from services.edge_metrics_service import RollingEdgeCalculator
from services.trading_controller import TradingController
from services.feature_drift_detector import FeatureDriftDetector


class MonitoredExecution:
    """Wrapper that adds monitoring to existing execution."""

    def __init__(self):
        self.edge_calculators: Dict[str, RollingEdgeCalculator] = {}
        self.trading_controller = TradingController()
        self.drift_detector = FeatureDriftDetector()

    def execute_pick(self, pick: dict) -> dict:
        """
        Execute a pick with full monitoring.
        """
        strategy = pick.get('strategy', 'unknown')

        # Step 1: Check if trading allowed (HALT gate)
        if not self.trading_controller.can_trade(strategy):
            return {
                'executed': False,
                'reason': f'Strategy {strategy} is PAUSED',
                'pick': pick
            }

        # Step 2: Check feature drift
        if not self.drift_detector.check_drift(pick):
            return {
                'executed': False,
                'reason': 'Feature drift detected',
                'pick': pick
            }

        # Step 3: Apply position sizing based on state
        multiplier = self.trading_controller.get_position_size_multiplier(strategy)
        pick['suggested_size'] *= multiplier

        # Step 4: Execute (call existing execution logic)
        result = self._execute_internal(pick)

        # Step 5: Update edge metrics with result
        self._update_metrics(strategy, result)

        # Step 6: Check if degradation threshold breached
        self._check_degradation(strategy)

        return result

    def _update_metrics(self, strategy: str, result: dict):
        """Update rolling metrics after execution."""
        if strategy not in self.edge_calculators:
            self.edge_calculators[strategy] = RollingEdgeCalculator()

        pnl = result.get('realized_pnl_pct', 0)
        benchmark = 0  # Get from market data

        metrics = self.edge_calculators[strategy].add_daily_return(pnl, benchmark)

        # Auto-pause if degraded
        if metrics.is_degraded:
            self.trading_controller.pause_strategy(
                strategy,
                f"Edge degraded: {metrics.degradation_reason}"
            )

    def _check_degradation(self, strategy: str):
        """Check for edge degradation and auto-mitigate."""
        if strategy not in self.edge_calculators:
            return

        calc = self.edge_calculators[strategy]
        metrics = calc._calculate_metrics()

        if metrics.is_degraded:
            # Determine severity
            if metrics.information_ratio < 0.5 or metrics.probability_of_ruin > 0.05:
                # Hard pause
                self.trading_controller.pause_strategy(strategy, metrics.degradation_reason)
            elif metrics.information_ratio < 0.8:
                # Soft degradation (reduce sizing)
                self.trading_controller.degrade_strategy(strategy, metrics.degradation_reason)
```

---

## Implementation Checklist

### Week 1: Core Metrics Service
- [ ] Day 1-2: Implement `RollingEdgeCalculator` with incremental statistics
- [ ] Day 3: Deploy FastAPI service with Docker
- [ ] Day 3: Add unit tests (target: 90% coverage)

### Week 2: Prometheus + Alerting
- [ ] Day 4: Set up Prometheus + Alertmanager containers
- [ ] Day 5: Configure alert rules (soft/hard degradation)
- [ ] Day 6: Integrate Slack webhooks for notifications
- [ ] Day 6: Test alert escalation paths

### Week 3: Feature Drift + MLflow
- [ ] Day 7: Implement `FeatureDriftDetector` with KS tests
- [ ] Day 8: Integrate MLflow for experiment tracking
- [ ] Day 9: Add Grafana dashboards
- [ ] Day 10: Connect drift detection to prediction pipeline

### Week 4: Auto-Mitigation
- [ ] Day 11: Implement `TradingController` with HALT gate
- [ ] Day 12: Wire pause/resume into execution logic
- [ ] Day 13: Test auto-mitigation scenarios
- [ ] Day 14: Deploy to staging, validate with paper trading

---

## Metrics & Success Criteria

| Metric | Target | Measurement |
|--------|--------|-------------|
| Edge detection latency | < 1 minute | Time from trade close to metric update |
| Alert delivery time | < 30 seconds | Time from threshold breach to Slack notification |
| False positive rate | < 5% | Alerts that don't indicate real degradation |
| Auto-mitigation accuracy | > 95% | Correctly identified strategies that recovered vs failed |
| System uptime | > 99.9% | Edge metrics service availability |

---

## References

- Mercury 2 monitoring/alerting playbook (source)
- `feedback_halt_flag_must_be_hardcoded.md` - HALT implementation requirement
- `feedback_noncrypto_resolver_live_close_bug.md` - Known bug this system addresses
- `feedback_cycle10_unit_mismatch_bug.md` - Known bug this system addresses
- Prometheus documentation: https://prometheus.io/docs/
- MLflow tracking: https://mlflow.org/docs/latest/tracking.html
