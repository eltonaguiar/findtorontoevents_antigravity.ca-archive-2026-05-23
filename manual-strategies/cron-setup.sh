#!/bin/bash
# CRON Setup for Manual Strategies
# Add these lines to your crontab with: crontab -e

# PATH for WSL
SHELL=/bin/bash
PATH=/usr/local/bin:/usr/bin:/bin:/mnt/c/Windows/System32

# Project root
PROJECT=/mnt/c/findtorontoevents_antigravity.ca
LOG=$PROJECT/manual-strategies/cron.log

# Daily pattern run (weekdays 6 PM EST / 11 PM UTC)
0 22 * * 1-5 cd $PROJECT && /usr/bin/python3 manual-strategies/runner.py daily >> $LOG 2>&1

# Weekend run (Sunday 11 AM EST / 4 PM UTC)  
0 16 * * 0 cd $PROJECT && /usr/bin/python3 manual-strategies/runner.py daily >> $LOG 2>&1

# Resolution check (every 6 hours)
0 */6 * * * cd $PROJECT && /usr/bin/python3 manual-strategies/runner.py resolve >> $LOG 2>&1

# Daily report generation (8 AM est)
0 12 * * * cd $PROJECT && /usr/bin/python3 manual-strategies/runner.py report >> $LOG 2>&1

# Weekly genius score update (Mondays 9 AM EST)
0 13 * * 1 cd $PROJECT && /usr/bin/python3 -c "
import mysql.connector
import os
conn = mysql.connector.connect(
    host='mysql.50webs.com',
    user=os.getenv('DB_USER'),
    password=os.getenv('DB_PASS'),
    database='ejaguiar1_stocks'
)
cursor = conn.cursor()
cursor.execute('SELECT model_name, asset_class, accuracy_percent FROM ai_genius_tracker WHERE is_genius = 1 ORDER BY accuracy_percent DESC LIMIT 10')
geniuses = cursor.fetchall()
print('=== AI GENIUS UPDATE for $(date +%Y-%m-%d) ===')
for g in geniuses:
    print(f\"{g[0]} ({g[1]}): {g[2]}%\")
cursor.close()
conn.close()
" >> $LOG 2>&1
