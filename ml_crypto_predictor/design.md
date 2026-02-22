# ML Model Design for Crypto Prediction

## Identified Crypto Pairs
Based on backtest_v07.py and tmp/ CSVs, the 14 pairs are: TRXUSDT, BTCUSDT, ALGOUSDT, ETHUSDT, DOTUSDT, SOLUSDT, XRPUSDT, INJUSDT, ARBUSDT, APEUSDT, DOGEUSDT, FETUSDT, DYDXUSDT, SHIBUSDT.

## Base Model Architecture
- **Type**: LSTM (Long Short-Term Memory) neural network for time-series prediction.
- **Purpose**: Predict the next close price (regression) for each crypto pair using historical OHLCV data.
- **Layers**:
  - Input: Sequence of 60 timesteps × features (OHLCV + derived: RSI, MACD histogram, ATR).
  - LSTM Layer 1: 50 units, return_sequences=True.
  - LSTM Layer 2: 50 units.
  - Dense Output: 1 unit (predicted price).
- **Training**: Per pair, using MinMaxScaler for normalization. Loss: MSE, Optimizer: Adam, Epochs: 50.
- **Data**: Use 1h CSVs from tmp/ (e.g., Binance_BTCUSDT_1h.csv). Split: 80% train, 20% test.

## Parallel Model Variants
- **Scalping Model**: Optimized for short-term trades.
  - Sequence Length: 30 timesteps.
  - Prediction Horizon: 1-5 bars ahead.
  - TP/SL Focus: Tight ranges (e.g., 0.5-1% from entry) for quick, small gains.
- **Swing Model**: Optimized for larger moves.
  - Sequence Length: 120 timesteps.
  - Prediction Horizon: 10-20 bars ahead.
  - TP/SL Focus: Higher ranges (e.g., 2-5% from entry) for capturing swings.

Each variant will be trained separately per pair, with hyperparameters tuned for their specific style.

## TP/SL Optimization
- **Method**: Use Optuna for Bayesian optimization.
- **Objective**: Maximize Sharpe ratio in backtest simulations.
- **Parameters to Tune**: TP multiplier (1-5x ATR), SL multiplier (0.5-2x ATR), per pair and per variant.
- **Integration**: After model training, run optimization script that simulates trades based on model predictions.

## Continual Feedback Loop
- **Mechanism**: Online learning via periodic retraining.
- **Script**: `retrain_models.py` - Runs daily/weekly:
  1. Fetch latest data from Binance API (using CCXT).
  2. Append to existing CSVs in tmp/.
  3. Retrain models with updated data (fine-tune existing weights).
  4. Re-optimize TP/SL.
  5. Evaluate improvement via backtest metrics.
- **Improved Guesses**: Models update with new data, adapting to market changes for better predictions over time.