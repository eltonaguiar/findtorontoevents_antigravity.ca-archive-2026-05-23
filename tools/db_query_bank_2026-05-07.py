#!/usr/bin/env python3
"""
DB query bank — strategy/edge/forensic deep-dive across ejaguiar1_*.

Runs 12 queries against ejaguiar1_stocks and saves CSVs + summary under
reports/db_query_bank_2026-05-07/.
"""

import csv
import os
import json
from datetime import datetime, timezone
from pathlib import Path

import pymysql

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "reports" / "db_query_bank_2026-05-07"
OUT.mkdir(parents=True, exist_ok=True)

DB_CONF = dict(
    host=os.getenv("AUDIT_DB_HOST", "mysql.50webs.com"),
    user=os.getenv("AUDIT_DB_USER", "ejaguiar1_stocks"),
    password=os.getenv("AUDIT_DB_PASS", "stocks"),
    db=os.getenv("AUDIT_DB_NAME", "ejaguiar1_stocks"),
    connect_timeout=20,
    read_timeout=180,
    charset="utf8mb4",
)

CLOSED_STATUSES = (
    "WON", "LOST", "WIN", "LOSS",
    "TP_HIT", "SL_HIT", "CLOSED_TP", "CLOSED_SL",
    "CLOSED", "EXPIRED", "TIME_EXIT", "FLAT", "STALE",
)
WIN_STATUSES = ("WON", "WIN", "TP_HIT", "CLOSED_TP")

CLOSED_IN = ",".join(f"'{s}'" for s in CLOSED_STATUSES)
WIN_IN = ",".join(f"'{s}'" for s in WIN_STATUSES)


QUERIES = {
    "Q1_bt_fwd_divergence": f"""
        SELECT
          bt.strategy, bt.symbol,
          ROUND(bt.win_rate*100, 2) AS bt_wr,
          ROUND(bt.profit_factor, 3) AS bt_pf,
          bt.total_trades AS bt_n,
          ROUND(SUM(CASE WHEN tp.status IN ({WIN_IN}) THEN 1 ELSE 0 END)
                / NULLIF(COUNT(tp.id),0) * 100, 2) AS fwd_wr,
          ROUND(SUM(GREATEST(tp.pnl_pct,0))
                / NULLIF(SUM(GREATEST(-tp.pnl_pct,0)),0), 3) AS fwd_pf,
          COUNT(tp.id) AS fwd_n,
          ROUND((SUM(CASE WHEN tp.status IN ({WIN_IN}) THEN 1 ELSE 0 END)
                 / NULLIF(COUNT(tp.id),0) * 100) - bt.win_rate*100, 2) AS wr_delta_pp
        FROM bt_backtest_runs bt
        LEFT JOIN trading_picks tp
          ON tp.strategy = bt.strategy AND tp.symbol = bt.symbol
         AND tp.status IN ({CLOSED_IN})
         AND tp.closed_at >= NOW() - INTERVAL 90 DAY
        WHERE bt.total_trades >= 30
        GROUP BY bt.strategy, bt.symbol, bt.win_rate, bt.profit_factor, bt.total_trades
        HAVING fwd_n >= 20 AND wr_delta_pp <= -15
        ORDER BY wr_delta_pp ASC LIMIT 50;
    """,

    "Q2_symbol_edge_map": f"""
        SELECT symbol, category AS asset_class,
          COUNT(DISTINCT strategy) AS strats_traded,
          ROUND(SUM(CASE WHEN status IN ({WIN_IN}) THEN 1 ELSE 0 END)
                / NULLIF(COUNT(*),0) * 100, 2) AS wr,
          ROUND(AVG(pnl_pct), 4) AS avg_pnl,
          ROUND(SUM(GREATEST(pnl_pct,0))
                / NULLIF(SUM(GREATEST(-pnl_pct,0)),0), 3) AS pf,
          COUNT(*) AS n
        FROM trading_picks
        WHERE status IN ({CLOSED_IN})
          AND closed_at >= NOW() - INTERVAL 60 DAY
          AND pnl_pct IS NOT NULL
        GROUP BY symbol, category
        HAVING n >= 20
        ORDER BY wr*LN(n) DESC LIMIT 100;
    """,

    "Q3_time_of_day_wr": f"""
        SELECT HOUR(created_at) AS utc_hr, category AS asset_class,
          ROUND(SUM(CASE WHEN status IN ({WIN_IN}) THEN 1 ELSE 0 END)
                / NULLIF(COUNT(*),0) * 100, 2) AS wr,
          ROUND(AVG(pnl_pct), 4) AS avg_pnl,
          COUNT(*) AS n
        FROM trading_picks
        WHERE status IN ({CLOSED_IN})
          AND closed_at >= NOW() - INTERVAL 90 DAY
        GROUP BY utc_hr, category
        HAVING n >= 30
        ORDER BY category, utc_hr;
    """,

    "Q4_ghost_rows": """
        SELECT strategy, symbol, COUNT(*) AS ghosts,
          ROUND(AVG(TIMESTAMPDIFF(HOUR, created_at, closed_at)), 1) AS avg_hold_h
        FROM trading_picks
        WHERE pnl_pct = 0
          AND status IN ('CLOSED','EXPIRED','FLAT','TIME_EXIT','STALE')
          AND closed_at >= NOW() - INTERVAL 60 DAY
        GROUP BY strategy, symbol
        HAVING ghosts >= 10
        ORDER BY ghosts DESC LIMIT 30;
    """,

    "Q5_strategy_pair_confluence": f"""
        SELECT a.strategy AS s1, b.strategy AS s2,
          COUNT(*) AS overlap_n,
          ROUND(SUM(CASE WHEN a.status IN ({WIN_IN}) AND b.status IN ({WIN_IN})
                         THEN 1 ELSE 0 END) / NULLIF(COUNT(*),0) * 100, 2) AS joint_wr
        FROM trading_picks a
        JOIN trading_picks b
          ON a.symbol = b.symbol
         AND DATE(a.created_at) = DATE(b.created_at)
         AND a.strategy < b.strategy
         AND a.direction = b.direction
        WHERE a.status IN ({CLOSED_IN}) AND b.status IN ({CLOSED_IN})
          AND a.closed_at >= NOW() - INTERVAL 60 DAY
        GROUP BY a.strategy, b.strategy
        HAVING overlap_n >= 15
        ORDER BY joint_wr DESC LIMIT 30;
    """,

    "Q6_sl_hit_clusters": f"""
        SELECT strategy, symbol, category AS asset_class,
          ROUND(SUM(CASE WHEN status IN ('SL_HIT','CLOSED_SL','LOST','LOSS') THEN 1 ELSE 0 END)
                / NULLIF(COUNT(*),0) * 100, 2) AS loss_rate,
          ROUND(AVG(CASE WHEN status IN ('SL_HIT','CLOSED_SL','LOST','LOSS') THEN pnl_pct END), 4) AS avg_loss,
          COUNT(*) AS n
        FROM trading_picks
        WHERE status IN ({CLOSED_IN})
          AND closed_at >= NOW() - INTERVAL 45 DAY
        GROUP BY strategy, symbol, category
        HAVING n >= 15 AND loss_rate >= 50
        ORDER BY loss_rate DESC LIMIT 30;
    """,

    "Q7_va_cohort_persistence": """
        SELECT consensus_tier AS tier, classification AS cls,
          COUNT(*) AS n,
          ROUND(SUM(CASE WHEN status IN ('WON','TP_HIT','CLOSED_TP') THEN 1 ELSE 0 END)
                / NULLIF(COUNT(*),0) * 100, 2) AS wr,
          ROUND(AVG(pnl_pct), 4) AS avg_pnl
        FROM at_consensus_picks
        WHERE status IN ('WON','LOST','EXPIRED','CLOSED','TP_HIT','SL_HIT','CLOSED_TP','CLOSED_SL')
          AND closed_at >= NOW() - INTERVAL 60 DAY
        GROUP BY consensus_tier, classification
        HAVING n >= 10
        ORDER BY wr DESC;
    """,

    "Q8_holdtime_capital_efficiency": f"""
        SELECT
          CASE
            WHEN TIMESTAMPDIFF(HOUR, created_at, closed_at) < 2 THEN '<2h'
            WHEN TIMESTAMPDIFF(HOUR, created_at, closed_at) < 8 THEN '2-8h'
            WHEN TIMESTAMPDIFF(HOUR, created_at, closed_at) < 24 THEN '8-24h'
            WHEN TIMESTAMPDIFF(HOUR, created_at, closed_at) < 72 THEN '24-72h'
            ELSE '72h+' END AS hold_bucket,
          category AS asset_class,
          ROUND(AVG(pnl_pct/GREATEST(TIMESTAMPDIFF(HOUR,created_at,closed_at),0.5)), 4) AS pnl_per_hour,
          ROUND(AVG(pnl_pct), 4) AS avg_pnl,
          ROUND(SUM(CASE WHEN status IN ({WIN_IN}) THEN 1 ELSE 0 END)
                / NULLIF(COUNT(*),0) * 100, 2) AS wr,
          COUNT(*) AS n
        FROM trading_picks
        WHERE status IN ({CLOSED_IN})
          AND closed_at >= NOW() - INTERVAL 60 DAY
          AND TIMESTAMPDIFF(HOUR, created_at, closed_at) > 0
        GROUP BY hold_bucket, category
        HAVING n >= 30
        ORDER BY category, pnl_per_hour DESC;
    """,

    "Q9_live_pairs_no_bt": f"""
        SELECT live.strategy, live.symbol, live.n_live, live.live_wr
        FROM (
          SELECT strategy, symbol, COUNT(*) AS n_live,
                 ROUND(SUM(CASE WHEN status IN ({WIN_IN}) THEN 1 ELSE 0 END)
                       / NULLIF(COUNT(*),0) * 100, 2) AS live_wr
          FROM trading_picks
          WHERE status IN ({CLOSED_IN})
            AND closed_at >= NOW() - INTERVAL 60 DAY
          GROUP BY strategy, symbol
          HAVING n_live >= 15
        ) live
        LEFT JOIN bt_backtest_runs bt
          ON bt.strategy = live.strategy AND bt.symbol = live.symbol
        WHERE bt.id IS NULL
        ORDER BY live.n_live DESC LIMIT 50;
    """,

    "Q10_stranded_bt_alpha": f"""
        SELECT bt.archetype AS strategy, bt.symbol,
          ROUND(bt.profit_factor, 3) AS bt_pf,
          ROUND(bt.win_rate*100, 2) AS bt_wr,
          bt.total_trades AS bt_n,
          ROUND(bt.sharpe, 3) AS bt_sharpe
        FROM at_large_backtest_results bt
        WHERE bt.profit_factor >= 1.5
          AND bt.total_trades >= 100
          AND NOT EXISTS (
            SELECT 1 FROM trading_picks tp2
            WHERE tp2.strategy = bt.archetype AND tp2.symbol = bt.symbol
              AND tp2.status IN ({CLOSED_IN})
          )
        ORDER BY bt.profit_factor * LN(bt.total_trades) DESC LIMIT 30;
    """,

    "Q14_source_system_drift": f"""
        SELECT source_system,
          ROUND(SUM(CASE WHEN status IN ({WIN_IN}) THEN 1 ELSE 0 END)
                / NULLIF(COUNT(*),0) * 100, 2) AS wr,
          ROUND(AVG(pnl_pct), 4) AS avg_pnl,
          ROUND(SUM(GREATEST(pnl_pct,0))
                / NULLIF(SUM(GREATEST(-pnl_pct,0)),0), 3) AS pf,
          COUNT(*) AS n
        FROM trading_picks
        WHERE status IN ({CLOSED_IN})
          AND closed_at >= NOW() - INTERVAL 60 DAY
          AND pnl_pct IS NOT NULL
        GROUP BY source_system
        HAVING n >= 50
        ORDER BY wr DESC;
    """,

    "Q15_filter_gate_efficacy": """
        SELECT filter_reason AS gate, asset_class, COUNT(*) AS rejects
        FROM at_filter_log
        WHERE created_at >= NOW() - INTERVAL 30 DAY
        GROUP BY filter_reason, asset_class
        ORDER BY rejects DESC LIMIT 50;
    """,
}


def run_q(cur, name, sql):
    print(f"--- {name} ---", flush=True)
    try:
        cur.execute(sql)
        cols = [c[0] for c in cur.description]
        rows = cur.fetchall()
        out_path = OUT / f"{name}.csv"
        with open(out_path, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(cols)
            for r in rows:
                w.writerow(r)
        print(f"   rows={len(rows)}  saved={out_path.name}")
        return {"name": name, "rows": len(rows), "cols": cols}
    except Exception as e:
        print(f"   ERR: {type(e).__name__}: {str(e)[:200]}")
        return {"name": name, "error": f"{type(e).__name__}: {str(e)[:200]}"}


def main():
    print(f"Connecting to {DB_CONF['host']}/{DB_CONF['db']} ...", flush=True)
    c = pymysql.connect(**DB_CONF)
    cur = c.cursor()
    summary = {
        "started": datetime.now(timezone.utc).isoformat(),
        "host": DB_CONF["host"],
        "db": DB_CONF["db"],
        "queries": [],
    }
    for name, sql in QUERIES.items():
        summary["queries"].append(run_q(cur, name, sql))
    summary["finished"] = datetime.now(timezone.utc).isoformat()
    with open(OUT / "_summary.json", "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2, default=str)
    print(f"\nDone. Output dir: {OUT}")
    c.close()


if __name__ == "__main__":
    main()
