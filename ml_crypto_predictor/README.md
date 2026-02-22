# ML Crypto Prediction Pipeline

This directory contains machine learning models for predicting crypto prices on specific pairs, with parallel variants for scalping and swing trading, TP/SL optimization, and a continual feedback loop for retraining.

## Crypto Pairs
The models are built for the following 14 pairs (based on backtest data):
- TRXUSDT, BTCUSDT, ALGOUSDT, ETHUSDT, DOTUSDT, SOLUSDT, XRPUSDT, INJUSDT, ARBUSDT, APEUSDT, DOGEUSDT, FETUSDT, DYDXUSDT, SHIBUSDT

## Scripts
- **train_base_models.py**: Trains base LSTM models for each pair using 1h data.
- **train_scalping_models.py**: Trains scalping variants (short sequences).
- **train_swing_models.py**: Trains swing variants (long sequences).
- **optimize_tp_sl.py**: Uses Optuna to optimize TP/SL multipliers per pair and variant, saving to optim/.
- **retrain_models.py**: Fetches new data from Binance, appends to CSVs, retrains models (feedback loop).
- **backtest_ml.py**: Modified backtest integrating ML predictions as an additional signal.

## Usage
1. Install dependencies: pip install tensorflow pandas numpy scikit-learn optuna ccxt
2. Train models: python train_base_models.py (similarly for scalping/swing)
3. Optimize: python optimize_tp_sl.py
4. Retrain periodically: python retrain_models.py
5. Backtest: python backtest_ml.py (example in script)

## Design Details
See design.md for model architecture, variants, and feedback loop details.

Models saved in models/, optimizations in optim/.

For production, schedule retrain_models.py via cron or similar for continual improvement.
