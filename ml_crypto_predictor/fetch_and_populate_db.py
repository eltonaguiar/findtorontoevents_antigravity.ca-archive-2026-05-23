import sqlite3
import pandas as pd
import ccxt
from datetime import datetime

# List of pairs
pairs = [
    'TRX/USDT', 'BTC/USDT', 'ALGO/USDT', 'ETH/USDT', 'DOT/USDT', 'SOL/USDT', 'XRP/USDT',
    'INJ/USDT', 'ARB/USDT', 'APE/USDT', 'DOGE/USDT', 'FET/USDT', 'DYDX/USDT', 'SHIB/USDT'
]

db_path = 'crypto_data.db'
kraken = ccxt.kraken()
timeframe = '1h'

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

for pair in pairs:
    # Get last timestamp from DB
    cursor.execute("SELECT MAX(timestamp) FROM klines WHERE pair = ?", (pair,))
    last_ts = cursor.fetchone()[0]
    since = kraken.parse8601(last_ts) + 3600000 if last_ts else kraken.parse8601('2020-01-01T00:00:00Z')  # 1 hour in ms
    
    kraken_symbol = pair.replace('/USDT', '/USD')
    klines = kraken.fetch_ohlcv(kraken_symbol, timeframe, since)
    if not klines:
        continue
    
    df = pd.DataFrame(klines, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
    df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
    df['pair'] = pair
    
    # Insert to DB
    for _, row in df.iterrows():
        timestamp_str = row['timestamp'].strftime('%Y-%m-%d %H:%M:%S')
        cursor.execute('''
        INSERT OR IGNORE INTO klines (pair, timestamp, open, high, low, close, volume)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (row['pair'], timestamp_str, row['open'], row['high'], row['low'], row['close'], row['volume']))
    
    print(f'Populated {len(klines)} new bars for {pair}')

conn.commit()
conn.close()

print('Database population complete.')