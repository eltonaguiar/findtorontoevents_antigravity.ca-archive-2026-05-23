#!/usr/bin/env python3
"""Deploy MySQL symbol-block trigger to ejaguiar1_stocks."""
import pymysql, os, subprocess

def get_win_env(var):
    ps = subprocess.run(['powershell.exe', '-Command',
                         f'[System.Environment]::GetEnvironmentVariable("{var}")'],
                        capture_output=True, text=True)
    return ps.stdout.strip().replace('\r', '')

DB_PASS = get_win_env("DB_STOCKS_PASSWORD") or get_win_env("AUDIT_DB_PASS") or "stocks"

conn = pymysql.connect(
    host=os.environ.get("DB_STOCKS_HOST", "mysql.50webs.com"),
    user=os.environ.get("DB_STOCKS_USER", "ejaguiar1_stocks"),
    password=DB_PASS,
    database=os.environ.get("DB_STOCKS_NAME", "ejaguiar1_stocks"),
    port=int(os.environ.get("DB_STOCKS_PORT", "3306")),
    connect_timeout=30,
)

trigger_sql = open('tools/block/enforce_blocks_mysql.sql').read()

with conn.cursor() as cur:
    cur.execute("DROP TRIGGER IF EXISTS block_at_raw_picks_insert")
    print("Old trigger dropped")
    cur.execute(trigger_sql)
    conn.commit()
    print("✅ MySQL trigger installed")
conn.close()
