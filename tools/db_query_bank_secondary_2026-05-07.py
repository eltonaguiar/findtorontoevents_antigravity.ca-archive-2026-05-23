#!/usr/bin/env python3
"""Secondary DB queries — sports (Q11/Q12) + memecoin (Q13)."""

import csv
import os
from pathlib import Path

import pymysql

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "reports" / "db_query_bank_2026-05-07"
OUT.mkdir(parents=True, exist_ok=True)


def conn(db, default_user, default_pass, user_env, pass_env):
    return pymysql.connect(
        host="mysql.50webs.com",
        user=os.getenv(user_env, default_user),
        password=os.getenv(pass_env, default_pass),
        db=db,
        connect_timeout=20,
        read_timeout=120,
        charset="utf8mb4",
    )


def runq(cur, name, sql):
    try:
        cur.execute(sql)
        cols = [d[0] for d in cur.description]
        rows = cur.fetchall()
        with open(OUT / f"{name}.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(cols)
            for r in rows:
                w.writerow(r)
        print(f"--- {name} rows={len(rows)}")
        for r in rows[:5]:
            print(f"   {r}")
    except Exception as e:
        print(f"--- {name} ERR: {type(e).__name__}: {str(e)[:200]}")


# ─── Sports ────────────────────────────────────────────────────────────────────
print(">>> SPORTS DB (ejaguiar1_sportsbet)")
try:
    c = conn(
        "ejaguiar1_sportsbet",
        "ejaguiar1_sportsbet", "eltonsportsbets",
        "SPORTS_DB_USER", "SPORTS_DB_PASS",
    )
    cur = c.cursor()

    runq(cur, "Q11_sports_per_sport_edge", """
        SELECT vb.sport, COUNT(*) n_value_bets,
          ROUND(AVG(vb.edge_pct),2) avg_edge,
          ROUND(AVG(vb.ev_pct),2) avg_ev,
          ROUND(AVG(vb.kelly_fraction),3) avg_kelly
        FROM lm_sports_value_bets vb
        WHERE vb.detected_at >= NOW() - INTERVAL 30 DAY
        GROUP BY vb.sport
        ORDER BY avg_edge DESC
    """)

    runq(cur, "Q11b_sports_clv_per_sport", """
        SELECT sport,
          COUNT(*) n_obs,
          ROUND(AVG(clv_pct),3) avg_clv_pct,
          SUM(CASE WHEN clv_pct>0 THEN 1 ELSE 0 END) clv_pos,
          SUM(CASE WHEN clv_pct<0 THEN 1 ELSE 0 END) clv_neg,
          ROUND(SUM(CASE WHEN clv_pct>0 THEN 1 ELSE 0 END)/NULLIF(COUNT(*),0)*100,2) pos_rate
        FROM lm_sports_clv
        WHERE last_updated >= NOW() - INTERVAL 30 DAY
        GROUP BY sport
        ORDER BY avg_clv_pct DESC
    """)

    runq(cur, "Q12_sports_ml_calibration", """
        SELECT FLOOR(ml_win_prob*10)/10 prob_bucket,
          ROUND(AVG(ml_win_prob),4) pred_avg,
          ROUND(AVG(ml_confidence),4) confidence_avg,
          COUNT(*) n,
          SUM(ml_should_bet) should_bet_count
        FROM lm_sports_ml_predictions
        GROUP BY prob_bucket
        ORDER BY prob_bucket
    """)

    runq(cur, "Q12b_sports_daily_picks_summary", """
        SELECT pick_type, sport, COUNT(*) n, ROUND(AVG(ev_pct),2) avg_ev
        FROM lm_sports_daily_picks
        WHERE pick_date >= NOW() - INTERVAL 30 DAY
        GROUP BY pick_type, sport
        ORDER BY avg_ev DESC
    """)
    c.close()
except Exception as e:
    print(f"sportsbet FAIL: {e}")

# ─── Memecoin (skipped — creds not in checked-in code) ─────────────────────────
mc_pass = os.getenv("MEMECOIN_DB_PASS", "")
if mc_pass:
    print("\n>>> MEMECOIN DB (ejaguiar1_memecoin)")
    try:
        c = conn(
            "ejaguiar1_memecoin",
            "ejaguiar1_memecoin", mc_pass,
            "MEMECOIN_DB_USER", "MEMECOIN_DB_PASS",
        )
        cur = c.cursor()
        runq(cur, "Q13_memecoin_pump_distribution", """
            SELECT DATE(snapshot_at) AS d,
              COUNT(*) AS scans,
              ROUND(AVG(price_change_pct_24h),2) AS avg_24h_pct,
              ROUND(MAX(price_change_pct_24h),2) AS max_24h_pct,
              SUM(CASE WHEN price_change_pct_24h > 50 THEN 1 ELSE 0 END) AS pumps_50pct
            FROM mc_daily_snapshots
            WHERE snapshot_at >= NOW() - INTERVAL 14 DAY
            GROUP BY d
            ORDER BY d DESC
        """)
        c.close()
    except Exception as e:
        print(f"memecoin FAIL: {e}")
else:
    print("\n>>> Memecoin SKIPPED — set MEMECOIN_DB_PASS env var to run Q13")

print(f"\nOutput dir: {OUT}")
