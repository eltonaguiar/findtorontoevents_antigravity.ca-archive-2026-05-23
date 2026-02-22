import os
import pandas as pd
import numpy as np
from sklearn.preprocessing import MinMaxScaler
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import LSTM, Dense

# List of pairs (same as base)
pairs = [
    'TRXUSDT', 'BTCUSDT', 'ALGOUSDT', 'ETHUSDT', 'DOTUSDT', 'SOLUSDT', 'XRPUSDT',
    'INJUSDT', 'ARBUSDT', 'APEUSDT', 'DOGEUSDT', 'FETUSDT', 'DYDXUSDT', 'SHIBUSDT'
]

data_dir = '../tmp'
model_dir = 'models'
os.makedirs(model_dir, exist_ok=True)

seq_len = 30  # Shorter sequence for scalping (short-term focus)

for pair in pairs:
    csv_path = f'{data_dir}/Binance_{pair}_1h.csv'
    if not os.path.exists(csv_path):
        print(f"Data file not found for {pair}: {csv_path}")
        continue
    
    conn = sqlite3.connect('crypto_data.db')
    df = pd.read_sql(f"SELECT * FROM klines WHERE pair = '{pair}' ORDER BY timestamp", conn, parse_dates=['timestamp'])
    conn.close()
    
    if df.empty:
        print(f"No data in DB for {pair}")
        continue
    
    # Add technical indicators
    df['rsi'] = ta.momentum.RSIIndicator(df['close'], window=14).rsi()
    df['macd'] = ta.trend.MACD(df['close']).macd()
    df['atr'] = ta.volatility.AverageTrueRange(df['high'], df['low'], df['close'], window=14).average_true_range()
    df['ema_50'] = ta.trend.EMAIndicator(df['close'], window=50).ema_indicator()
    df['sma_20'] = ta.trend.SMAIndicator(df['close'], window=20).sma_indicator()
    df = df.dropna()
    
    features = ['open', 'high', 'low', 'close', 'volume', 'rsi', 'macd', 'atr', 'ema_50', 'sma_20']
    data = df[features].values
    
    scaler = MinMaxScaler()
    scaled_data = scaler.fit_transform(data)
    
    X, y = [], []
    for i in range(seq_len, len(scaled_data)):
        X.append(scaled_data[i-seq_len:i])
        y.append(scaled_data[i, 3])
    
    X = np.array(X)
    y = np.array(y)
    
    model = Sequential()
    model.add(LSTM(50, return_sequences=True, input_shape=(seq_len, len(features))))
    model.add(LSTM(50))
    model.add(Dense(1))
    model.compile(optimizer='adam', loss='mse')
    
    model.fit(X, y, epochs=20, batch_size=32, verbose=1)
    
    model_path = f'{model_dir}/{pair}_scalping_lstm.h5'
    model.save(model_path)
    print(f'Trained and saved scalping model for {pair} at {model_path}')
