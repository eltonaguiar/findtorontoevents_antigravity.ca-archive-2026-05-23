"""
Targeted fix for ejaguiar1_tvmoviestrailers on GoDaddy.
Since previous run already imported 41/43 tables (only content_sources and
playlist_items failed due to FK constraints), this script:
1. Re-imports the full DB with explicit FK_CHECKS=0 before each statement
2. Skips existing tables to avoid duplicate-data errors
"""
import sys, gzip, os, pymysql, re
from pathlib import Path

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

GODADDY_HOST = "torontoevent.net"
GODADDY_PORT = 3306
GODADDY_USER = "admin"
GODADDY_PASS = os.environ.get("DB_PASS_SERVER_FAVCREATORS", "3ADDzY*stB6Qd#$!l1%IIKYuHVRCCupl")
DB_DIR = Path(".DATABASES")
DBNAME = "ejaguiar1_tvmoviestrailers"

print(f"Connecting to GoDaddy MySQL...")
conn = pymysql.connect(
    host=GODADDY_HOST, port=GODADDY_PORT,
    user=GODADDY_USER, password=GODADDY_PASS,
    connect_timeout=20, charset="utf8mb4", autocommit=True,
)
print("Connected.")

dump_file = DB_DIR / f"{DBNAME}.sql.gz"
print(f"Loading dump: {dump_file}")
with gzip.open(dump_file, "rt", encoding="utf-8", errors="replace") as gz:
    sql_content = gz.read()

sql_content = sql_content.replace("utf8mb4_0900_ai_ci", "utf8mb4_unicode_ci")
sql_content = sql_content.replace("utf8_0900_ai_ci", "utf8_unicode_ci")

cur = conn.cursor()

# Check existing tables
cur.execute(f"USE `{DBNAME}`")
cur.execute("SHOW TABLES")
existing = {r[0] for r in cur.fetchall()}
print(f"Existing tables: {len(existing)} -> {sorted(existing)[:10]}...")

# Set FK checks off globally for this session
cur.execute("SET FOREIGN_KEY_CHECKS=0")
print("FK_CHECKS=0 set.")

statements = [s.strip() for s in sql_content.split(";\n") if s.strip()]
executed = errors = skipped = 0

for stmt in statements:
    # Strip comment lines from chunk
    clean = "\n".join(
        ln for ln in stmt.splitlines() if not ln.strip().startswith("--")
    ).strip()
    if not clean:
        continue

    try:
        cur.execute(clean)
        executed += 1
        # Print progress every 10 statements
        if executed % 10 == 0:
            print(f"  ... {executed} statements executed")
    except Exception as e:
        err_msg = str(e)
        if "already exists" in err_msg.lower() or "Duplicate entry" in err_msg.lower():
            skipped += 1
        else:
            errors += 1
            if errors <= 10:
                print(f"  WARNING ({errors}): {err_msg[:150]}")

cur.execute("SET FOREIGN_KEY_CHECKS=1")

# Final check
cur.execute("SHOW TABLES")
final_tables = [r[0] for r in cur.fetchall()]
print(f"\nResult: {executed} executed, {skipped} skipped (already exist), {errors} errors")
print(f"Final table count: {len(final_tables)}")
print(f"Tables: {sorted(final_tables)}")

for t in ["content_sources", "playlist_items"]:
    if t in final_tables:
        cur.execute(f"SELECT COUNT(*) FROM `{t}`")
        print(f"  {t}: {cur.fetchone()[0]} rows")
    else:
        print(f"  {t}: MISSING")

conn.close()
print("Done.")
