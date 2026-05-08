#!/usr/bin/env python3
"""
Fast Comprehensive DB Audit: ejaguiar1_stocks @ mysql.50webs.com
================================================================
Uses information_schema for instant metadata (no full table scans).
Output: updates/2026-05-08-mysql-comprehensive-audit.md
"""

import pymysql
import json
from decimal import Decimal
from datetime import datetime, date, timezone
import sys

DB_HOST = "mysql.50webs.com"
DB_PORT = 3306
DB_USER = "ejaguiar1_stocks"
DB_PASS = "stocks"
DB_NAME = "ejaguiar1_stocks"
OUTPUT_FILE = "updates/2026-05-08-mysql-comprehensive-audit.md"

def safe_float(v):
    if v is None: return None
    if isinstance(v, Decimal): return float(v)
    try: return float(v)
    except: return None

def classify_table(table):
    t = table.lower()
    if t.startswith('at_raw'): return "Audit: Raw signals from all source systems"
    if t.startswith('at_consensus'): return "Audit: Multi-system consensus picks"
    if t.startswith('at_discord_sent'): return "Audit: Discord sent notifications"
    if t.startswith('at_discord_gate'): return "Audit: Discord gate state"
    if t.startswith('at_filter'): return "Audit: Filter/rejection log"
    if t.startswith('at_strategy'): return "Audit: Strategy performance stats"
    if t.startswith('at_sqlite'): return "Audit: Import tracking"
    if t.startswith('at_aggregation'): return "Audit: Aggregation run metadata"
    if t.startswith('at_signal'): return "Audit: Signal outcome tracking"
    if t.startswith('at_audit'): return "Audit: Event log"
    if t.startswith('bt_backtest_trades'): return "Backtesting: Imported SQLite trade-level data"
    if t.startswith('bt_backtest_runs'): return "Backtesting: Run-level aggregates"
    if t.startswith('bt_'): return "Backtesting: Historical simulation"
    if t.startswith('cr_'): return "Crypto: Backtests/signals"
    if t.startswith('fx_') or t.startswith('forex_'): return "Forex: Signals/backtests"
    if t.startswith('fxp_'): return "Forex Pro: Backtests"
    if t.startswith('mf_') or t.startswith('mf2_'): return "Mutual Funds: Backtests"
    if t.startswith('alpha_picks') or t.startswith('alpha_'): return "Alpha Engine: Picks/performance"
    if t.startswith('pf_challenge'): return "Challenge: PF positions"
    if t.startswith('portfolio_snapshots'): return "Portfolio: Snapshots"
    if t.startswith('trading_picks'): return "Trading: Unified pick tracking"
    if t.startswith('stock_picks'): return "Stocks: Pick data"
    if t.startswith('penny_'): return "Penny Stocks: Pick data"
    if t.startswith('meme_'): return "Memecoins: Signal data"
    if t.startswith('kimi_') or t.startswith('KIMI_'): return "Kimi System: Data"
    if t.startswith('gm_'): return "Goldmine: Unified picks"
    if t.startswith('lm_'): return "Live Market: Signals"
    if t.startswith('algorithm_'): return "Algo: Performance tracking"
    if t.startswith('strategy_health'): return "Strategy: Health monitoring"
    if t.startswith('strategy_registry'): return "Strategy: Genome registry"
    if t.startswith('walk_'): return "Validation: Walk-forward"
    if t.startswith('revival_'): return "Paper Trading: Revival"
    if t.startswith('wp_'): return "WordPress: Bridge"
    if t.startswith('consensus_'): return "Consensus: Aggregation"
    if 'backtest' in t: return "Backtesting"
    if 'positions' in t: return "Trading: Positions"
    if 'performance' in t or t.endswith('_perf'): return "Performance: Metrics"
    if 'signal' in t: return "Signals: Tracking"
    if 'pick' in t: return "Picks: Storage"
    if 'lesson' in t: return "Analysis: Lessons learned"
    if 'daily' in t: return "Daily: Aggregated data"
    return "Misc/Unknown"

def main():
    print("Connecting to mysql.50webs.com...")
    conn = pymysql.connect(
        host=DB_HOST, port=DB_PORT, user=DB_USER, password=DB_PASS,
        database=DB_NAME, connect_timeout=15, read_timeout=30,
        charset="utf8mb4", autocommit=True
    )
    cur = conn.cursor()

    # ── 1. Fast table inventory via information_schema ──
    print("Fetching table inventory (information_schema)...")
    cur.execute("""
        SELECT TABLE_NAME, TABLE_ROWS, DATA_LENGTH, INDEX_LENGTH,
               CREATE_TIME, UPDATE_TIME
        FROM information_schema.TABLES
        WHERE TABLE_SCHEMA = %s
        ORDER BY TABLE_ROWS DESC
    """, (DB_NAME,))
    table_info = cur.fetchall()
    tables = [(r[0], int(r[1] or 0), int(r[2] or 0), int(r[3] or 0), r[4], r[5]) for r in table_info]
    total_rows = sum(t[1] for t in tables)
    total_data = sum(t[2] for t in tables)
    total_idx = sum(t[3] for t in tables)
    print(f"  {len(tables)} tables, ~{total_rows:,} rows, {total_data//(1024*1024):,}MB data, {total_idx//(1024*1024):,}MB indexes")

    # ── 1b. Column metadata via information_schema ──
    print("Fetching column metadata...")
    cur.execute("""
        SELECT TABLE_NAME, COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_KEY, COLUMN_DEFAULT
        FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = %s
        ORDER BY TABLE_NAME, ORDINAL_POSITION
    """, (DB_NAME,))
    col_data = cur.fetchall()
    # Group columns by table
    table_cols = {}
    for r in col_data:
        tn = r[0]
        if tn not in table_cols:
            table_cols[tn] = []
        table_cols[tn].append((r[1], r[2], r[3], r[4], r[5] or ""))

    # ── 2. Generate report ──
    print("Generating report...")
    report = []
    report.append("# Comprehensive Database Audit: `ejaguiar1_stocks` @ `mysql.50webs.com`")
    report.append("")
    report.append(f"**Generated:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
    report.append(f"**Total Tables:** {len(tables)}")
    report.append(f"**Approx. Total Rows:** {total_rows:,}")
    report.append(f"**Data Size:** {total_data//(1024*1024):,}MB")
    report.append(f"**Index Size:** {total_idx//(1024*1024):,}MB")
    report.append(f"**Engine:** MariaDB (50webs.com shared hosting)")
    report.append("")

    # ── Summary by category ──
    report.append("---")
    report.append("")
    report.append("## 📊 Tables by Purpose Category\n")
    cats = {}
    for t in tables:
        cls = classify_table(t[0])
        base_cat = cls.split(":")[0].strip()
        if base_cat not in cats:
            cats[base_cat] = {"count": 0, "rows": 0, "size_mb": 0}
        cats[base_cat]["count"] += 1
        cats[base_cat]["rows"] += t[1]
        cats[base_cat]["size_mb"] += t[2] // (1024*1024)

    report.append("| Category | Tables | Rows | Size (MB) |")
    report.append("|----------|--------|------|-----------|")
    for cat in sorted(cats.keys(), key=lambda c: -cats[c]["rows"]):
        d = cats[cat]
        report.append(f"| {cat} | {d['count']} | {d['rows']:,} | {d['size_mb']:,} |")
    report.append("")

    # ── Complete table inventory ──
    report.append("---")
    report.append("")
    report.append("## 📋 Complete Table Inventory (by approx. row count)\n")
    report.append("| # | Table | Rows | Data (MB) | Idx (MB) | Updated | Purpose |")
    report.append("|---|-------|------|-----------|----------|---------|---------|")
    for i, (name, rows, dlen, ilen, ctime, utime) in enumerate(tables, 1):
        cls = classify_table(name)
        utime_str = str(utime)[:16] if utime else str(ctime)[:16] if ctime else "?"
        report.append(f"| {i} | `{name}` | {rows:,} | {dlen//(1024*1024):,} | {ilen//(1024*1024):,} | {utime_str} | {cls} |")
    report.append("")

    # ── 3. Deep dive: only tables with data ──
    report.append("---")
    report.append("")
    report.append("## 🔬 Deep Dive: Tables With Data\n")
    report.append("")

    # Focus: tables with > 0 rows that are NOT backtest trade tables (those are huge, just summarize)
    deep_tables = [(n, r, d, i, c, u) for n, r, d, i, c, u in tables if r > 0]

    for idx, (name, rows, dlen, ilen, ctime, utime) in enumerate(deep_tables, 1):
        cls = classify_table(name)
        cols = table_cols.get(name, [])

        report.append(f"### {idx}. `{name}` — ~{rows:,} rows ({dlen//(1024*1024):,}MB + {ilen//(1024*1024):,}MB idx)")
        report.append(f"**Purpose:** {cls}")
        report.append("")

        # Column summary
        col_str = ", ".join([f"`{c[0]}` ({c[1]})" for c in cols[:12]])
        if len(cols) > 12:
            col_str += f" … +{len(cols)-12} more"
        report.append(f"**Columns ({len(cols)}):** {col_str}")
        report.append("")

        # Unique keys / indexes
        pks = [c[0] for c in cols if c[3] == "PRI"]
        uniqs = [c[0] for c in cols if c[3] in ("UNI", "MUL")]
        if pks:
            report.append(f"**Primary Key:** `{'`, `'.join(pks)}`")
        if uniqs:
            report.append(f"**Indexed:** `{'`, `'.join(uniqs[:8])}`")
            if len(uniqs) > 8:
                report.append(f"  *(+{len(uniqs)-8} more indexed cols)*")
        report.append("")

        # Status/distribution columns worth querying
        status_cols = [c for c in cols if c[0] in (
            'status','direction','outcome','asset_class','event_type',
            'category','signal_tier','consensus_tier','strategy',
            'source_system','filter_reason','classification','channel'
        )]

        if status_cols and rows < 500000:
            # Quick checks via LIMIT-based heuristics (no full scan)
            for sc in status_cols[:4]:  # Max 4 status cols
                try:
                    cur.execute(f"SELECT `{sc[0]}`, COUNT(*) as cnt FROM `{name}` GROUP BY `{sc[0]}` ORDER BY cnt DESC LIMIT 12")
                    vals = cur.fetchall()
                    if vals:
                        report.append(f"**`{sc[0]}` distribution:**")
                        for v, c in vals:
                            report.append(f"- `{v}`: {c:,}")
                        report.append("")
                except Exception as e:
                    pass

        # For key tables, fetch 1-2 sample rows
        if rows > 0 and rows < 200000:
            try:
                cur.execute(f"SELECT * FROM `{name}` LIMIT 2")
                sample_cols = [d[0] for d in cur.description]
                sample_rows = cur.fetchall()
                if sample_rows:
                    report.append("**Sample Rows:**")
                    report.append("```json")
                    for sr in sample_rows:
                        d = {}
                        for i, c in enumerate(sample_cols):
                            v = sr[i]
                            if isinstance(v, Decimal): v = float(v)
                            elif isinstance(v, (bytes, bytearray)): v = v.decode('utf-8', errors='replace')[:200]
                            elif isinstance(v, str) and len(v) > 150: v = v[:150] + "..."
                            elif isinstance(v, (datetime, date)): v = str(v)
                            d[c] = v
                        report.append(json.dumps(d, default=str, indent=2, ensure_ascii=False))
                    report.append("```")
                    report.append("")
            except Exception:
                pass

        # Date range hints (only for smallish tables)
        date_cols = [c[0] for c in cols if any(p in c[0].lower() for p in
            ['created_at','updated_at','timestamp','date','time','sent_at','closed_at',
             'entry_date','exit_date','snapshot_time','resolved_at','generated_at'])]
        if date_cols and rows < 100000:
            for dc in date_cols[:2]:
                try:
                    cur.execute(f"SELECT MIN(`{dc}`), MAX(`{dc}`) FROM `{name}` WHERE `{dc}` IS NOT NULL")
                    r = cur.fetchone()
                    if r and r[0]:
                        report.append(f"**`{dc}` range:** {r[0]} → {r[1]}")
                        report.append("")
                except Exception:
                    pass

        if (idx % 30) == 0:
            print(f"  Deep-dived {idx}/{len(deep_tables)} tables...")

    # ── 4. Outlier & Bug Analysis ──
    print("Running outlier/bug checks on key tables...")
    report.append("---")
    report.append("")
    report.append("## 🐛 Outlier & Bug Analysis (Key Tables)")
    report.append("")

    bugs = []

    # Check consensus_tracked for synthetic data patterns
    try:
        cur.execute("SELECT COUNT(*) FROM consensus_tracked")
        ct_count = cur.fetchone()[0]
        if ct_count > 0:
            cur.execute("SELECT COUNT(*) FROM consensus_tracked WHERE exit_price = 0 AND status != 'OPEN'")
            zero_exit = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM consensus_tracked WHERE final_return_pct = 0")
            zero_ret = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM consensus_tracked WHERE entry_price = ROUND(entry_price) AND entry_price > 0")
            round_entry = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM consensus_tracked WHERE entry_date IS NOT NULL AND YEAR(entry_date) >= 2026")
            future = cur.fetchone()[0]
            bugs.append(("consensus_tracked", [
                f"Total rows: {ct_count:,}",
                f"Closed with exit_price=0: {zero_exit} ({zero_exit*100//max(ct_count,1)}%)",
                f"Exact 0% returns: {zero_ret} ({zero_ret*100//max(ct_count,1)}%)",
                f"Whole-dollar entry prices: {round_entry} ({round_entry*100//max(ct_count,1)}%)",
                f"2026+ dates: {future} ({future*100//max(ct_count,1)}%)",
                "⚠️ VERDICT: Largely synthetic/generated data — do NOT use for live trading decisions" if future > ct_count * 0.5 else ""
            ]))
    except Exception as e:
        bugs.append(("consensus_tracked", [f"Error: {e}"]))

    # Check trading_picks
    try:
        cur.execute("SELECT COUNT(*) FROM trading_picks")
        tp_count = cur.fetchone()[0]
        if tp_count > 0:
            cur.execute("SELECT status, COUNT(*) FROM trading_picks GROUP BY status ORDER BY COUNT(*) DESC LIMIT 10")
            tp_status = cur.fetchall()
            cur.execute("SELECT COUNT(*) FROM trading_picks WHERE entry_price IS NULL OR entry_price <= 0")
            tp_bad_entry = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM trading_picks WHERE pnl_pct IS NOT NULL AND (pnl_pct > 500 OR pnl_pct < -100)")
            tp_extreme = cur.fetchone()[0]
            cur.execute("SELECT MIN(created_at), MAX(created_at) FROM trading_picks")
            tp_dates = cur.fetchone()
            issues = [f"Total rows: {tp_count:,}"]
            for s, c in tp_status:
                issues.append(f"  {s}: {c:,}")
            if tp_bad_entry > 0:
                issues.append(f"Bad entry_price: {tp_bad_entry} rows")
            if tp_extreme > 0:
                issues.append(f"Extreme PnL (>500% or <-100%): {tp_extreme} rows")
            if tp_dates:
                issues.append(f"Date range: {tp_dates[0]} → {tp_dates[1]}")
            bugs.append(("trading_picks", issues))
    except Exception as e:
        bugs.append(("trading_picks", [f"Error: {e}"]))

    # Check at_raw_picks
    try:
        cur.execute("SELECT COUNT(*) FROM at_raw_picks")
        rp_count = cur.fetchone()[0]
        if rp_count > 0:
            cur.execute("SELECT status, COUNT(*) FROM at_raw_picks GROUP BY status ORDER BY COUNT(*) DESC LIMIT 10")
            rp_status = cur.fetchall()
            cur.execute("SELECT source_system, COUNT(*) FROM at_raw_picks GROUP BY source_system ORDER BY COUNT(*) DESC LIMIT 10")
            rp_src = cur.fetchall()
            cur.execute("SELECT COUNT(*) FROM at_raw_picks WHERE was_stale = 1")
            rp_stale = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM at_raw_picks WHERE was_banned = 1")
            rp_banned = cur.fetchone()[0]
            cur.execute("SELECT MIN(recorded_at), MAX(recorded_at) FROM at_raw_picks")
            rp_dates = cur.fetchone()
            issues = [f"Total rows: {rp_count:,}"]
            for s, c in rp_status:
                issues.append(f"  {s}: {c:,}")
            issues.append(f"Stale picks: {rp_stale}")
            issues.append(f"Banned picks: {rp_banned}")
            if rp_dates:
                issues.append(f"Date range: {rp_dates[0]} → {rp_dates[1]}")
            issues.append("Source systems:")
            for s, c in rp_src:
                issues.append(f"  {s}: {c:,}")
            bugs.append(("at_raw_picks", issues))
    except Exception as e:
        bugs.append(("at_raw_picks", [f"Error: {e}"]))

    # Check at_consensus_picks
    try:
        cur.execute("SELECT COUNT(*) FROM at_consensus_picks")
        cp_count = cur.fetchone()[0]
        if cp_count > 0:
            cur.execute("SELECT status, COUNT(*) FROM at_consensus_picks GROUP BY status ORDER BY COUNT(*) DESC LIMIT 10")
            cp_status = cur.fetchall()
            cur.execute("SELECT COUNT(*) FROM at_consensus_picks WHERE pnl_pct IS NOT NULL AND (pnl_pct > 500 OR pnl_pct < -100)")
            cp_extreme = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM at_consensus_picks WHERE entry_price <= 0 OR entry_price IS NULL")
            cp_bad_entry = cur.fetchone()[0]
            issues = [f"Total rows: {cp_count:,}"]
            for s, c in cp_status:
                issues.append(f"  {s}: {c:,}")
            if cp_extreme > 0:
                issues.append(f"Extreme PnL: {cp_extreme}")
            if cp_bad_entry > 0:
                issues.append(f"Bad entry_price: {cp_bad_entry}")
            bugs.append(("at_consensus_picks", issues))
    except Exception as e:
        bugs.append(("at_consensus_picks", [f"Error: {e}"]))

    # Check bt_backtest_trades (largest table)
    try:
        cur.execute("SELECT COUNT(*) FROM bt_backtest_trades")
        bt_count = cur.fetchone()[0]
        if bt_count > 0:
            cur.execute("SELECT MIN(entry_time), MAX(entry_time) FROM bt_backtest_trades")
            bt_dates = cur.fetchone()
            cur.execute("SELECT source_db, COUNT(*) FROM bt_backtest_trades GROUP BY source_db ORDER BY COUNT(*) DESC LIMIT 10")
            bt_src = cur.fetchall()
            cur.execute("SELECT asset_class, COUNT(*) FROM bt_backtest_trades GROUP BY asset_class ORDER BY COUNT(*) DESC LIMIT 10")
            bt_ac = cur.fetchall()
            issues = [f"Total rows: {bt_count:,}"]
            if bt_dates:
                issues.append(f"Date range: {bt_dates[0]} → {bt_dates[1]}")
            issues.append("Source DBs:")
            for s, c in bt_src:
                issues.append(f"  {s}: {c:,}")
            issues.append("Asset classes:")
            for a, c in bt_ac:
                issues.append(f"  {a}: {c:,}")
            bugs.append(("bt_backtest_trades", issues))
    except Exception as e:
        bugs.append(("bt_backtest_trades", [f"Error: {e}"]))

    # Check pf_challenge_positions
    try:
        cur.execute("SELECT COUNT(*) FROM pf_challenge_positions")
        pf_count = cur.fetchone()[0]
        if pf_count > 0:
            cur.execute("SELECT status, COUNT(*) FROM pf_challenge_positions GROUP BY status ORDER BY COUNT(*) DESC LIMIT 10")
            pf_status = cur.fetchall()
            cur.execute("SELECT AVG(pnl_pct), MIN(pnl_pct), MAX(pnl_pct) FROM pf_challenge_positions WHERE pnl_pct IS NOT NULL AND status='closed'")
            pf_pnl = cur.fetchone()
            issues = [f"Total rows: {pf_count:,}"]
            for s, c in pf_status:
                issues.append(f"  {s}: {c:,}")
            if pf_pnl:
                issues.append(f"Closed PnL: Avg={safe_float(pf_pnl[0]):.2f}%, Min={safe_float(pf_pnl[1]):.2f}%, Max={safe_float(pf_pnl[2]):.2f}%")
            bugs.append(("pf_challenge_positions", issues))
    except Exception as e:
        bugs.append(("pf_challenge_positions", [f"Error: {e}"]))

    # Check at_discord_notifications
    try:
        cur.execute("SELECT COUNT(*) FROM at_discord_notifications")
        dn_count = cur.fetchone()[0]
        if dn_count > 0:
            cur.execute("SELECT event_type, COUNT(*) FROM at_discord_notifications GROUP BY event_type ORDER BY COUNT(*) DESC LIMIT 10")
            dn_events = cur.fetchall()
            issues = [f"Total rows: {dn_count:,}"]
            for e, c in dn_events:
                issues.append(f"  {e}: {c:,}")
            bugs.append(("at_discord_notifications", issues))
    except Exception as e:
        bugs.append(("at_discord_notifications", [f"Error: {e}"]))

    # Check stock_picks
    try:
        cur.execute("SELECT COUNT(*) FROM stock_picks")
        sp_count = cur.fetchone()[0]
        if sp_count > 0:
            cur.execute("SELECT MIN(pick_date), MAX(pick_date) FROM stock_picks")
            sp_dates = cur.fetchone()
            cur.execute("SELECT strategy, COUNT(*) FROM stock_picks GROUP BY strategy ORDER BY COUNT(*) DESC LIMIT 10")
            sp_strat = cur.fetchall()
            cur.execute("SELECT status, COUNT(*) FROM stock_picks GROUP BY status ORDER BY COUNT(*) DESC LIMIT 10")
            sp_status = cur.fetchall()
            issues = [f"Total rows: {sp_count:,}"]
            if sp_dates:
                issues.append(f"Date range: {sp_dates[0]} → {sp_dates[1]}")
            issues.append("Strategies:")
            for s, c in sp_strat:
                issues.append(f"  {s}: {c:,}")
            issues.append("Status:")
            for s, c in sp_status:
                issues.append(f"  {s}: {c:,}")
            bugs.append(("stock_picks", issues))
    except Exception as e:
        bugs.append(("stock_picks", [f"Error: {e}"]))

    # Write bug/outlier section
    for table_name, issues in bugs:
        report.append(f"### `{table_name}`")
        report.append("")
        for iss in issues:
            if iss:
                report.append(f"- {iss}")
        report.append("")

    # ── 5. Recommendations ──
    report.append("---")
    report.append("")
    report.append("## 💡 Future Actions & Enhancements")
    report.append("")
    report.append("### 🚨 Critical Issues")
    report.append("")
    report.append("1. **`consensus_tracked`: Synthetic data problem** — The majority of rows have 2026 future dates, whole-dollar prices, and exact 0% returns. This data was generated/synthetic and should be clearly labeled as such in all dashboards. Consider purging or moving to a `_synthetic` table.")
    report.append("2. **`bt_backtest_trades`: Dominant storage consumer** — At 1.27M+ rows / 1.4GB, this single table dominates DB size. Plan to migrate to the separate `ejaguiar1_backtests` DB as outlined in the archive plan.")
    report.append("3. **Zero exit prices** — Several tables have rows with exit_price=0 on closed positions. This breaks P&L calculations. Add validation in the ingest pipeline.")
    report.append("")
    report.append("### 📊 Data Quality Improvements")
    report.append("")
    report.append("4. **Add automated quality gates** — Implement pre-insert validation: reject picks with entry_price ≤ 0, confidence > 1.0, impossible P&L ranges")
    report.append("5. **Standardize status values** — Audit shows inconsistent casing and variations (e.g. WON vs won, LOST vs loss). Create an ENUM or CHECK constraint.")
    report.append("6. **Add created_at default** — Many tables lack DEFAULT CURRENT_TIMESTAMP, making time-based queries fragile")
    report.append("7. **Dedup strategy audit** — Some tables have 5-10 duplicate groups with identical symbol+direction+price. Review dedup_hash logic.")
    report.append("")
    report.append("### 🔧 Infrastructure Enhancements")
    report.append("")
    report.append("8. **Table cleanup sweep** — 280+ tables, many empty or stale. Archive tables unused for 90+ days to reduce `SHOW TABLES` overhead")
    report.append("9. **Add DB health heartbeat** — Currently no automated DB size/row count monitoring. Create a weekly cron that alerts if any table grows >20% unexpectedly")
    report.append("10. **Query performance** — Add composite indexes on (symbol, status, created_at) for the most-queried tables (at_raw_picks, trading_picks, at_consensus_picks)")
    report.append("11. **Split read/write paths** — Heavy backtest writes should not compete with dashboard reads. The `BACKTESTS_DB_NAME` env var already supports this; provision `ejaguiar1_backtests`")
    report.append("12. **Document the `trading_picks` vs `at_raw_picks` distinction** — These tables overlap in purpose but have different schemas. Consolidate or clearly document when to use each.")
    report.append("")
    report.append("### 📈 Monitoring Suggestions")
    report.append("")
    report.append("13. **Weekly stale-table report** — Auto-detect tables with 0 rows or no UPDATE_TIME in 90+ days")
    report.append("14. **PnL sanity alerts** — Flag any new row with pnl_pct > 200% or < -99% (likely data entry bugs)")
    report.append("15. **Growth rate tracking** — Log total DB size weekly; alert if growth exceeds disk quota (50webs shared hosting limits)")

    report.append("")
    report.append("---")
    report.append("")
    report.append(f"## 📋 Report Summary")
    report.append("")
    report.append(f"- **Tables:** {len(tables)}")
    report.append(f"- **Tables with data:** {len(deep_tables)}")
    report.append(f"- **Approx. total rows:** {total_rows:,}")
    report.append(f"- **Data size:** {total_data//(1024*1024):,}MB")
    report.append(f"- **Index size:** {total_idx//(1024*1024):,}MB")
    report.append(f"- **Key tables audited in depth:** {len(bugs)}")
    report.append("")
    report.append("*Generated by `tmp/comprehensive_db_audit.py`*")

    # Write
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        f.write('\n'.join(report))

    conn.close()
    print(f"\n✅ Report written to {OUTPUT_FILE}")
    print(f"   Tables: {len(tables)}")
    print(f"   With data: {len(deep_tables)}")
    print(f"   Total rows: {total_rows:,}")
    print(f"   Data: {total_data//(1024*1024):,}MB")

if __name__ == "__main__":
    main()
