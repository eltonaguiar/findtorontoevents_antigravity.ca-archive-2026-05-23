import sqlite3
import os

db_path = 'crypto_data.db'

# Create database and table
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

cursor.execute('''
CREATE TABLE IF NOT EXISTS klines (
    pair TEXT,
    timestamp DATETIME,
    open REAL,
    high REAL,
    low REAL,
    close REAL,
    volume REAL,
    PRIMARY KEY (pair, timestamp)
)
''')

conn.commit()
conn.close()

print(f'Database created at {db_path}')