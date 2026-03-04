import sqlite3
import pandas as pd
import ccxt
import time
from datetime import datetime

# List of pairs
pairs = [
    'TRX/USDT', 'BTC/USDT', 'ALGO/USDT', 'ETH/USDT', 'DOT/USDT', 'SOL/USDT', 'XRP/USDT',
    'INJ/USDT', 'ARB/USDT', 'APE/USDT', 'DOGE/USDT', 'FET/USDT', 'DYDX/USDT', 'SHIB/USDT'
]

MIN_BARS = 3000  # Engine needs 2500+, fetch extra for safety
db_path = 'crypto_data.db'
kraken = ccxt.kraken()
timeframe = '1h'

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Ensure table exists
cursor.execute('''CREATE TABLE IF NOT EXISTS klines (
    pair TEXT, timestamp TEXT, open REAL, high REAL, low REAL, close REAL, volume REAL,
    UNIQUE(pair, timestamp)
)''')

for pair in pairs:
    # Get last timestamp and count from DB
    cursor.execute("SELECT MAX(timestamp), COUNT(*) FROM klines WHERE pair = ?", (pair,))
    row = cursor.fetchone()
    last_ts, bar_count = row[0], row[1]

    if bar_count >= MIN_BARS:
        # Just fetch new bars since last timestamp
        since = kraken.parse8601(last_ts) + 3600000
    else:
        # Need to backfill — start from far enough back (3000+ hourly bars needed)
        since = kraken.parse8601('2024-06-01T00:00:00Z')

    kraken_symbol = pair.replace('/USDT', '/USD')
    total_fetched = 0

    # Paginate to get enough bars (Kraken returns max 720 per call)
    for _ in range(10):  # max 10 pages = ~7200 bars
        try:
            klines = kraken.fetch_ohlcv(kraken_symbol, timeframe, since, limit=720)
        except Exception as e:
            print(f'  Error fetching {pair}: {e}')
            break

        if not klines:
            break

        df = pd.DataFrame(klines, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
        df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
        df['pair'] = pair

        for _, r in df.iterrows():
            timestamp_str = r['timestamp'].strftime('%Y-%m-%d %H:%M:%S')
            cursor.execute('''
            INSERT OR IGNORE INTO klines (pair, timestamp, open, high, low, close, volume)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (r['pair'], timestamp_str, r['open'], r['high'], r['low'], r['close'], r['volume']))

        total_fetched += len(klines)
        since = klines[-1][0] + 3600000  # next page starts after last bar

        if len(klines) < 720:
            break  # no more data available

        time.sleep(1)  # rate limit courtesy

    cursor.execute("SELECT COUNT(*) FROM klines WHERE pair = ?", (pair,))
    final_count = cursor.fetchone()[0]
    print(f'Populated {total_fetched} new bars for {pair} (total: {final_count})')

conn.commit()
conn.close()

print('Database population complete.')