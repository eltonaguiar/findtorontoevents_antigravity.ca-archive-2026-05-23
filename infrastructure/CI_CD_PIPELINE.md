# CI/CD Pipeline Configuration
## Multi-Asset Prediction System - GitHub Actions

**Date:** 2026-04-22
**Scope:** Automated testing, backtest validation, model verification, deployment

---

## Overview

This document provides production-ready CI/CD configurations for the Antigravity HF system. Implements automated testing, backtest sanity checks, model validation gates, and safe deployment practices.

---

## Pipeline Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         CI/CD PIPELINE FLOW                              │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  Push/PR ──▶ Lint & Format ──▶ Unit Tests ──▶ Integration Tests         │
│      │                                                      │           │
│      ▼                                                      ▼           │
│  Build Docker Images ◀──────────────────────── Backtest Sanity            │
│      │                                                                   │
│      ▼                                                                   │
│  Model Validation Gate (Performance Thresholds)                          │
│      │                                                                   │
│      ▼                                                                   │
│  Security Scan ──▶ Deploy Staging ──▶ Smoke Tests                        │
│      │                                                                   │
│      ▼                                                                   │
│  Deploy Production (with approval) ──▶ Health Checks                    │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 1. Main CI/CD Workflow

```yaml
# .github/workflows/ci-cd-pipeline.yml
name: CI/CD Pipeline

on:
  push:
    branches: [ main, develop, 'feat/**' ]
  pull_request:
    branches: [ main, develop ]
  release:
    types: [ published ]

env:
  REGISTRY: ghcr.io
  IMAGE_NAME: ${{ github.repository }}
  PYTHON_VERSION: '3.11'

jobs:
  # ============================================================================
  # STAGE 1: Code Quality
  # ============================================================================
  lint-and-format:
    name: Lint & Format
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: ${{ env.PYTHON_VERSION }}

      - name: Cache pip dependencies
        uses: actions/cache@v3
        with:
          path: ~/.cache/pip
          key: ${{ runner.os }}-pip-${{ hashFiles('**/requirements*.txt') }}

      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          pip install -r requirements.txt
          pip install -r requirements-dev.txt

      - name: Run Black formatter check
        run: black --check --diff .

      - name: Run isort import sorting check
        run: isort --check-only --diff .

      - name: Run flake8 linting
        run: flake8 . --count --select=E9,F63,F7,F82 --show-source --statistics

      - name: Run mypy type checking
        run: mypy alpha_engine/ services/ --ignore-missing-imports

      - name: Run bandit security scan
        run: bandit -r alpha_engine/ services/ -f json -o bandit-report.json || true

      - name: Upload bandit report
        uses: actions/upload-artifact@v3
        with:
          name: bandit-security-report
          path: bandit-report.json

  # ============================================================================
  # STAGE 2: Unit Tests
  # ============================================================================
  unit-tests:
    name: Unit Tests
    runs-on: ubuntu-latest
    needs: lint-and-format
    strategy:
      matrix:
        python-version: ['3.10', '3.11']
    steps:
      - uses: actions/checkout@v4

      - name: Set up Python ${{ matrix.python-version }}
        uses: actions/setup-python@v4
        with:
          python-version: ${{ matrix.python-version }}

      - name: Cache pip dependencies
        uses: actions/cache@v3
        with:
          path: ~/.cache/pip
          key: ${{ runner.os }}-pip-${{ hashFiles('**/requirements*.txt') }}

      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          pip install -r requirements.txt
          pip install pytest pytest-cov pytest-asyncio hypothesis

      - name: Run tests with coverage
        run: |
          pytest tests/ \
            --cov=alpha_engine \
            --cov=services \
            --cov-report=xml \
            --cov-report=html \
            --junitxml=junit.xml \
            -v

      - name: Upload coverage to Codecov
        uses: codecov/codecov-action@v3
        with:
          files: ./coverage.xml
          fail_ci_if_error: false

      - name: Upload test results
        uses: actions/upload-artifact@v3
        with:
          name: test-results-${{ matrix.python-version }}
          path: |
            junit.xml
            htmlcov/

      - name: Check coverage threshold
        run: |
          COVERAGE=$(python -c "import xml.etree.ElementTree as ET; print(ET.parse('coverage.xml').getroot().get('line-rate'))")
          if (( $(echo "$COVERAGE < 0.80" | bc -l) )); then
            echo "Coverage $COVERAGE is below threshold 80%"
            exit 1
          fi

  # ============================================================================
  # STAGE 3: Integration Tests
  # ============================================================================
  integration-tests:
    name: Integration Tests
    runs-on: ubuntu-latest
    needs: unit-tests
    services:
      postgres:
        image: postgres:15-alpine
        env:
          POSTGRES_USER: test
          POSTGRES_PASSWORD: test
          POSTGRES_DB: test_hf
        options: >-
          --health-cmd pg_isready
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5
        ports:
          - 5432:5432
      redis:
        image: redis:7-alpine
        options: >-
          --health-cmd "redis-cli ping"
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5
        ports:
          - 6379:6379

    steps:
      - uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: ${{ env.PYTHON_VERSION }}

      - name: Install dependencies
        run: |
          pip install -r requirements.txt
          pip install pytest pytest-asyncio

      - name: Run integration tests
        env:
          DATABASE_URL: postgresql://test:test@localhost:5432/test_hf
          REDIS_URL: redis://localhost:6379/0
        run: |
          pytest tests/integration/ -v --tb=short

  # ============================================================================
  # STAGE 4: Backtest Sanity Checks
  # ============================================================================
  backtest-validation:
    name: Backtest Validation
    runs-on: ubuntu-latest
    needs: unit-tests
    timeout-minutes: 60
    steps:
      - uses: actions/checkout@v4
        with:
          lfs: true  # For large test data files

      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: ${{ env.PYTHON_VERSION }}

      - name: Install dependencies
        run: |
          pip install -r requirements.txt
          pip install backtrader zipline-reloaded mlfinlab

      - name: Download historical test data
        run: |
          # Download 1-month test data for all asset classes
          python scripts/download_test_data.py \
            --start-date 2024-03-01 \
            --end-date 2024-03-31 \
            --output-dir tests/data/historical

      - name: Run 1-month sanity backtest (Crypto)
        run: |
          python -m pytest tests/backtest/test_crypto_strategies.py \
            -k "sanity" \
            --tb=short \
            -v
        env:
          BACKTEST_MODE: quick

      - name: Run 1-month sanity backtest (FX)
        run: |
          python -m pytest tests/backtest/test_fx_strategies.py \
            -k "sanity" \
            --tb=short \
            -v

      - name: Run 1-month sanity backtest (Equities)
        run: |
          python -m pytest tests/backtest/test_equity_strategies.py \
            -k "sanity" \
            --tb=short \
            -v

      - name: Validate backtest metrics
        run: |
          python scripts/validate_backtest_metrics.py \
            --results-dir tests/results/ \
            --min-sharpe 0.5 \
            --max-drawdown 0.25 \
            --min-win-rate 0.40

      - name: Upload backtest results
        uses: actions/upload-artifact@v3
        with:
          name: backtest-results
          path: tests/results/

      - name: Comment PR with backtest summary
        if: github.event_name == 'pull_request'
        uses: actions/github-script@v6
        with:
          script: |
            const fs = require('fs');
            const summary = fs.readFileSync('tests/results/summary.json', 'utf8');
            const data = JSON.parse(summary);

            const body = `## 📊 Backtest Validation Results

            | Metric | Value | Threshold | Status |
            |--------|-------|-----------|--------|
            | Sharpe | ${data.sharpe.toFixed(2)} | ≥ 0.5 | ${data.sharpe >= 0.5 ? '✅' : '❌'} |
            | Max DD | ${(data.max_drawdown * 100).toFixed(1)}% | ≤ 25% | ${data.max_drawdown <= 0.25 ? '✅' : '❌'} |
            | Win Rate | ${(data.win_rate * 100).toFixed(1)}% | ≥ 40% | ${data.win_rate >= 0.40 ? '✅' : '❌'} |
            | Profit Factor | ${data.profit_factor.toFixed(2)} | ≥ 1.0 | ${data.profit_factor >= 1.0 ? '✅' : '❌'} |

            ${data.passed ? '✅ All thresholds passed' : '❌ Some thresholds failed - review required'}
            `;

            github.rest.issues.createComment({
              issue_number: context.issue.number,
              owner: context.repo.owner,
              repo: context.repo.repo,
              body: body
            });

  # ============================================================================
  # STAGE 5: Model Performance Validation
  # ============================================================================
  model-validation:
    name: Model Performance Gate
    runs-on: ubuntu-latest
    needs: [backtest-validation, integration-tests]
    if: github.ref == 'refs/heads/main' || startsWith(github.ref, 'refs/tags/')
    steps:
      - uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: ${{ env.PYTHON_VERSION }}

      - name: Install dependencies
        run: |
          pip install -r requirements.txt
          pip install mlflow requests

      - name: Fetch production model metrics
        run: |
          python scripts/fetch_model_metrics.py \
            --tracking-uri ${{ secrets.MLFLOW_TRACKING_URI }} \
            --output model_metrics.json

      - name: Validate model performance thresholds
        run: |
          python scripts/validate_model_performance.py \
            --metrics-file model_metrics.json \
            --min-sharpe 1.0 \
            --min-information-ratio 0.5 \
            --max-probability-of-ruin 0.05

      - name: Check for model drift
        run: |
          python scripts/check_model_drift.py \
            --baseline-metrics model_metrics.json \
            --current-window-days 30

      - name: Upload validation report
        uses: actions/upload-artifact@v3
        with:
          name: model-validation-report
          path: validation_report.json

  # ============================================================================
  # STAGE 6: Build Docker Images
  # ============================================================================
  build-images:
    name: Build Docker Images
    runs-on: ubuntu-latest
    needs: [model-validation]
    if: github.ref == 'refs/heads/main' || startsWith(github.ref, 'refs/tags/')
    strategy:
      matrix:
        service:
          - inference-service
          - data-ingestion
          - feature-engineering
          - risk-service
          - paper-executor
    permissions:
      contents: read
      packages: write

    steps:
      - uses: actions/checkout@v4

      - name: Set up Docker Buildx
        uses: docker/setup-buildx-action@v2

      - name: Log in to Container Registry
        uses: docker/login-action@v2
        with:
          registry: ${{ env.REGISTRY }}
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Extract metadata
        id: meta
        uses: docker/metadata-action@v4
        with:
          images: ${{ env.REGISTRY }}/${{ env.IMAGE_NAME }}/${{ matrix.service }}
          tags: |
            type=ref,event=branch
            type=ref,event=pr
            type=semver,pattern={{version}}
            type=semver,pattern={{major}}.{{minor}}
            type=sha

      - name: Build and push Docker image
        uses: docker/build-push-action@v4
        with:
          context: ./services/${{ matrix.service }}
          push: true
          tags: ${{ steps.meta.outputs.tags }}
          labels: ${{ steps.meta.outputs.labels }}
          cache-from: type=gha
          cache-to: type=gha,mode=max

  # ============================================================================
  # STAGE 7: Security Scanning
  # ============================================================================
  security-scan:
    name: Security Scan
    runs-on: ubuntu-latest
    needs: build-images
    steps:
      - uses: actions/checkout@v4

      - name: Run Trivy vulnerability scanner
        uses: aquasecurity/trivy-action@master
        with:
          image-ref: ${{ env.REGISTRY }}/${{ env.IMAGE_NAME }}/inference-service:${{ github.sha }}
          format: 'sarif'
          output: 'trivy-results.sarif'

      - name: Upload Trivy scan results
        uses: github/codeql-action/upload-sarif@v2
        with:
          sarif_file: 'trivy-results.sarif'

      - name: Check for critical vulnerabilities
        uses: aquasecurity/trivy-action@master
        with:
          image-ref: ${{ env.REGISTRY }}/${{ env.IMAGE_NAME }}/inference-service:${{ github.sha }}
          exit-code: '1'
          severity: 'CRITICAL'

  # ============================================================================
  # STAGE 8: Deploy to Staging
  # ============================================================================
  deploy-staging:
    name: Deploy to Staging
    runs-on: ubuntu-latest
    needs: [security-scan, build-images]
    environment: staging
    if: github.ref == 'refs/heads/main'

    steps:
      - uses: actions/checkout@v4

      - name: Configure kubectl
        uses: azure/setup-kubectl@v3

      - name: Set up Helm
        uses: azure/setup-helm@v3

      - name: Deploy to staging
        run: |
          helm upgrade --install hf-staging ./helm-chart \
            --namespace staging \
            --set image.tag=${{ github.sha }} \
            --set environment=staging \
            --wait --timeout 10m

      - name: Run smoke tests
        run: |
          kubectl wait --for=condition=ready pod -l app=inference-service -n staging --timeout=300s
          python scripts/smoke_tests.py \
            --endpoint https://staging-api.findtorontoevents.ca \
            --api-key ${{ secrets.STAGING_API_KEY }}

      - name: Run 1-hour paper trading test
        run: |
          python scripts/run_paper_test.py \
            --duration 3600 \
            --symbols BTC/USDT,ETH/USDT \
            --mode staging

  # ============================================================================
  # STAGE 9: Deploy to Production (Manual Approval)
  # ============================================================================
  deploy-production:
    name: Deploy to Production
    runs-on: ubuntu-latest
    needs: deploy-staging
    environment: production  # Requires manual approval
    if: github.ref == 'refs/heads/main'

    steps:
      - uses: actions/checkout@v4

      - name: Configure kubectl
        uses: azure/setup-kubectl@v3

      - name: Deploy to production
        run: |
          helm upgrade --install hf-production ./helm-chart \
            --namespace production \
            --set image.tag=${{ github.sha }} \
            --set environment=production \
            --wait --timeout 10m

      - name: Verify deployment
        run: |
          kubectl rollout status deployment/inference-service -n production
          kubectl rollout status deployment/risk-service -n production

      - name: Run health checks
        run: |
          curl -f https://api.findtorontoevents.ca/health || exit 1
          curl -f https://api.findtorontoevents.ca/ready || exit 1

      - name: Notify deployment success
        uses: slackapi/slack-github-action@v1.24.0
        with:
          payload: |
            {
              "text": "✅ Production deployment successful",
              "blocks": [
                {
                  "type": "section",
                  "text": {
                    "type": "mrkdwn",
                    "text": "*Production Deployment Complete*\nCommit: ${{ github.sha }}\nDeployed by: ${{ github.actor }}"
                  }
                }
              ]
            }
        env:
          SLACK_WEBHOOK_URL: ${{ secrets.SLACK_DEPLOYMENT_WEBHOOK }}

      - name: Create deployment marker in Datadog/NewRelic
        run: |
          curl -X POST "https://api.datadoghq.com/api/v1/events" \
            -H "Content-Type: application/json" \
            -H "DD-API-KEY: ${{ secrets.DD_API_KEY }}" \
            -d '{
              "title": "Production Deployment",
              "text": "Deployed commit ${{ github.sha }}",
              "tags": ["env:production", "service:hf-inference"]
            }'
```

---

## 2. Performance Validation Scripts

```python
# scripts/validate_backtest_metrics.py
"""Validate backtest results meet minimum performance thresholds."""

import json
import argparse
import sys
from pathlib import Path


def load_backtest_results(results_dir: str) -> dict:
    """Load backtest results from JSON files."""
    results = {
        'crypto': {},
        'fx': {},
        'equities': {},
        'commodities': {}
    }

    results_path = Path(results_dir)
    for asset_class in results.keys():
        result_file = results_path / f"{asset_class}_backtest.json"
        if result_file.exists():
            with open(result_file) as f:
                results[asset_class] = json.load(f)

    return results


def validate_metrics(results: dict, thresholds: dict) -> tuple:
    """Validate metrics against thresholds."""
    all_passed = True
    violations = []

    for asset_class, metrics in results.items():
        if not metrics:
            continue

        # Check Sharpe ratio
        sharpe = metrics.get('sharpe_ratio', 0)
        if sharpe < thresholds['min_sharpe']:
            all_passed = False
            violations.append(f"{asset_class}: Sharpe {sharpe:.2f} < {thresholds['min_sharpe']}")

        # Check max drawdown
        max_dd = abs(metrics.get('max_drawdown', 0))
        if max_dd > thresholds['max_drawdown']:
            all_passed = False
            violations.append(f"{asset_class}: Max DD {max_dd:.2%} > {thresholds['max_drawdown']:.2%}")

        # Check win rate
        win_rate = metrics.get('win_rate', 0)
        if win_rate < thresholds['min_win_rate']:
            all_passed = False
            violations.append(f"{asset_class}: Win rate {win_rate:.1%} < {thresholds['min_win_rate']:.1%}")

        # Check profit factor
        pf = metrics.get('profit_factor', 0)
        if pf < thresholds.get('min_profit_factor', 1.0):
            all_passed = False
            violations.append(f"{asset_class}: Profit factor {pf:.2f} < {thresholds['min_profit_factor']}")

    return all_passed, violations


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--results-dir', required=True)
    parser.add_argument('--min-sharpe', type=float, default=0.5)
    parser.add_argument('--max-drawdown', type=float, default=0.25)
    parser.add_argument('--min-win-rate', type=float, default=0.40)
    parser.add_argument('--min-profit-factor', type=float, default=1.0)
    args = parser.parse_args()

    results = load_backtest_results(args.results_dir)

    thresholds = {
        'min_sharpe': args.min_sharpe,
        'max_drawdown': args.max_drawdown,
        'min_win_rate': args.min_win_rate,
        'min_profit_factor': args.min_profit_factor
    }

    passed, violations = validate_metrics(results, thresholds)

    # Generate summary
    summary = {
        'passed': passed,
        'violations': violations,
        'asset_classes': {k: v for k, v in results.items() if v}
    }

    with open(f'{args.results_dir}/summary.json', 'w') as f:
        json.dump(summary, f, indent=2)

    if not passed:
        print("❌ Backtest validation FAILED")
        for v in violations:
            print(f"  - {v}")
        sys.exit(1)
    else:
        print("✅ All backtest thresholds passed")
        sys.exit(0)


if __name__ == '__main__':
    main()
```

---

## 3. Model Performance Gate

```python
# scripts/validate_model_performance.py
"""Validate model meets production performance thresholds."""

import json
import argparse
import sys
import mlflow
from mlflow.tracking import MlflowClient


PRODUCTION_THRESHOLDS = {
    'min_sharpe': 1.0,
    'min_information_ratio': 0.5,
    'max_probability_of_ruin': 0.05,
    'min_win_rate': 0.45,
    'max_drawdown': 0.20
}


def validate_model(metrics: dict, thresholds: dict) -> tuple:
    """Check if model meets production thresholds."""
    passed = True
    violations = []

    checks = [
        ('sharpe_ratio', thresholds['min_sharpe'], 'ge'),
        ('information_ratio', thresholds['min_information_ratio'], 'ge'),
        ('probability_of_ruin', thresholds['max_probability_of_ruin'], 'le'),
        ('win_rate', thresholds['min_win_rate'], 'ge'),
        ('max_drawdown', thresholds['max_drawdown'], 'le_abs')
    ]

    for metric, threshold, op in checks:
        value = metrics.get(metric, 0)

        if op == 'ge' and value < threshold:
            passed = False
            violations.append(f"{metric}: {value:.4f} < {threshold}")
        elif op == 'le' and value > threshold:
            passed = False
            violations.append(f"{metric}: {value:.4f} > {threshold}")
        elif op == 'le_abs' and abs(value) > threshold:
            passed = False
            violations.append(f"{metric}: {abs(value):.4f} > {threshold}")

    return passed, violations


def fetch_latest_model_metrics(tracking_uri: str, experiment_name: str = "hf_models") -> dict:
    """Fetch metrics from latest production model."""
    mlflow.set_tracking_uri(tracking_uri)
    client = MlflowClient()

    experiment = client.get_experiment_by_name(experiment_name)
    if not experiment:
        raise ValueError(f"Experiment {experiment_name} not found")

    runs = client.search_runs(
        experiment_ids=[experiment.experiment_id],
        order_by=["attribute.start_time DESC"],
        max_results=1
    )

    if not runs:
        raise ValueError("No runs found")

    return runs[0].data.metrics


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--metrics-file', help='Path to metrics JSON file')
    parser.add_argument('--tracking-uri', help='MLflow tracking URI')
    parser.add_argument('--min-sharpe', type=float, default=1.0)
    parser.add_argument('--min-information-ratio', type=float, default=0.5)
    parser.add_argument('--max-probability-of-ruin', type=float, default=0.05)
    args = parser.parse_args()

    # Load metrics
    if args.metrics_file:
        with open(args.metrics_file) as f:
            metrics = json.load(f)
    elif args.tracking_uri:
        metrics = fetch_latest_model_metrics(args.tracking_uri)
    else:
        print("Error: Provide either --metrics-file or --tracking-uri")
        sys.exit(1)

    thresholds = {
        'min_sharpe': args.min_sharpe,
        'min_information_ratio': args.min_information_ratio,
        'max_probability_of_ruin': args.max_probability_of_ruin,
        'min_win_rate': 0.45,
        'max_drawdown': 0.20
    }

    passed, violations = validate_model(metrics, thresholds)

    report = {
        'passed': passed,
        'metrics': metrics,
        'thresholds': thresholds,
        'violations': violations
    }

    with open('validation_report.json', 'w') as f:
        json.dump(report, f, indent=2)

    if not passed:
        print("❌ Model validation FAILED - does not meet production thresholds")
        for v in violations:
            print(f"  - {v}")
        sys.exit(1)
    else:
        print("✅ Model meets all production performance thresholds")
        sys.exit(0)


if __name__ == '__main__':
    main()
```

---

## 4. Smoke Tests

```python
# scripts/smoke_tests.py
"""Smoke tests for deployed services."""

import requests
import argparse
import sys
import time


def test_health_endpoint(base_url: str, timeout: int = 30) -> bool:
    """Test health endpoint."""
    try:
        response = requests.get(f"{base_url}/health", timeout=timeout)
        if response.status_code == 200:
            print(f"✅ Health check passed: {response.json()}")
            return True
        else:
            print(f"❌ Health check failed: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Health check error: {e}")
        return False


def test_prediction_endpoint(base_url: str, api_key: str) -> bool:
    """Test prediction endpoint with sample data."""
    try:
        headers = {"Authorization": f"Bearer {api_key}"}
        payload = {
            "symbol": "BTC/USDT",
            "direction": "LONG",
            "strategy": "test_strategy",
            "asset_class": "CRYPTO"
        }
        response = requests.post(
            f"{base_url}/predict",
            json=payload,
            headers=headers,
            timeout=10
        )

        if response.status_code == 200:
            result = response.json()
            print(f"✅ Prediction endpoint passed: {result}")
            return True
        else:
            print(f"❌ Prediction endpoint failed: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Prediction endpoint error: {e}")
        return False


def test_metrics_endpoint(base_url: str) -> bool:
    """Test Prometheus metrics endpoint."""
    try:
        response = requests.get(f"{base_url}/metrics", timeout=10)
        if response.status_code == 200 and 'information_ratio' in response.text:
            print("✅ Metrics endpoint passed")
            return True
        else:
            print("❌ Metrics endpoint failed")
            return False
    except Exception as e:
        print(f"❌ Metrics endpoint error: {e}")
        return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--endpoint', required=True)
    parser.add_argument('--api-key', required=True)
    parser.add_argument('--max-retries', type=int, default=5)
    args = parser.parse_args()

    print(f"Running smoke tests against {args.endpoint}...")

    # Retry logic for deployment warm-up
    for i in range(args.max_retries):
        print(f"\nAttempt {i+1}/{args.max_retries}")

        all_passed = True

        all_passed &= test_health_endpoint(args.endpoint)
        all_passed &= test_prediction_endpoint(args.endpoint, args.api_key)
        all_passed &= test_metrics_endpoint(args.endpoint)

        if all_passed:
            print("\n✅ All smoke tests passed!")
            sys.exit(0)

        if i < args.max_retries - 1:
            print(f"Waiting 10 seconds before retry...")
            time.sleep(10)

    print("\n❌ Smoke tests failed after all retries")
    sys.exit(1)


if __name__ == '__main__':
    main()
```

---

## 5. Environment Protection Rules

Configure in GitHub Settings:

```yaml
# .github/environments/staging.yml
name: staging
protection_rules:
  - type: required_reviewers
    reviewers: 1
  - type: wait_timer
    wait_timer: 0
  - type: deployment_branch_policy
    protected_branches_only: true

# .github/environments/production.yml
name: production
protection_rules:
  - type: required_reviewers
    reviewers: 2
  - type: wait_timer
    wait_timer: 600  # 10 minute cool-down
  - type: deployment_branch_policy
    custom_branches:
      - main
      - 'release/**'
  - type: prevent_self_review
```

---

## 6. PR Template

```markdown
# .github/pull_request_template.md

## Description
Brief description of the changes

## Asset Classes Affected
- [ ] CRYPTO
- [ ] FX
- [ ] EQUITIES
- [ ] COMMODITIES
- [ ] BONDS

## Testing
- [ ] Unit tests pass (`pytest tests/`)
- [ ] Backtest sanity check passes (1-month walk-forward)
- [ ] Integration tests pass
- [ ] Smoke tests pass on staging

## Performance Impact
- Sharpe ratio: <!-- before/after -->
- Max drawdown: <!-- before/after -->
- Win rate: <!-- before/after -->

## Risk Considerations
- [ ] No increase in max drawdown
- [ ] Edge metrics monitored
- [ ] Feature drift checked

## Deployment Notes
- [ ] Database migration required
- [ ] New environment variables added
- [ ] Configuration changes required
```

---

## Summary

| Stage | Purpose | Duration | Gate |
|-------|---------|----------|------|
| Lint & Format | Code quality | 2 min | Must pass |
| Unit Tests | Functionality | 5 min | ≥80% coverage |
| Integration Tests | Service integration | 5 min | Must pass |
| Backtest Validation | Performance sanity | 30 min | Sharpe ≥0.5, DD ≤25% |
| Model Validation | Production readiness | 5 min | Sharpe ≥1.0, IR ≥0.5 |
| Security Scan | Vulnerability check | 5 min | No CRITICAL findings |
| Deploy Staging | Integration testing | 10 min | Smoke tests pass |
| Deploy Production | Live deployment | 10 min | Manual approval |

**Total CI/CD Time:** ~72 minutes with parallel execution
**Production Deployment:** Manual approval required after staging validation
