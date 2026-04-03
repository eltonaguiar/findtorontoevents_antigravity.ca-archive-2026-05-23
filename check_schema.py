import sqlite3
conn = sqlite3.connect('audit_trail/data/audit_trail.db')
cursor = conn.cursor()
cursor.execute("PRAGMA table_info(raw_picks);")
print(cursor.fetchall())
conn.close()
