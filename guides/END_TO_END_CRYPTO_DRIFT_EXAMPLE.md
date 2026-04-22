# End-to-End Example: Crypto Drift Detection → Model Retraining → Registration

**Date:** 2026-04-22
**Scope:** Complete walkthrough of crypto asset class pipeline
**Tools:** River (ADWIN), Kafka, TimescaleDB, Optuna, MLflow, Prefect

---

## Overview

This example demonstrates a complete drift-to-deployment pipeline for the **CRYPTO** asset class. The same pattern applies to FX, equities, commodities, and bonds with asset-specific thresholds.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                     END-TO-END FLOW DIAGRAM                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  Step 1          Step 2           Step 3           Step 4         Step 5   │
│  Data Ingestion → Feature Eng →  Drift Detect →  Retrain Model →  Register  │
│                                                                              │
│  ┌──────────┐   ┌──────────┐    ┌──────────┐    ┌──────────┐   ┌──────────┐ │
│  │ Binance  │──▶│ TA-Lib   │───▶│ River    │───▶│ Optuna   │──▶│ MLflow   │ │
│  │ API      │   │ Features │    │ ADWIN    │    │ LightGBM │   │ Registry │ │
│  └──────────┘   └──────────┘    └──────────┘    └──────────┘   └──────────┘ │
│        │              │                │                │              │      │
│        │              │                │                │              │      │
│       Kafka      TimescaleDB    Prometheus      Prefect       Prometheus │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Step 1: Data Ingestion (TwelveData/CCXT → Kafka)

### 1.1 Configuration

```python
# config/crypto_ingestion.yml
asset_class: CRYPTO
symbols:
  - BTC/USDT
  - ETH/USDT
  - ADA/USDT
  - SOL/USDT

# Source: CCXT (Binance)
data_source:
  exchange: binance
  timeframe: 1h          # 1-hour bars
  lookback_days: 90      # 90 days of history

# Kafka output
kafka:
  bootstrap_servers: kafka:29092
  topic: features-crypto
  compression: lz4
```

### 1.2 Ingestion Script

```python
# services/data_ingestion/crypto_ingestor.py
import ccxt
import pandas as pd
from kafka import KafkaProducer
import json
from datetime import datetime, timedelta


def ingest_crypto_data(symbol: str, timeframe: str = '1h', limit: int = 2000):
    """
    Fetch crypto OHLCV from Binance and publish to Kafka.
    """
    exchange = ccxt.binance({'enableRateLimit': True})

    # Fetch OHLCV
    ohlcv = exchange.fetch_ohlcv(symbol, timeframe, limit=limit)

    # Convert to DataFrame
    df = pd.DataFrame(
        ohlcv,
        columns=['timestamp', 'open', 'high', 'low', 'close', 'volume']
    )
    df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
    df['symbol'] = symbol
    df['asset_class'] = 'CRYPTO'

    return df


def publish_to_kafka(df: pd.DataFrame, topic: str = 'features-crypto'):
    """Publish raw data to Kafka for feature engineering."""
    producer = KafkaProducer(
        bootstrap_servers='kafka:29092',
        value_serializer=lambda v: json.dumps(v, default=str).encode('utf-8'),
        compression_type='lz4'
    )

    for _, row in df.iterrows():
        message = {
            'timestamp': row['timestamp'].isoformat(),
            'symbol': row['symbol'],
            'asset_class': row['asset_class'],
            'open': float(row['open']),
            'high': float(row['high']),
            'low': float(row['low']),
            'close': float(row['close']),
            'volume': float(row['volume'])
        }
        producer.send(topic, message)

    producer.flush()
    producer.close()
    print(f"Published {len(df)} records to {topic}")


# Run ingestion
if __name__ == '__main__':
    for symbol in ['BTC/USDT', 'ETH/USDT']:
        df = ingest_crypto_data(symbol)
        publish_to_kafka(df)
```

---

## Step 2: Feature Engineering (TA-Lib + tsfresh → TimescaleDB)

### 2.1 Feature Configuration

```yaml
# config/crypto_features.yml
asset_class: CRYPTO
features:
  # TA-Lib indicators
  technical:
    - indicator: EMA
      periods: [9, 20, 50]
    - indicator: RSI
      period: 14
    - indicator: MACD
      fast: 12
      slow: 26
      signal: 9
    - indicator: BBANDS
      period: 20
      dev: 2
    - indicator: ATR
      period: 14
    - indicator: ADX
      period: 14

  # tsfresh features
  timeseries:
    - feature: mean
    - feature: std
    - feature: skew
    - feature: kurtosis
    - feature: trend
      window: 100
    - feature: seasonality
      period: 24  # 24h seasonality for crypto

# Store in TimescaleDB
database:
  host: timescaledb
  port: 5432
  database: feature_store
  table: crypto_features
```

### 2.2 Feature Engineering Script

```python
# services/feature_engine/crypto_features.py
import pandas as pd
import numpy as np
import talib
from tsfresh import extract_features
from tsfresh.feature_extraction import MinimalFCParameters
import psycopg2
from datetime import datetime


def calculate_technical_features(df: pd.DataFrame) -> pd.DataFrame:
    """Calculate TA-Lib technical indicators."""
    features = df.copy()

    # EMAs
    for period in [9, 20, 50]:
        features[f'ema_{period}'] = talib.EMA(df['close'], timeperiod=period)

    # RSI
    features['rsi_14'] = talib.RSI(df['close'], timeperiod=14)

    # MACD
    macd, macd_signal, macd_hist = talib.MACD(
        df['close'], fastperiod=12, slowperiod=26, signalperiod=9
    )
    features['macd'] = macd
    features['macd_signal'] = macd_signal
    features['macd_hist'] = macd_hist

    # Bollinger Bands
    upper, middle, lower = talib.BBANDS(df['close'], timeperiod=20, nbdevup=2, nbdevdn=2)
    features['bb_upper'] = upper
    features['bb_middle'] = middle
    features['bb_lower'] = lower
    features['bb_width'] = (upper - lower) / middle

    # ATR
    features['atr_14'] = talib.ATR(df['high'], df['low'], df['close'], timeperiod=14)

    # ADX
    features['adx_14'] = talib.ADX(df['high'], df['low'], df['close'], timeperiod=14)

    # Price-based features
    features['returns'] = df['close'].pct_change()
    features['volatility'] = features['returns'].rolling(20).std() * np.sqrt(365)

    return features.dropna()


def calculate_tsfresh_features(df: pd.DataFrame) -> pd.DataFrame:
    """Calculate tsfresh time-series features."""
    # Prepare data for tsfresh
    df['id'] = df['symbol']
    df['time'] = range(len(df))

    # Extract features
    extracted = extract_features(
        df[['id', 'time', 'close', 'volume']],
        column_id='id',
        column_sort='time',
        default_fc_parameters=MinimalFCParameters(),
        disable_progressbar=True
    )

    return extracted


def store_features(df: pd.DataFrame, symbol: str):
    """Store features in TimescaleDB."""
    conn = psycopg2.connect(
        host='timescaledb',
        port=5432,
        database='feature_store',
        user='drift_user',
        password='drift_password'
    )

    cursor = conn.cursor()

    # Create hypertable if not exists
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS crypto_features (
            timestamp TIMESTAMPTZ NOT NULL,
            symbol TEXT,
            asset_class TEXT,
            close DOUBLE PRECISION,
            ema_9 DOUBLE PRECISION,
            ema_20 DOUBLE PRECISION,
            ema_50 DOUBLE PRECISION,
            rsi_14 DOUBLE PRECISION,
            macd DOUBLE PRECISION,
            macd_signal DOUBLE PRECISION,
            bb_width DOUBLE PRECISION,
            atr_14 DOUBLE PRECISION,
            adx_14 DOUBLE PRECISION,
            returns DOUBLE PRECISION,
            volatility DOUBLE PRECISION,
            PRIMARY KEY (timestamp, symbol)
        );
        SELECT create_hypertable('crypto_features', 'timestamp', if_not_exists =&gt; TRUE);
    """)

    # Insert data
    for _, row in df.iterrows():
        cursor.execute("""
            INSERT INTO crypto_features
            (timestamp, symbol, asset_class, close, ema_9, ema_20, ema_50,
             rsi_14, macd, macd_signal, bb_width, atr_14, adx_14, returns, volatility)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (timestamp, symbol) DO UPDATE SET
                close = EXCLUDED.close,
                ema_9 = EXCLUDED.ema_9,
                ema_20 = EXCLUDED.ema_20,
                ema_50 = EXCLUDED.ema_50,
                rsi_14 = EXCLUDED.rsi_14,
                macd = EXCLUDED.macd,
                macd_signal = EXCLUDED.macd_signal,
                bb_width = EXCLUDED.bb_width,
                atr_14 = EXCLUDED.atr_14,
                adx_14 = EXCLUDED.adx_14,
                returns = EXCLUDED.returns,
                volatility = EXCLUDED.volatility;
        """, (
            row['timestamp'], symbol, 'CRYPTO', row['close'],
            row['ema_9'], row['ema_20'], row['ema_50'],
            row['rsi_14'], row['macd'], row['macd_signal'],
            row['bb_width'], row['atr_14'], row['adx_14'],
            row['returns'], row['volatility']
        ))

    conn.commit()
    cursor.close()
    conn.close()
    print(f"Stored {len(df)} feature rows for {symbol}")


# Process features from Kafka
if __name__ == '__main__':
    from kafka import KafkaConsumer
    import json

    consumer = KafkaConsumer(
        'features-crypto',
        bootstrap_servers='kafka:29092',
        value_deserializer=lambda m: json.loads(m.decode('utf-8')),
        group_id='feature-engine-group'
    )

    buffer = []
    current_symbol = None

    for message in consumer:
        data = message.value
        symbol = data['symbol']

        if current_symbol is None:
            current_symbol = symbol

        if symbol != current_symbol and len(buffer) > 0:
            # Process accumulated data
            df = pd.DataFrame(buffer)
            features = calculate_technical_features(df)
            store_features(features, current_symbol)
            buffer = []
            current_symbol = symbol

        buffer.append(data)

        # Process every 100 records
        if len(buffer) >= 100:
            df = pd.DataFrame(buffer)
            features = calculate_technical_features(df)
            store_features(features, current_symbol)
            buffer = []
```

---

## Step 3: Drift Detection (River ADWIN → Prometheus)

### 3.1 Drift Detection Configuration

```python
# config/drift_crypto.yml
asset_class: CRYPTO
drift_detector:
  algorithm: ADWIN  # River library
  delta: 0.002      # Sensitivity (lower = more sensitive)
  grace_period: 30  # Minimum samples before drift detection

# Asset-specific thresholds (higher threshold for crypto volatility)
thresholds:
  CRYPTO: 0.08      # 8% change triggers drift
  FX: 0.03          # 3% for FX
  EQUITIES: 0.05    # 5% for equities
  COMMODITIES: 0.06 # 6% for commodities
  BONDS: 0.02       # 2% for bonds

# Features to monitor
features:
  - volatility
  - rsi_14
  - macd_hist
  - bb_width

# Prometheus metrics
prometheus:
  pushgateway: http://pushgateway:9091
  interval: 30      # Push every 30 seconds

# Alerting
alerting:
  webhook: http://alertmanager:9093
  severity_threshold: 0.1  # 10% = CRITICAL alert
```

### 3.2 Drift Detection Script (River)

```python
# services/drift_detection/crypto_drift_detector.py
import river
from river.drift import ADWIN
import pandas as pd
import psycopg2
from prometheus_client import Gauge, Counter, pushadd_to_gateway
import time
from datetime import datetime
import requests


class CryptoDriftDetector:
    """
    River ADWIN-based drift detection for crypto features.
    Publishes drift scores to Prometheus.
    """

    def __init__(self, delta: float = 0.002):
        self.asset_class = 'CRYPTO'
        self.threshold = 0.08  # 8% for crypto
        self.detectors = {}
        self.baselines = {}

        # Initialize ADWIN detectors for each feature
        self.features = ['volatility', 'rsi_14', 'macd_hist', 'bb_width']
        for feature in self.features:
            self.detectors[feature] = ADWIN(delta=delta)

        # Prometheus metrics
        self.drift_score_gauge = Gauge(
            'feature_drift_score',
            'Feature drift detection score',
            ['asset_class', 'feature', 'symbol']
        )
        self.drift_detected_counter = Counter(
            'drift_detected_total',
            'Total drift detections',
            ['asset_class', 'feature']
        )

    def load_baseline(self, symbol: str, days: int = 30):
        """Load training baseline from TimescaleDB."""
        conn = psycopg2.connect(
            host='timescaledb',
            port=5432,
            database='feature_store',
            user='drift_user',
            password='drift_password'
        )

        cursor = conn.cursor()
        cursor.execute("""
            SELECT timestamp, volatility, rsi_14, macd_hist, bb_width
            FROM crypto_features
            WHERE symbol = %s
              AND timestamp >= NOW() - INTERVAL '%s days'
            ORDER BY timestamp;
        """, (symbol, days))

        rows = cursor.fetchall()
        conn.close()

        if rows:
            df = pd.DataFrame(rows, columns=['timestamp'] + self.features)
            self.baselines[symbol] = df

            # Initialize detectors with baseline
            for feature in self.features:
                for value in df[feature].dropna():
                    self.detectors[feature].update(value)

        print(f"Loaded {len(rows)} baseline records for {symbol}")

    def detect_drift(self, symbol: str, new_data: pd.DataFrame) -> dict:
        """
        Detect drift in new data.
        Returns dict with drift scores and alerts.
        """
        results = {
            'symbol': symbol,
            'asset_class': self.asset_class,
            'timestamp': datetime.now().isoformat(),
            'drift_detected': False,
            'drifted_features': [],
            'drift_scores': {}
        }

        for feature in self.features:
            if feature not in new_data.columns:
                continue

            adwin = self.detectors[feature]

            for value in new_data[feature].dropna():
                adwin.update(value)

                if adwin.drift_detected:
                    results['drift_detected'] = True
                    results['drifted_features'].append(feature)
                    self.drift_detected_counter.labels(
                        asset_class=self.asset_class,
                        feature=feature
                    ).inc()

            # Calculate drift score (0-1, higher = more drift)
            if feature in self.baselines.get(symbol, {}).columns:
                baseline_mean = self.baselines[symbol][feature].mean()
                current_mean = new_data[feature].mean()

                if baseline_mean != 0:
                    drift_score = abs(current_mean - baseline_mean) / abs(baseline_mean)
                else:
                    drift_score = abs(current_mean)

                results['drift_scores'][feature] = drift_score

                # Update Prometheus gauge
                self.drift_score_gauge.labels(
                    asset_class=self.asset_class,
                    feature=feature,
                    symbol=symbol
                ).set(drift_score)

        return results

    def push_metrics(self):
        """Push metrics to Prometheus Pushgateway."""
        pushadd_to_gateway(
            'pushgateway:9091',
            job='crypto_drift_detector',
            registry=self.drift_score_gauge._registry
        )

    def trigger_alert(self, results: dict):
        """Trigger alert if drift detected."""
        if not results['drift_detected']:
            return

        # Calculate overall drift score
        max_drift = max(results['drift_scores'].values()) if results['drift_scores'] else 0

        alert_payload = {
            'status': 'firing',
            'labels': {
                'alertname': 'FeatureDriftDetected',
                'severity': 'critical' if max_drift > 0.1 else 'warning',
                'asset_class': self.asset_class,
                'symbol': results['symbol']
            },
            'annotations': {
                'summary': f"Feature drift detected in {results['symbol']}",
                'description': f"Drifted features: {', '.join(results['drifted_features'])}",
                'drift_scores': str(results['drift_scores'])
            }
        }

        try:
            requests.post('http://alertmanager:9093', json=alert_payload)
            print(f"Alert sent for {results['symbol']}: {results['drifted_features']}")
        except Exception as e:
            print(f"Failed to send alert: {e}")


# Run drift detection service
if __name__ == '__main__':
    detector = CryptoDriftDetector(delta=0.002)

    # Load baselines for all symbols
    symbols = ['BTC/USDT', 'ETH/USDT', 'ADA/USDT', 'SOL/USDT']
    for symbol in symbols:
        detector.load_baseline(symbol, days=30)

    # Poll for new data
    while True:
        conn = psycopg2.connect(
            host='timescaledb',
            port=5432,
            database='feature_store',
            user='drift_user',
            password='drift_password'
        )

        cursor = conn.cursor()
        cursor.execute("""
            SELECT symbol, timestamp, volatility, rsi_14, macd_hist, bb_width
            FROM crypto_features
            WHERE timestamp >= NOW() - INTERVAL '1 hour'
            ORDER BY timestamp;
        """)

        rows = cursor.fetchall()
        conn.close()

        if rows:
            df = pd.DataFrame(rows, columns=['symbol', 'timestamp'] + detector.features)

            for symbol in df['symbol'].unique():
                symbol_data = df[df['symbol'] == symbol]
                results = detector.detect_drift(symbol, symbol_data)

                if results['drift_detected']:
                    detector.trigger_alert(results)
                    print(f"Drift detected: {results}")

        # Push metrics every 30 seconds
        detector.push_metrics()

        time.sleep(30)
```

---

## Step 4: Model Retraining (Optuna → LightGBM)

### 4.1 Trigger Retraining Workflow (Prefect)

```python
# flows/retrain_crypto_model.py
from prefect import flow, task
from prefect.task_runners import ConcurrentTaskRunner
import optuna
import mlflow
import lightgbm as lgb
import pandas as pd
import psycopg2
from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import accuracy_score, log_loss
import numpy as np


@task
def fetch_training_data(symbol: str, lookback_days: int = 90):
    """Fetch features from TimescaleDB."""
    conn = psycopg2.connect(
        host='timescaledb',
        port=5432,
        database='feature_store',
        user='drift_user',
        password='drift_password'
    )

    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM crypto_features
        WHERE symbol = %s
          AND timestamp >= NOW() - INTERVAL '%s days'
        ORDER BY timestamp;
    """, (symbol, lookback_days))

    columns = [desc[0] for desc in cursor.description]
    rows = cursor.fetchall()
    conn.close()

    df = pd.DataFrame(rows, columns=columns)
    return df


@task
def create_labels(df: pd.DataFrame) -> pd.DataFrame:
    """
    Triple-barrier labeling (mlfinlab concept).
    Label based on future returns.
    """
    # Future returns (next 6 hours)
    df['future_return'] = df['close'].shift(-6) / df['close'] - 1

    # Triple barrier logic
    df['label'] = 0  # Hold
    df.loc[df['future_return'] > 0.02, 'label'] = 1  # Long (2% profit)
    df.loc[df['future_return'] < -0.02, 'label'] = -1  # Short (2% loss)

    return df.dropna()


@task
def objective(trial, X_train, y_train, X_val, y_val):
    """Optuna objective for LightGBM hyperparameters."""
    params = {
        'objective': 'multiclass',
        'num_class': 3,
        'metric': 'multi_logloss',
        'boosting_type': 'gbdt',
        'num_leaves': trial.suggest_int('num_leaves', 20, 150),
        'learning_rate': trial.suggest_float('learning_rate', 0.01, 0.3, log=True),
        'feature_fraction': trial.suggest_float('feature_fraction', 0.4, 1.0),
        'bagging_fraction': trial.suggest_float('bagging_fraction', 0.4, 1.0),
        'bagging_freq': trial.suggest_int('bagging_freq', 1, 7),
        'min_child_samples': trial.suggest_int('min_child_samples', 5, 100),
        'verbose': -1
    }

    model = lgb.train(
        params,
        lgb.Dataset(X_train, label=y_train),
        valid_sets=[lgb.Dataset(X_val, label=y_val)],
        num_boost_round=1000,
        callbacks=[lgb.early_stopping(50)]
    )

    preds = model.predict(X_val)
    pred_labels = np.argmax(preds, axis=1)

    # Prune if poor performance
    accuracy = accuracy_score(y_val, pred_labels)
    if trial.should_prune() or accuracy < 0.45:
        raise optuna.TrialPruned()

    return accuracy


@task
def train_model(symbol: str, data: pd.DataFrame, n_trials: int = 100):
    """Train model with Optuna hyperparameter tuning."""
    # Prepare features
    feature_cols = ['ema_9', 'ema_20', 'ema_50', 'rsi_14', 'macd',
                    'macd_signal', 'bb_width', 'atr_14', 'adx_14', 'volatility']

    X = data[feature_cols].fillna(0)
    y = data['label'] + 1  # Shift to 0,1,2

    # Time-series split (purged CV concept)
    tscv = TimeSeriesSplit(n_splits=5)
    train_idx, val_idx = list(tscv.split(X))[-1]

    X_train, X_val = X.iloc[train_idx], X.iloc[val_idx]
    y_train, y_val = y.iloc[train_idx], y.iloc[val_idx]

    # Optuna study
    study = optuna.create_study(
        direction='maximize',
        pruner=optuna.pruners.MedianPruner()
    )

    study.optimize(
        lambda trial: objective(trial, X_train, y_train, X_val, y_val),
        n_trials=n_trials,
        show_progress_bar=True
    )

    print(f"Best trial: {study.best_trial.value:.4f} accuracy")
    print(f"Best params: {study.best_params}")

    # Train final model with best params
    best_params = {
        'objective': 'multiclass',
        'num_class': 3,
        'metric': 'multi_logloss',
        'verbose': -1,
        **study.best_params
    }

    final_model = lgb.train(
        best_params,
        lgb.Dataset(X_train, label=y_train),
        num_boost_round=1000
    )

    # Evaluate
    preds = final_model.predict(X_val)
    pred_labels = np.argmax(preds, axis=1)
    accuracy = accuracy_score(y_val, pred_labels)

    return final_model, study.best_params, accuracy


@task
def register_model(symbol: str, model, params: dict, accuracy: float):
    """Register model in MLflow."""
    mlflow.set_tracking_uri('http://mlflow:5000')
    mlflow.set_experiment('crypto_prediction')

    with mlflow.start_run(run_name=f"{symbol}_retrain_{datetime.now().strftime('%Y%m%d')}"):
        # Log parameters
        mlflow.log_params(params)

        # Log metrics
        mlflow.log_metric('accuracy', accuracy)

        # Log model
        mlflow.lightgbm.log_model(
            model,
            artifact_path='model',
            registered_model_name=f"{symbol.replace('/', '_')}_predictor"
        )

        # Tag as production candidate if accuracy > threshold
        if accuracy > 0.55:
            mlflow.set_tag('status', 'production_candidate')
            mlflow.set_tag('asset_class', 'CRYPTO')
            mlflow.set_tag('symbol', symbol)

    print(f"Model registered for {symbol}: accuracy={accuracy:.4f}")


@flow(name="retrain_crypto_model", task_runner=ConcurrentTaskRunner())
def retrain_crypto_model_flow(symbol: str = 'BTC/USDT', n_trials: int = 100):
    """
    Prefect flow: Retrain crypto model after drift detection.
    Triggered by drift alert.
    """
    # Fetch data
    data = fetch_training_data(symbol)

    # Create labels
    labeled_data = create_labels(data)

    # Train with Optuna
    model, params, accuracy = train_model(symbol, labeled_data, n_trials)

    # Register
    register_model(symbol, model, params, accuracy)

    return {'symbol': symbol, 'accuracy': accuracy, 'status': 'success'}


# Run flow (typically triggered by Prefect scheduler or drift alert)
if __name__ == '__main__':
    from datetime import datetime
    retrain_crypto_model_flow(symbol='BTC/USDT', n_trials=50)
```

### 4.2 Prefect Deployment

```bash
# Deploy flow to Prefect
prefect deployment build flows/retrain_crypto_model.py:retrain_crypto_model_flow \
    --name crypto-retrain \
    --pool drift-pool \
    --cron "0 */6 * * *"  # Run every 6 hours

# Apply deployment
prefect deployment apply retrain_crypto_model_flow-deployment.yaml

# Trigger manually (or from drift alert)
prefect deployment run retrain_crypto_model_flow/crypto-retrain
```

---

## Step 5: Model Registration (MLflow)

### 5.1 Model Registry Configuration

```python
# config/mlflow_registry.yml
tracking_uri: http://mlflow:5000
experiment_name: crypto_prediction
registered_models:
  BTC_USDT_predictor:
    description: "BTC/USDT prediction model"
    tags:
      asset_class: CRYPTO
      symbol: BTC/USDT
      model_type: LightGBM

  ETH_USDT_predictor:
    description: "ETH/USDT prediction model"
    tags:
      asset_class: CRYPTO
      symbol: ETH/USDT
      model_type: LightGBM

# Promotion criteria
promotion:
  min_accuracy: 0.55
  min_sharpe: 1.0
  comparison_window: 7  # days
```

### 5.2 Model Serving

```python
# services/inference/crypto_model_server.py
import mlflow
import pandas as pd
from flask import Flask, request, jsonify
import numpy as np

app = Flask(__name__)

# Load production models
models = {}
mlflow.set_tracking_uri('http://mlflow:5000')

def load_production_model(symbol: str):
    """Load latest production model from MLflow."""
    model_name = f"{symbol.replace('/', '_')}_predictor"

    # Get latest production version
    client = mlflow.tracking.MlflowClient()
    versions = client.get_latest_versions(model_name, stages=['Production'])

    if versions:
        model_uri = f"models:/{model_name}/Production"
        model = mlflow.pyfunc.load_model(model_uri)
        return model

    return None


@app.route('/predict', methods=['POST'])
def predict():
    """Prediction endpoint."""
    data = request.json
    symbol = data['symbol']
    features = data['features']

    if symbol not in models:
        models[symbol] = load_production_model(symbol)

    if models[symbol] is None:
        return jsonify({'error': 'Model not found'}), 404

    # Predict
    X = pd.DataFrame([features])
    prediction = models[symbol].predict(X)

    return jsonify({
        'symbol': symbol,
        'prediction': prediction.tolist(),
        'model_version': 'Production'
    })


@app.route('/health', methods=['GET'])
def health():
    """Health check."""
    return jsonify({'status': 'healthy'})


if __name__ == '__main__':
    # Pre-load models
    for symbol in ['BTC/USDT', 'ETH/USDT', 'ADA/USDT', 'SOL/USDT']:
        models[symbol] = load_production_model(symbol)

    app.run(host='0.0.0.0', port=8000)
```

---

## Complete Pipeline Execution

### Start the stack:

```bash
# 1. Start all services
docker-compose -f docker-compose-kafka-prometheus-drift.yml up -d

# 2. Verify services are running
docker-compose ps

# 3. Check Kafka topics
docker exec drift_kafka kafka-topics --bootstrap-server localhost:9092 --list

# 4. Access Grafana
open http://localhost:3000  # admin/admin

# 5. Access MLflow
open http://localhost:5000

# 6. Access Prefect
open http://localhost:4200
```

### Trigger end-to-end:

```bash
# 1. Start data ingestion
python services/data_ingestion/crypto_ingestor.py

# 2. Start feature engineering
python services/feature_engine/crypto_features.py

# 3. Start drift detection
python services/drift_detection/crypto_drift_detector.py

# 4. Trigger retraining (on drift or scheduled)
prefect deployment run retrain_crypto_model_flow/crypto-retrain

# 5. Test prediction
curl -X POST http://localhost:8000/predict \
  -H "Content-Type: application/json" \
  -d '{
    "symbol": "BTC/USDT",
    "features": {
      "ema_9": 65000,
      "ema_20": 64000,
      "rsi_14": 65,
      "macd": 150,
      "volatility": 0.45
    }
  }'
```

---

## Monitoring in Grafana

### Dashboard Panels to Add:

1. **Drift Score Time Series**
   - Query: `feature_drift_score{asset_class="CRYPTO"}`
   - Alert threshold: > 0.08

2. **Model Accuracy Trend**
   - Query: `mlflow_metrics_accuracy{asset_class="CRYPTO"}`

3. **Training Trigger Counter**
   - Query: `rate(drift_detected_total{asset_class="CRYPTO"}[1h])`

4. **Feature Distribution Heatmap**
   - Query: `crypto_features` (from TimescaleDB)

5. **Pipeline Latency**
   - Query: `prefect_flow_run_duration_seconds{flow_name="retrain_crypto_model"}`

---

## Summary: Libraries Used

| Step | Library | Purpose |
|------|---------|---------|
| Data Ingestion | CCXT | Binance API access |
| Messaging | confluent-kafka-python | Feature streaming |
| Feature Store | TimescaleDB | Time-series feature storage |
| Feature Eng | TA-Lib, tsfresh | Technical indicators |
| Drift Detection | River (ADWIN) | Real-time drift detection |
| Orchestration | Prefect | Workflow DAG execution |
| Hyperparameter | Optuna | Model optimization |
| Modeling | LightGBM | Gradient boosting classifier |
| Registry | MLflow | Model versioning |
| Monitoring | Prometheus + Grafana | Metrics and alerts |

---

## References

- River ADWIN: https://riverml.xyz/latest/api/drift/ADWIN/
- Optuna: https://optuna.readthedocs.io/
- Prefect: https://docs.prefect.io/
- MLflow: https://mlflow.org/
- TimescaleDB: https://docs.timescale.com/
- Kafka: https://kafka.apache.org/
