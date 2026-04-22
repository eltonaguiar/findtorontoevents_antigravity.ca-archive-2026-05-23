# Library Configurations by Asset Class
## Specific Commands, Parameters & Usage Guide

### Executive Summary

Each library has dozens of parameters. This guide provides **pre-tuned configurations** optimized for:
- **Crypto**: High volatility, 24/7 trading, regime shifts
- **Forex**: Lower volatility, session-based, carry-sensitive
- **Equity**: Earnings-driven, market hours, sector rotation
- **Commodity**: Seasonal, supply-demand, inflation hedge

---

## 1. TSFRESH - Automated Feature Engineering

### Where to Use
**Pipeline Stage**: Feature extraction before edge detection
**Input**: OHLCV data per symbol
**Output**: 800+ statistical features

### Why Asset-Class Specific?
Different assets have different temporal patterns:
- Crypto: High-frequency patterns matter (hourly features)
- Forex: Session patterns matter (Asian/London/NY)
- Equity: Earnings cycles matter (quarterly patterns)
- Commodity: Seasonality matters (harvest cycles)

### Configurations

#### CRYPTO (BTC, ETH, SOL)
```python
from tsfresh import extract_features
from tsfresh.feature_extraction import ComprehensiveFCParameters, MinimalFCParameters
from tsfresh.utilities.dataframe_functions import impute

# Crypto: Use comprehensive features (high volatility = rich patterns)
# Focus on: volatility, trend, momentum

crypto_fc_params = {
    "volatility": ["std", "var", "variation_coefficient"],
    "trend": ["linear_trend", "augmented_dickey_fuller", "kendall_tau"],
    "momentum": ["abs_energy", "absolute_sum_of_changes", "mean_change"],
    "peaks": ["number_peaks", "mean_n_absolute_max", "binned_entropy"],
    "complexity": ["c3", "cid_ce", "symmetry_looking"],
    "autocorr": ["autocorrelation", "partial_autocorrelation"],
}

# Extract features
crypto_features = extract_features(
    df.reset_index(),  # Your crypto OHLCV
    column_id="symbol",
    column_sort="timestamp",
    column_value="close",
    default_fc_parameters=crypto_fc_params,
    n_jobs=4,  # Parallel processing
    disable_progressbar=False,
)

# Handle NaN/inf (common in crypto due to volatility)
crypto_features = impute(crypto_features)

# WHY: Crypto has strong momentum and volatility clustering
# These features capture: trend strength, volatility regimes, momentum shifts
```

#### FOREX (EURUSD, GBPUSD, USDJPY)
```python
# Forex: Focus on session patterns and mean reversion
# Lower volatility = different patterns than crypto

forex_fc_params = {
    "mean": ["mean", "median", "standard_deviation"],
    "session": ["time_reversal_asymmetry_statistic", "linear_trend"],
    "cycles": ["autocorrelation", "partial_autocorrelation", "c3"],
    "stability": ["variance", "skewness", "kurtosis"],
    "range": ["max", "min", "quantile", "range_count"],
}

forex_features = extract_features(
    df.reset_index(),
    column_id="symbol",
    column_sort="timestamp",
    column_value="close",
    default_fc_parameters=forex_fc_params,
    n_jobs=4,
)

forex_features = impute(forex_features)

# WHY: Forex mean-reverts more than crypto
# These features capture: session momentum, cyclical patterns, stability
```

#### EQUITY (AAPL, MSFT, SPY)
```python
# Equity: Focus on trend, earnings cycles, volume patterns

equity_fc_params = {
    "trend": ["linear_trend", "augmented_dickey_fuller", "kendall_tau"],
    "volume": ["abs_energy", "absolute_sum_of_changes"],  # If volume data
    "cycles": ["autocorrelation", "partial_autocorrelation"],
    "momentum": ["mean_change", "mean_abs_change"],
    "volatility": ["std", "var", "skewness", "kurtosis"],
    "peaks": ["number_peaks", "mean_n_absolute_max"],
}

equity_features = extract_features(
    df.reset_index(),
    column_id="symbol",
    column_sort="timestamp",
    column_value="close",
    default_fc_parameters=equity_fc_params,
    n_jobs=4,
)

equity_features = impute(equity_features)

# WHY: Equities trend more than forex
# These features capture: trend strength, earnings momentum, volume confirmation
```

#### COMMODITY (GC, CL, ZW)
```python
# Commodity: Focus on seasonality, supply-demand shocks

commodity_fc_params = {
    "seasonal": ["autocorrelation", "partial_autocorrelation", "c3"],
    "shocks": ["abs_energy", "absolute_sum_of_changes", "max"],
    "trend": ["linear_trend", "mean_change"],
    "volatility": ["std", "var", "binned_entropy"],
    "cycles": ["number_peaks", "mean_n_absolute_max"],
}

commodity_features = extract_features(
    df.reset_index(),
    column_id="symbol",
    column_sort="timestamp",
    column_value="close",
    default_fc_parameters=commodity_fc_params,
    n_jobs=4,
)

commodity_features = impute(commodity_features)

# WHY: Commodities have strong seasonal patterns
# These features capture: seasonal cycles, supply shocks, trend persistence
```

---

## 2. INTERPRET - Model Explainability

### Where to Use
**Pipeline Stage**: After training edge detection model
**Input**: Trained model + test data
**Output**: Feature importance + local explanations

### Why Asset-Class Specific?
Different assets rely on different features:
- Crypto: Momentum features matter most
- Forex: Mean reversion features matter most
- Equity: Trend features matter most
- Commodity: Seasonal features matter most

### Configurations

#### All Asset Classes (General Setup)
```python
from interpret.glassbox import ExplainableBoostingClassifier, LogisticRegression
from interpret import show
from interpret.perf import ROC

# Use EBM (Explainable Boosting Machine) - best accuracy + interpretability
# Replace your current edge detection model with this:

def train_interpretable_edge_detector(X_train, y_train, X_test, y_test, asset_class):
    """
    Train interpretable model for edge detection.
    
    WHY EBM:
    - As accurate as Random Forest/XGBoost
    - Fully interpretable
    - Shows feature interactions
    - No black box
    """
    
    # Asset-class specific parameters
    if asset_class == "crypto":
        # Crypto: More complex patterns, allow more interactions
        ebm = ExplainableBoostingClassifier(
            max_bins=256,           # More bins for volatile data
            max_interaction_bins=32, # Capture feature interactions
            interactions=10,         # Top 10 interactions
            learning_rate=0.01,     # Slower learning (noisy data)
            max_rounds=5000,        # More rounds for convergence
            early_stopping_rounds=50,
            random_state=42,
        )
    elif asset_class == "forex":
        # Forex: Smoother patterns, fewer interactions
        ebm = ExplainableBoostingClassifier(
            max_bins=128,
            max_interaction_bins=16,
            interactions=5,
            learning_rate=0.02,
            max_rounds=3000,
            early_stopping_rounds=50,
            random_state=42,
        )
    elif asset_class == "equity":
        # Equity: Trend-focused
        ebm = ExplainableBoostingClassifier(
            max_bins=256,
            max_interaction_bins=32,
            interactions=10,
            learning_rate=0.01,
            max_rounds=5000,
            early_stopping_rounds=50,
            random_state=42,
        )
    else:  # commodity
        # Commodity: Seasonal patterns
        ebm = ExplainableBoostingClassifier(
            max_bins=128,
            max_interaction_bins=16,
            interactions=8,
            learning_rate=0.015,
            max_rounds=4000,
            early_stopping_rounds=50,
            random_state=42,
        )
    
    # Train
    ebm.fit(X_train, y_train)
    
    # Global explanation (feature importance)
    global_explanation = ebm.explain_global()
    show(global_explanation)
    
    # Local explanation (individual predictions)
    local_explanation = ebm.explain_local(X_test[:5], y_test[:5])
    show(local_explanation)
    
    # Performance
    roc = ROC().explain_perf(ebm, X_test, y_test)
    show(roc)
    
    return ebm

# Usage per asset class:
# crypto_model = train_interpretable_edge_detector(X_train, y_train, X_test, y_test, "crypto")
# forex_model = train_interpretable_edge_detector(X_train, y_train, X_test, y_test, "forex")
```

### Understanding the Output

**Global Explanation** shows:
- Which features matter most (e.g., "close__abs_energy" = 0.15)
- Feature interactions (e.g., "rsi x volume" = 0.08)
- Direction of effect (positive/negative)

**Local Explanation** shows:
- Why THIS specific prediction was made
- Which features pushed it up/down
- Confidence level

**WHY this matters**: You can now debug WHY your edge detector failed on specific trades.

---

## 3. SKFORECAST - Time Series Forecasting

### Where to Use
**Pipeline Stage**: Walk-forward validation, multi-step forecasting
**Input**: Time series data
**Output**: Predictions + confidence intervals

### Why Asset-Class Specific?
Different assets need different forecast horizons:
- Crypto: Short-term (hours) due to volatility
- Forex: Medium-term (days) due to sessions
- Equity: Longer-term (days/weeks) due to trends
- Commodity: Seasonal (weeks/months)

### Configurations

#### CRYPTO - Short-term Forecasting
```python
from skforecast.ForecasterAutoreg import ForecasterAutoreg
from skforecast.ForecasterAutoregDirect import ForecasterAutoregDirect
from skforecast.model_selection import backtesting_forecaster
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_squared_error

def forecast_crypto_returns(series, steps=6):
    """
    Forecast crypto returns for next 6 hours.
    
    WHY 6 hours:
    - Crypto volatile, don't forecast too far
    - 6h = good balance of accuracy vs usefulness
    """
    
    # Use Direct forecaster for multi-step (more accurate for crypto)
    forecaster = ForecasterAutoregDirect(
        regressor=RandomForestRegressor(
            n_estimators=200,      # More trees (crypto noisy)
            max_depth=10,          # Limit depth (prevent overfitting)
            min_samples_split=20,  # Require more samples (reduce variance)
            random_state=42,
        ),
        lags=24,                  # Past 24 hours
        steps=steps,              # Forecast 6 hours ahead
    )
    
    # Walk-forward validation (CRITICAL - no data leakage)
    metric, predictions = backtesting_forecaster(
        forecaster=forecaster,
        y=series,
        steps=steps,
        metric=mean_squared_error,
        initial_train_size=int(len(series) * 0.8),  # 80% train
        refit=True,               # Refit on each fold
        verbose=True,
    )
    
    print(f"Crypto Forecast RMSE: {metric:.4f}")
    
    # Fit final model
    forecaster.fit(y=series)
    
    # Predict next 6 hours
    forecast = forecaster.predict(steps=steps)
    
    return forecast, metric

# WHY these parameters:
# - steps=6: Don't forecast too far in volatile crypto
# - lags=24: Use past 24 hours (1 day cycle)
# - refit=True: Update model as new data arrives
# - max_depth=10: Prevent overfitting to noise
```

#### FOREX - Medium-term Forecasting
```python
def forecast_forex_returns(series, steps=24):
    """
    Forecast forex returns for next 24 hours (1 day).
    
    WHY 24 hours:
    - Captures full session cycle (Asian -> London -> NY)
    - Forex less volatile than crypto
    """
    
    forecaster = ForecasterAutoreg(
        regressor=RandomForestRegressor(
            n_estimators=150,
            max_depth=15,          # Deeper (forex patterns more stable)
            min_samples_split=15,
            random_state=42,
        ),
        lags=48,                  # Past 48 hours (2 days)
    )
    
    metric, predictions = backtesting_forecaster(
        forecaster=forecaster,
        y=series,
        steps=steps,
        metric=mean_squared_error,
        initial_train_size=int(len(series) * 0.8),
        refit=True,
        verbose=True,
    )
    
    print(f"Forex Forecast RMSE: {metric:.4f}")
    
    forecaster.fit(y=series)
    forecast = forecaster.predict(steps=steps)
    
    return forecast, metric

# WHY these parameters:
# - steps=24: Full daily cycle
# - lags=48: 2-day lookback (session patterns)
# - max_depth=15: Forex more stable, can use deeper trees
```

#### EQUITY - Longer-term Forecasting
```python
def forecast_equity_returns(series, steps=5):
    """
    Forecast equity returns for next 5 days.
    
    WHY 5 days:
    - Weekly pattern (weekend effect)
    - Earnings cycles
    """
    
    forecaster = ForecasterAutoreg(
        regressor=RandomForestRegressor(
            n_estimators=200,
            max_depth=20,          # Even deeper (equity trends stable)
            min_samples_split=10,
            random_state=42,
        ),
        lags=20,                  # Past 20 days (1 month)
    )
    
    metric, predictions = backtesting_forecaster(
        forecaster=forecaster,
        y=series,
        steps=steps,
        metric=mean_squared_error,
        initial_train_size=int(len(series) * 0.8),
        refit=False,              # Don't refit (expensive for daily)
        verbose=True,
    )
    
    print(f"Equity Forecast RMSE: {metric:.4f}")
    
    forecaster.fit(y=series)
    forecast = forecaster.predict(steps=steps)
    
    return forecast, metric

# WHY these parameters:
# - steps=5: Weekly cycle
# - lags=20: Monthly patterns
# - max_depth=20: Equity trends persistent
# - refit=False: Daily data, refitting expensive
```

#### COMMODITY - Seasonal Forecasting
```python
def forecast_commodity_returns(series, steps=30):
    """
    Forecast commodity returns for next 30 days.
    
    WHY 30 days:
    - Monthly seasonality
    - Supply-demand cycles
    """
    
    forecaster = ForecasterAutoreg(
        regressor=RandomForestRegressor(
            n_estimators=300,      # More trees (seasonal patterns complex)
            max_depth=25,
            min_samples_split=5,
            random_state=42,
        ),
        lags=90,                  # Past 90 days (quarterly)
    )
    
    metric, predictions = backtesting_forecaster(
        forecaster=forecaster,
        y=series,
        steps=steps,
        metric=mean_squared_error,
        initial_train_size=int(len(series) * 0.8),
        refit=False,
        verbose=True,
    )
    
    print(f"Commodity Forecast RMSE: {metric:.4f}")
    
    forecaster.fit(y=series)
    forecast = forecaster.predict(steps=steps)
    
    return forecast, metric

# WHY these parameters:
# - steps=30: Monthly seasonality
# - lags=90: Quarterly patterns
# - n_estimators=300: Complex seasonal patterns need more trees
```

---

## 4. FLAML - Fast AutoML

### Where to Use
**Pipeline Stage**: Hyperparameter optimization
**Input**: Training data
**Output**: Optimized model + hyperparameters

### Why Asset-Class Specific?
Different assets need different optimization strategies:
- Crypto: Fast optimization (data changes quickly)
- Forex: Balanced optimization
- Equity: Thorough optimization (patterns stable)
- Commodity: Very thorough (seasonal complexity)

### Configurations

#### CRYPTO - Fast Optimization
```python
from flaml import AutoML

def optimize_crypto_strategy(X_train, y_train):
    """
    Fast optimization for crypto (data changes quickly).
    
    WHY fast:
    - Crypto regimes shift quickly
    - Don't spend hours optimizing outdated data
    """
    
    automl = AutoML()
    
    automl.fit(
        X_train, y_train,
        task='classification',
        time_budget=300,          # 5 minutes only (fast!)
        metric='accuracy',
        eval_method='holdout',
        split_type='time',        # Time-based split (CRITICAL)
        split_ratio=0.2,          # 20% test
        
        # Limit estimators (speed)
        estimator_list=['lgbm', 'xgboost', 'rf'],  # Fast estimators
        
        # Early stopping
        early_stop=True,
        
        # Verbose
        verbose=1,
    )
    
    print(f"Best model: {automl.best_estimator}")
    print(f"Best config: {automl.best_config}")
    print(f"Best accuracy: {automl.best_loss:.4f}")
    
    return automl

# WHY these parameters:
# - time_budget=300: Crypto changes fast, don't over-optimize
# - split_type='time': Time-series data, can't shuffle
# - estimator_list limited: Fast estimators only
```

#### FOREX - Balanced Optimization
```python
def optimize_forex_strategy(X_train, y_train):
    """
    Balanced optimization for forex.
    """
    
    automl = AutoML()
    
    automl.fit(
        X_train, y_train,
        task='classification',
        time_budget=600,          # 10 minutes
        metric='roc_auc',         # AUC better for forex (imbalanced)
        eval_method='holdout',
        split_type='time',
        split_ratio=0.2,
        
        estimator_list=['lgbm', 'xgboost', 'rf', 'extra_tree'],
        
        early_stop=True,
        verbose=1,
    )
    
    return automl

# WHY these parameters:
# - time_budget=600: Forex more stable, can optimize longer
# - metric='roc_auc': Forex classes imbalanced
# - More estimators: Try more options
```

#### EQUITY - Thorough Optimization
```python
def optimize_equity_strategy(X_train, y_train):
    """
    Thorough optimization for equity (patterns stable).
    """
    
    automl = AutoML()
    
    automl.fit(
        X_train, y_train,
        task='classification',
        time_budget=1800,         # 30 minutes (thorough!)
        metric='accuracy',
        eval_method='holdout',
        split_type='time',
        split_ratio=0.2,
        
        # All estimators
        estimator_list=['lgbm', 'xgboost', 'catboost', 'rf', 'extra_tree', 'knn'],
        
        early_stop=True,
        verbose=1,
    )
    
    return automl

# WHY these parameters:
# - time_budget=1800: Equity stable, worth thorough optimization
# - More estimators: Try everything
# - Can afford time: Patterns don't change as fast
```

#### COMMODITY - Very Thorough Optimization
```python
def optimize_commodity_strategy(X_train, y_train):
    """
    Very thorough optimization for commodity (complex seasonality).
    """
    
    automl = AutoML()
    
    automl.fit(
        X_train, y_train,
        task='classification',
        time_budget=3600,         # 1 hour (very thorough!)
        metric='roc_auc',
        eval_method='holdout',
        split_type='time',
        split_ratio=0.2,
        
        # All estimators + more
        estimator_list=['lgbm', 'xgboost', 'catboost', 'rf', 'extra_tree', 'knn', 'sgd'],
        
        early_stop=True,
        verbose=1,
    )
    
    return automl

# WHY these parameters:
# - time_budget=3600: Commodity patterns complex, need thorough search
# - All estimators: Try everything including linear models
# - Seasonal patterns: Require complex models
```

---

## 5. PYOD - Anomaly Detection

### Where to Use
**Pipeline Stage**: Pre-filtering before trading
**Input**: Current market features
**Output**: Anomaly score (0 = normal, 1 = anomalous)

### Why Asset-Class Specific?
Different assets have different "normal" behaviors:
- Crypto: High volatility normal, flash crashes anomalous
- Forex: Low volatility normal, geopolitical shocks anomalous
- Equity: Earnings volatility normal, crashes anomalous
- Commodity: Supply shocks anomalous

### Configurations

#### CRYPTO - Detect Flash Crashes
```python
from pyod.models.iforest import IForest
from pyod.models.lof import LOF
from pyod.models.cblof import CBLOF
from pyod.models.hbos import HBOS

def detect_crypto_anomalies(features_df):
    """
    Detect anomalous crypto market conditions.
    
    Focus: Flash crashes, exchange outages, whale manipulation
    """
    
    # Use multiple detectors (ensemble approach)
    detectors = {
        'iforest': IForest(
            n_estimators=200,      # More trees (crypto noisy)
            contamination=0.05,      # Expect 5% anomalies
            max_samples=256,
            random_state=42,
        ),
        'lof': LOF(
            n_neighbors=20,         # Larger neighborhood (crypto volatile)
            contamination=0.05,
        ),
        'hbos': HBOS(
            n_bins=50,             # More bins (crypto wide range)
            contamination=0.05,
        ),
    }
    
    # Fit all detectors
    scores = {}
    for name, clf in detectors.items():
        clf.fit(features_df)
        scores[name] = clf.decision_function(features_df)
    
    # Ensemble score (average)
    ensemble_score = np.mean(list(scores.values()), axis=0)
    
    # Flag anomalies
    is_anomaly = ensemble_score > np.percentile(ensemble_score, 95)
    
    # Adjust edge scores
    edge_adjustment = np.where(is_anomaly, 0.5, 1.0)
    
    print(f"Detected {is_anomaly.sum()} anomalous periods out of {len(features_df)}")
    
    return is_anomaly, edge_adjustment

# WHY these parameters:
# - contamination=0.05: Expect 5% flash crashes/outages
# - n_estimators=200: More trees for noisy crypto data
# - n_neighbors=20: Larger neighborhood (crypto volatile)
# - Ensemble: Multiple detectors more robust
```

#### FOREX - Detect Geopolitical Shocks
```python
def detect_forex_anomalies(features_df):
    """
    Detect anomalous forex conditions.
    
    Focus: Geopolitical shocks, central bank interventions
    """
    
    detectors = {
        'iforest': IForest(
            n_estimators=100,      # Standard (forex less noisy)
            contamination=0.02,      # Expect 2% anomalies (forex stable)
            max_samples=256,
            random_state=42,
        ),
        'cblof': CBLOF(
            n_clusters=8,           # More clusters (sessions)
            contamination=0.02,
        ),
    }
    
    scores = {}
    for name, clf in detectors.items():
        clf.fit(features_df)
        scores[name] = clf.decision_function(features_df)
    
    ensemble_score = np.mean(list(scores.values()), axis=0)
    is_anomaly = ensemble_score > np.percentile(ensemble_score, 98)
    
    edge_adjustment = np.where(is_anomaly, 0.3, 1.0)  # More aggressive reduction
    
    print(f"Detected {is_anomaly.sum()} anomalous periods out of {len(features_df)}")
    
    return is_anomaly, edge_adjustment

# WHY these parameters:
# - contamination=0.02: Forex more stable, fewer anomalies
# - n_estimators=100: Standard (forex less noisy)
# - n_clusters=8: Capture session patterns
# - 98th percentile: More strict (forex anomalies rare)
```

#### EQUITY - Detect Market Crashes
```python
def detect_equity_anomalies(features_df):
    """
    Detect anomalous equity conditions.
    
    Focus: Market crashes, flash crashes, circuit breakers
    """
    
    detectors = {
        'iforest': IForest(
            n_estimators=150,
            contamination=0.03,      # Expect 3% crashes
            max_samples=512,         # Larger samples (equity data abundant)
            random_state=42,
        ),
        'lof': LOF(
            n_neighbors=30,         # Larger neighborhood (market correlation)
            contamination=0.03,
        ),
    }
    
    scores = {}
    for name, clf in detectors.items():
        clf.fit(features_df)
        scores[name] = clf.decision_function(features_df)
    
    ensemble_score = np.mean(list(scores.values()), axis=0)
    is_anomaly = ensemble_score > np.percentile(ensemble_score, 97)
    
    edge_adjustment = np.where(is_anomaly, 0.4, 1.0)
    
    print(f"Detected {is_anomaly.sum()} anomalous periods out of {len(features_df)}")
    
    return is_anomaly, edge_adjustment

# WHY these parameters:
# - contamination=0.03: Equity crashes ~3% of time
# - max_samples=512: More data available for equity
# - n_neighbors=30: Market correlation high
```

#### COMMODITY - Detect Supply Shocks
```python
def detect_commodity_anomalies(features_df):
    """
    Detect anomalous commodity conditions.
    
    Focus: Supply shocks, weather events, geopolitical supply disruptions
    """
    
    detectors = {
        'iforest': IForest(
            n_estimators=150,
            contamination=0.04,      # Expect 4% supply shocks
            max_samples=256,
            random_state=42,
        ),
        'lof': LOF(
            n_neighbors=15,
            contamination=0.04,
        ),
        'cblof': CBLOF(
            n_clusters=12,          # More clusters (different commodities)
            contamination=0.04,
        ),
    }
    
    scores = {}
    for name, clf in detectors.items():
        clf.fit(features_df)
        scores[name] = clf.decision_function(features_df)
    
    ensemble_score = np.mean(list(scores.values()), axis=0)
    is_anomaly = ensemble_score > np.percentile(ensemble_score, 96)
    
    edge_adjustment = np.where(is_anomaly, 0.35, 1.0)
    
    print(f"Detected {is_anomaly.sum()} anomalous periods out of {len(features_df)}")
    
    return is_anomaly, edge_adjustment

# WHY these parameters:
# - contamination=0.04: Supply shocks more common
# - n_clusters=12: Different commodities have different patterns
# - 96th percentile: Balance between catching shocks and false positives
```

---

## Summary: Asset-Class Specific Parameters

| Library | Crypto | Forex | Equity | Commodity |
|---------|--------|-------|--------|-----------|
| **TSFRESH** | Comprehensive features, volatility focus | Session patterns, mean reversion | Trend, volume, earnings | Seasonal, supply shocks |
| **INTERPRET** | More interactions (10), slower learning | Fewer interactions (5), smoother | Trend-focused | Seasonal patterns |
| **SKFORECAST** | 6h forecast, 24h lags, refit=True | 24h forecast, 48h lags | 5d forecast, 20d lags | 30d forecast, 90d lags |
| **FLAML** | 5min optimization, fast estimators | 10min, AUC metric | 30min, all estimators | 1hr, all + linear |
| **PYOD** | 5% contamination, ensemble | 2% contamination, strict | 3% contamination, market focus | 4% contamination, multi-cluster |

---

## Integration Pipeline

```python
# Complete pipeline per asset class:

def process_asset_class(df, asset_class):
    """
    Complete processing pipeline for any asset class.
    """
    
    # Step 1: Feature extraction (TSFRESH)
    features = extract_asset_features(df, asset_class)
    
    # Step 2: Anomaly detection (PYOD)
    is_anomaly, edge_adj = detect_anomalies(features, asset_class)
    
    # Step 3: Forecasting (SKFORECAST)
    forecast, forecast_error = forecast_returns(df['close'], asset_class)
    
    # Step 4: Model training (INTERPRET)
    model = train_interpretable_model(features, labels, asset_class)
    
    # Step 5: Optimization (FLAML)
    optimized = optimize_strategy(features, labels, asset_class)
    
    # Step 6: Combine all signals
    final_edge = combine_signals(
        model.predict(features),
        forecast,
        edge_adj,
        forecast_error,
    )
    
    return final_edge
```

**This configuration will maximize edge detection accuracy per asset class.**
