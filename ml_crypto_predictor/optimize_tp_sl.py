import os
import json
import pandas as pd
import numpy as np
import optuna
from sklearn.preprocessing import MinMaxScaler
from tensorflow.keras.models import load_model

# calc_atr from backtest_v07.py
def calc_atr(high, low, close, period=14):
    tr = pd.concat([high - low, abs(high - close.shift()), abs(low - close.shift())], axis=1).max(axis=1)
    atr = tr.rolling(period).mean()
    return atr

# List of pairs
pairs = [
    'TRXUSDT', 'BTCUSDT', 'ALGOUSDT', 'ETHUSDT', 'DOTUSDT', 'SOLUSDT', 'XRPUSDT',
    'INJUSDT', 'ARBUSDT', 'APEUSDT', 'DOGEUSDT', 'FETUSDT', 'DYDXUSDT', 'SHIBUSDT'
]

variants = ['base', 'scalping', 'swing']
data_dir = '../tmp'
model_dir = 'models'
optim_dir = 'optim'
os.makedirs(optim_dir, exist_ok=True)

for pair in pairs:
    csv_path = f'{data_dir}/Binance_{pair}_1h.csv'
    if not os.path.exists(csv_path):
        print(f"Data file not found for {pair}")
        continue
    
    conn = sqlite3.connect('crypto_data.db')
    df = pd.read_sql(f"SELECT * FROM klines WHERE pair = '{pair}' ORDER BY timestamp", conn, parse_dates=['timestamp'])
    conn.close()
    
    if df.empty:
        print(f"No data in DB for {pair}")
        continue
    
    # Compute ATR
    atr = calc_atr(df['high'], df['low'], df['close'])
    df['atr'] = atr
    
    for variant in variants:
        model_path = f'{model_dir}/{pair}_{variant}_lstm.h5'
        if not os.path.exists(model_path):
            print(f"Model not found for {pair} {variant}")
            continue
        
        model = load_model(model_path)
        
        # Generate predictions
        seq_len = 60 if variant == 'base' else (30 if variant == 'scalping' else 120)
        predictions = []
        for i in range(seq_len, len(df)):
            # Use features matching training
            data_slice = df[features].iloc[i-seq_len:i].values
            scaled_slice = scaler.transform(data_slice)
            x = np.array([scaled_slice])
            pred_scaled = model.predict(x, verbose=0)[0][0]
            pred_sample = np.zeros((1, len(features)))
            pred_sample[0, 3] = pred_scaled
            pred = scaler.inverse_transform(pred_sample)[0, 3]
            predictions.append(pred)
        
        df_optim = df.iloc[seq_len:].copy()
        df_optim['predicted_close'] = predictions
        
        max_hold = 5 if variant == 'scalping' else (20 if variant == 'swing' else 10)
        
        def objective(trial):
            tp_mult = trial.suggest_float('tp_mult', 1.0, 5.0)
            sl_mult = trial.suggest_float('sl_mult', 0.5, 2.0)
            
            pnls = []
            for i in range(len(df_optim) - max_hold):
                current_close = df_optim['close'].iloc[i]
                predicted = df_optim['predicted_close'].iloc[i]
                
                if predicted > current_close * 1.005:  # Buy signal
                    entry = current_close
                    atr_val = df_optim['atr'].iloc[i]
                    tp = entry + tp_mult * atr_val
                    sl = entry - sl_mult * atr_val
                    
                    exited = False
                    for j in range(1, max_hold + 1):
                        if i + j >= len(df_optim):
                            break
                        next_high = df_optim['high'].iloc[i + j]
                        next_low = df_optim['low'].iloc[i + j]
                        if next_high >= tp:
                            pnl = (tp - entry) / entry * 100
                            pnls.append(pnl)
                            exited = True
                            break
                        if next_low <= sl:
                            pnl = (sl - entry) / entry * 100
                            pnls.append(pnl)
                            exited = True
                            break
                    if not exited:
                        exit_price = df_optim['close'].iloc[i + max_hold]
                        pnl = (exit_price - entry) / entry * 100
                        pnls.append(pnl)
            
            if not pnls:
                return 0.0
            
            mean_pnl = np.mean(pnls)
            std_pnl = np.std(pnls)
            sharpe = mean_pnl / std_pnl * np.sqrt(len(pnls)) if std_pnl > 0 else 0.0
            return sharpe
        
        study = optuna.create_study(direction='maximize')
        study.optimize(objective, n_trials=50)
        
        best_params = study.best_params
        best_params['best_sharpe'] = study.best_value
        
        optim_path = f'{optim_dir}/{pair}_{variant}_optimal.json'
        with open(optim_path, 'w') as f:
            json.dump(best_params, f, indent=2)
        
        print(f'Optimized TP/SL for {pair} {variant}: {best_params}')
