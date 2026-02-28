import sqlite3
import json
from pathlib import Path

# Check database
conn = sqlite3.connect('predictions/data/predictions.db')
cursor = conn.cursor()

# Count predictors
cursor.execute('SELECT COUNT(DISTINCT predictor_id) FROM predictions')
predictor_count = cursor.fetchone()[0]
print(f'Total unique predictors in DB: {predictor_count}')

# Count active predictions
cursor.execute("SELECT COUNT(*) FROM predictions WHERE status = 'ACTIVE'")
active_count = cursor.fetchone()[0]
print(f'Active predictions: {active_count}')

# Check sample data
cursor.execute("SELECT COUNT(*) FROM predictions WHERE source_url LIKE '%/sample%'")
sample_count = cursor.fetchone()[0]
print(f'Sample predictions: {sample_count}')

# Show all unique predictors
cursor.execute('SELECT predictor_id, platform, COUNT(*) as cnt FROM predictions GROUP BY predictor_id ORDER BY cnt DESC LIMIT 20')
print('\nTop 20 predictors:')
for row in cursor.fetchall():
    print(f'  {row[0][:50]:50} | {row[1]:12} | {row[2]} picks')

conn.close()

# Check exported JSON
try:
    with open('predictions/data/leaderboard.json') as f:
        data = json.load(f)
    print(f'\n=== Exported JSON ===')
    print(f"Leaderboard entries: {len(data.get('leaderboard', []))}")
    print(f"Active predictions: {len(data.get('active_predictions', []))}")
    print(f"Updated at: {data.get('updated_at')}")
except Exception as e:
    print(f'Error reading JSON: {e}')
