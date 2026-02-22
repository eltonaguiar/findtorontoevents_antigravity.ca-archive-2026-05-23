import os
import pandas as pd
import numpy as np
import ccxt
from datetime import datetime
from sklearn.preprocessing import MinMaxScaler
from tensorflow.keras.models import load_model, Sequential
from tensorflow.keras.layers import LSTM, Dense

# List of pairs
pairs = [
    'TRXUSDT', 'BTCUSDT', 'ALGOUSDT', 'ETHUSDT', 'DOTUSDT', 'SOLUSDT', 'XRPUSDT',
    'INJUSDT', 'ARBUSDT', 'APEUSDT', 'DOGEUSDT', 'FETUSDT', 'DYDXUSDT', 'SHIBUSDT'
]

variants = ['base', 'scalping', 'swing']
data_dir = '../tmp'
model_dir = 'models'

# CCXT Binance instance
binance = ccxt.binance()

def fetch_new_data(pair, timeframe='1h'):
    csv_path = f'{data_dir}/Binance_{pair}_{timeframe}.csv'
    if os.path.exists(csv_path):
        df = pd.read_csv(csv_path, parse_dates=['timestamp'])
        since = int(df['timestamp'].max().timestamp() * 1000) + 1  # ms, +1 to avoid duplicate
    else:
        df = pd.DataFrame()
        since = binance.parse8601('2020-01-01T00:00:00Z')  # Start from old date
    
    new_klines = binance.fetch_ohlcv(pair, timeframe, since=since)
    if not new_klines:
        return df
    
    new_df = pd.DataFrame(new_klines, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
    new_df['timestamp'] = pd.to_datetime(new_df['timestamp'], unit='ms')
    
    updated_df = pd.concat([df, new_df], ignore_index=True).drop_duplicates(subset=['timestamp'])
    updated_df.to_csv(csv_path, index=False)
    print(f'Updated data for {pair}')
    return updated_df

def retrain_model(pair, variant, df):
    seq_len = 60 if variant == 'base' else (30 if variant == 'scalping' else 120)
    
    data = df[['open', 'high', 'low', 'close', 'volume']].values
    scaler = MinMaxScaler()
    scaled_data = scaler.fit_transform(data)
    
    X, y = [], []
    for i in range(seq_len, len(scaled_data)):
        X.append(scaled_data[i-seq_len:i])
        y.append(scaled_data[i, 3])
    
    X = np.array(X)
    y = np.array(y)
    
    model_path = f'{model_dir}/{pair}_{variant}_lstm.h5'
    if os.path.exists(model_path):
        model = load_model(model_path)
    else:
        model = Sequential()
        model.add(LSTM(50, return_sequences=True, input_shape=(seq_len, 5)))
        model.add(LSTM(50))
        model.add(Dense(1))
        model.compile(optimizer='adam', loss='mse')
    
    model.fit(X, y, epochs=10, batch_size=32, verbose=1)  # Fewer epochs for fine-tuning
    
    model.save(model_path)
    print(f'Retrained {variant} model for {pair}')

# Main loop
for pair in pairs:
    # In retrain, use DB directly
    conn = sqlite3.connect('crypto_data.db')
    df = pd.read_sql(f"SELECT * FROM klines WHERE pair = '{pair}' ORDER BY timestamp", conn, parse_dates=['timestamp'])
    conn.close()
    
    if df.empty:
        continue
    
    for variant in variants:
        retrain_model(pair, variant, df)
    
    # After retraining, re-optimize TP/SL
    os.system(f'python optimize_tp_sl.py {pair}')
    
    print(f'Retraining and optimization complete for {pair}')

print('Continual feedback loop complete. Models updated with latest data.')
