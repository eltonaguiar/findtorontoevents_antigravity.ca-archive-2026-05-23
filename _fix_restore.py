"""Quick fix-restore for ejaguiar1_favcreators and ejaguiar1_tvmoviestrailers."""
import sys, gzip, os, pymysql
from pathlib import Path

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

GODADDY_HOST = "torontoevent.net"
GODADDY_PORT = 3306
GODADDY_USER = "admin"
GODADDY_PASS = os.environ.get("DB_PASS_SERVER_FAVCREATORS", "3ADDzY*stB6Qd#$!l1%IIKYuHVRCCupl")
DB_DIR = Path(".DATABASES")

TARGET_DBS = ["ejaguiar1_favcreators", "ejaguiar1_tvmoviestrailers"]

print("Connecting to GoDaddy MySQL...")
conn = pymysql.connect(
    host=GODADDY_HOST, port=GODADDY_PORT,
    user=GODADDY_USER, password=GODADDY_PASS,
    connect_timeout=20, charset="utf8mb4", autocommit=True,
)
print("Connected.")

for dbname in TARGET_DBS:
    dump_file = DB_DIR / f"{dbname}.sql.gz"
    print(f"\n{'='*60}\nProcessing: {dbname}")

    with gzip.open(dump_file, "rt", encoding="utf-8", errors="replace") as gz:
        sql_content = gz.read()

    sql_content = sql_content.replace("utf8mb4_0900_ai_ci", "utf8mb4_unicode_ci")
    sql_content = sql_content.replace("utf8_0900_ai_ci", "utf8_unicode_ci")

    cur = conn.cursor()

    # GoDaddy shared hosting: skip DROP DATABASE (can cause lock hangs).
    # Instead, clear all tables within the existing DB.
    print("  Clearing existing tables (GoDaddy-safe mode)...")
    cur.execute(f"USE `{dbname}`")
    cur.execute("SET FOREIGN_KEY_CHECKS=0")
    cur.execute("SHOW TABLES")
    tables = [row[0] for row in cur.fetchall()]
    for t in tables:
        cur.execute(f"DROP TABLE IF EXISTS `{t}`")
    cur.execute("SET FOREIGN_KEY_CHECKS=1")
    print(f"  Cleared {len(tables)} existing tables")

    # Explicitly set FK_CHECKS=0 BEFORE any statements
    cur.execute("SET FOREIGN_KEY_CHECKS=0")

    statements = [s.strip() for s in sql_content.split(";\n") if s.strip()]
    executed = errors = 0
    for stmt in statements:
        clean = "\n".join(ln for ln in stmt.splitlines() if not ln.strip().startswith("--")).strip()
        if not clean:
            continue
        try:
            cur.execute(clean)
            executed += 1
        except Exception as e:
            err_msg = str(e)
            if "already exists" not in err_msg.lower():
                errors += 1
                if errors <= 5:
                    print(f"  WARNING: {err_msg[:120]}")

    cur.execute("SET FOREIGN_KEY_CHECKS=1")
    status = "OK" if errors == 0 else f"PARTIAL ({errors} errors)"
    print(f"  Result: {executed} statements, {errors} errors -> {status}")

conn.close()
print("\nDone.")
