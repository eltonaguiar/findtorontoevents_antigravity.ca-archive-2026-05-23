"""Meta-Strategy Permutation Engine v1.0

Generates every meaningful combination of signal sources, tests them against
historical signal_log outcomes, and identifies statistically significant winners.

Architecture:
  1. Read all system signals from signal_recorder/data/signal_log.db
  2. Generate 2-way, 3-way, 4-way combos + inverse combos
  3. For each combo: compute consensus signal, evaluate against real outcomes
  4. Apply $1000 paper portfolio simulation with realistic fees
  5. Statistical significance testing (binomial p-value, Sharpe, profit factor)
  6. Elimination / resurrection lifecycle management
  7. ML meta-learner training on combo features

Combo types:
  - MAJORITY: 2+ systems agree → signal
  - UNANIMOUS: all systems agree → signal
  - WEIGHTED: confidence-weighted vote → signal
  - CASCADE: primary confirms → secondary confirms → signal
  - INVERSE: flip losing system signals (contrarian)
  - CONSENSUS_PLUS_INVERSE: winner system + inverted loser
"""
import json
import math
import sqlite3
from itertools import combinations
from datetime import datetime, timezone, timedelta
from collections import defaultdict
from pathlib import Path

from meta_strategy.db import (
    get_db, register_permutation, save_result,
    eliminate_combo, resurrect_combo, get_active_permutations
)

# ── Configuration ──────────────────────────────────────────────
MAX_COMBO_SIZE = 4          # up to 4-way combos
MIN_TRADES = 5              # minimum trades for evaluation
P_VALUE_THRESHOLD = 0.10    # relaxed initially (tighten to 0.05 after data grows)
WIN_RATE_THRESHOLD = 0.52   # must beat 50% + fees
SHARPE_THRESHOLD = 0.3      # minimum Sharpe ratio
MAX_DD_THRESHOLD = 0.30     # max 30% drawdown
PROFIT_FACTOR_THRESHOLD = 1.1  # gross wins / gross losses

# Portfolio simulation
INITIAL_CAPITAL = 1000.0
POSITION_SIZE_PCT = 0.02    # 2% per trade ($20 on $1000)
FEE_PCT = 0.0075            # 0.75% round-trip (taker + slippage + spread)
TP_PCT = 0.05               # 5% take profit
SL_PCT = 0.03               # 3% stop loss

# Elimination
MAX_CONSECUTIVE_FAILURES = 5
PROBATION_THRESHOLD = 3     # 3 consecutive failures → probation

# Time windows for confluence
CONFLUENCE_WINDOWS = [60, 240, 1440]  # 1h, 4h, 24h

# Signal log DB
SIGNAL_DB_PATH = Path(__file__).parent.parent / "signal_recorder" / "data" / "signal_log.db"


def _binomial_p_value(wins: int, total: int, null_prob: float = 0.50) -> float:
    """One-sided binomial test: P(X >= wins | p=null_prob)."""
    if total == 0:
        return 1.0
    p_value = 0.0
    for k in range(wins, total + 1):
        binom_coeff = math.comb(total, k)
        p_value += binom_coeff * (null_prob ** k) * ((1 - null_prob) ** (total - k))
    return p_value


def _calc_sharpe(pnls: list) -> float:
    """Annualized Sharpe ratio."""
    if len(pnls) < 2:
        return 0.0
    mean = sum(pnls) / len(pnls)
    variance = sum((x - mean) ** 2 for x in pnls) / (len(pnls) - 1)
    std = variance ** 0.5
    if std == 0:
        return 0.0
    return round(mean / std * (252 ** 0.5), 4)


def _calc_sortino(pnls: list) -> float:
    """Annualized Sortino ratio (downside deviation only)."""
    if len(pnls) < 2:
        return 0.0
    mean = sum(pnls) / len(pnls)
    downside = [min(0, p - mean) ** 2 for p in pnls]
    dd = (sum(downside) / len(downside)) ** 0.5
    if dd == 0:
        return 0.0
    return round(mean / dd * (252 ** 0.5), 4)


def _calc_profit_factor(pnls: list) -> float:
    """Gross profit / gross loss."""
    gross_profit = sum(p for p in pnls if p > 0)
    gross_loss = abs(sum(p for p in pnls if p < 0))
    if gross_loss == 0:
        return 99.0 if gross_profit > 0 else 0.0
    return round(gross_profit / gross_loss, 4)


def _calc_max_drawdown(pnls: list) -> float:
    """Max drawdown from cumulative returns."""
    if not pnls:
        return 0.0
    equity = 1.0
    peak = 1.0
    max_dd = 0.0
    for pnl in pnls:
        equity *= (1 + pnl / 100)
        peak = max(peak, equity)
        dd = (peak - equity) / peak
        max_dd = max(max_dd, dd)
    return round(max_dd * 100, 4)


def _calc_kelly(win_rate: float, avg_win: float, avg_loss: float) -> float:
    """Kelly criterion fraction."""
    if avg_loss == 0 or win_rate <= 0:
        return 0.0
    b = avg_win / abs(avg_loss)
    kelly = win_rate - (1 - win_rate) / b
    return round(max(0, min(kelly, 0.25)) * 100, 2)  # cap at 25%


def _simulate_portfolio(pnls: list) -> dict:
    """Simulate $1000 paper portfolio with fees."""
    capital = INITIAL_CAPITAL
    peak = capital
    max_dd = 0.0

    for pnl_pct in pnls:
        # Apply fee on entry+exit
        net_pnl = pnl_pct - (FEE_PCT * 100)
        trade_pnl = capital * POSITION_SIZE_PCT * (net_pnl / 100)
        capital += trade_pnl
        peak = max(peak, capital)
        dd = (peak - capital) / peak if peak > 0 else 0
        max_dd = max(max_dd, dd)

    return {
        "portfolio_final": round(capital, 2),
        "portfolio_return_pct": round((capital - INITIAL_CAPITAL) / INITIAL_CAPITAL * 100, 2),
        "max_drawdown_pct": round(max_dd * 100, 2),
    }


def load_signal_data() -> dict:
    """Load all signals + outcomes from signal_log.db."""
    if not SIGNAL_DB_PATH.exists():
        print(f"Signal log not found: {SIGNAL_DB_PATH}")
        return {"signals": [], "systems": [], "symbols": []}

    conn = sqlite3.connect(str(SIGNAL_DB_PATH))
    conn.row_factory = sqlite3.Row

    # Get signals with 24h outcomes
    rows = conn.execute("""
        SELECT sl.id, sl.timestamp, sl.symbol, sl.system_id, sl.signal,
               sl.strength, sl.price_at_signal, so.pnl_pct, so.check_minutes
        FROM signal_log sl
        JOIN signal_outcomes so ON so.signal_log_id = sl.id
        WHERE sl.signal IN ('BUY', 'SELL')
          AND sl.price_at_signal IS NOT NULL
        ORDER BY sl.timestamp
    """).fetchall()

    signals = [dict(r) for r in rows]
    systems = sorted(set(s["system_id"] for s in signals))
    symbols = sorted(set(s["symbol"] for s in signals))

    conn.close()
    return {"signals": signals, "systems": systems, "symbols": symbols}


def _build_time_buckets(signals: list, window_minutes: int) -> dict:
    """Group signals into time windows for confluence detection."""
    buckets = defaultdict(list)
    for sig in signals:
        ts = datetime.fromisoformat(sig["timestamp"].replace("Z", "+00:00"))
        # Bucket by symbol + time window
        bucket_mins = window_minutes
        bucket_idx = int(ts.timestamp() / (bucket_mins * 60))
        bucket_key = (sig["symbol"], bucket_idx)
        buckets[bucket_key].append(sig)
    return buckets


def generate_permutations(systems: list) -> list:
    """Generate all meaningful permutations of systems."""
    permutations = []

    for combo_size in range(2, min(len(systems) + 1, MAX_COMBO_SIZE + 1)):
        for combo in combinations(systems, combo_size):
            sorted_combo = sorted(combo)
            combo_key = "+".join(sorted_combo)

            # Standard majority vote
            permutations.append({
                "combo_id": f"{combo_key}|majority",
                "systems": sorted_combo,
                "logic_type": "majority",
                "min_agreement": max(2, len(combo) // 2 + 1),
            })

            # Unanimous (all agree)
            if combo_size >= 2:
                permutations.append({
                    "combo_id": f"{combo_key}|unanimous",
                    "systems": sorted_combo,
                    "logic_type": "unanimous",
                    "min_agreement": len(combo),
                })

            # Weighted (confidence-weighted average)
            permutations.append({
                "combo_id": f"{combo_key}|weighted",
                "systems": sorted_combo,
                "logic_type": "weighted",
                "min_agreement": 1,
            })

    # Inverse combos: for each individual system, flip its signals
    for sys_id in systems:
        permutations.append({
            "combo_id": f"INV_{sys_id}|inverse",
            "systems": [sys_id],
            "logic_type": "inverse",
            "min_agreement": 1,
        })

    # Cross-type: winner + inverted loser
    if len(systems) >= 2:
        for winner, loser in combinations(systems, 2):
            permutations.append({
                "combo_id": f"{winner}+INV_{loser}|consensus_plus_inverse",
                "systems": [winner, loser],
                "logic_type": "consensus_plus_inverse",
                "min_agreement": 2,
            })

    return permutations


def _evaluate_combo(combo: dict, buckets: dict, window_minutes: int) -> dict:
    """Evaluate a single combo against historical data."""
    systems = combo["systems"]
    logic = combo["logic_type"]
    min_agree = combo["min_agreement"]

    all_pnls = {"BUY": [], "SELL": []}

    for bucket_key, signals in buckets.items():
        # Group by system
        by_system = defaultdict(list)
        for sig in signals:
            if sig["system_id"] in systems or (
                logic in ("inverse", "consensus_plus_inverse")
                and sig["system_id"] in [s.replace("INV_", "") for s in systems]
            ):
                by_system[sig["system_id"]].append(sig)

        for direction in ("BUY", "SELL"):
            votes = 0
            total_strength = 0.0
            pnls_in_bucket = []

            for sys_id in systems:
                actual_sys_id = sys_id.replace("INV_", "") if "INV_" in sys_id else sys_id
                sys_signals = by_system.get(actual_sys_id, [])

                for sig in sys_signals:
                    sig_dir = sig["signal"]
                    is_inverse = "INV_" in sys_id or logic == "inverse"

                    # Invert signal if inverse mode
                    if is_inverse:
                        sig_dir = "SELL" if sig_dir == "BUY" else "BUY"

                    if sig_dir == direction:
                        votes += 1
                        total_strength += sig.get("strength", 0.5)
                        if sig.get("pnl_pct") is not None:
                            # For inverse, flip the PnL too
                            pnl = sig["pnl_pct"]
                            if is_inverse:
                                pnl = -pnl
                            pnls_in_bucket.append(pnl)
                        break  # one vote per system per bucket

            # Check consensus
            consensus = False
            if logic == "majority":
                consensus = votes >= min_agree
            elif logic == "unanimous":
                consensus = votes == len(systems)
            elif logic == "weighted":
                consensus = total_strength / max(len(systems), 1) > 0.5
            elif logic in ("inverse", "consensus_plus_inverse"):
                consensus = votes >= min_agree

            if consensus and pnls_in_bucket:
                avg_pnl = sum(pnls_in_bucket) / len(pnls_in_bucket)
                all_pnls[direction].append(avg_pnl)

    return all_pnls


def evaluate_all_permutations(data: dict, window_minutes: int = 240) -> dict:
    """Run all permutation evaluations."""
    signals = data["signals"]
    systems = data["systems"]

    if not signals:
        print("No signal data with outcomes available.")
        return {"tested": 0, "winners": 0, "results": []}

    # Generate all permutations
    perms = generate_permutations(systems)
    print(f"Generated {len(perms)} permutations from {len(systems)} systems")

    # Build time buckets
    buckets = _build_time_buckets(signals, window_minutes)
    print(f"Time buckets: {len(buckets)} (window={window_minutes}min)")

    # Connect to meta DB
    meta_conn = get_db()

    results = []
    winners = []
    tested = 0

    for perm in perms:
        combo_id = perm["combo_id"]

        # Register in DB
        register_permutation(
            meta_conn, combo_id=combo_id,
            systems=perm["systems"],
            logic_type=perm["logic_type"],
            min_agreement=perm["min_agreement"],
        )

        # Evaluate
        pnls_by_dir = _evaluate_combo(perm, buckets, window_minutes)

        for direction in ("BUY", "SELL"):
            pnls = pnls_by_dir[direction]
            tested += 1

            if len(pnls) < MIN_TRADES:
                save_result(meta_conn, combo_id, None, {
                    "total_trades": len(pnls),
                    "failure_reason": f"INSUFFICIENT_TRADES ({len(pnls)}<{MIN_TRADES})",
                    "eval_period": f"window_{window_minutes}min_{direction}",
                })
                continue

            # Calculate metrics
            total = len(pnls)
            w = sum(1 for p in pnls if p > 0)
            l = total - w
            wr = w / total
            avg_pnl = sum(pnls) / total
            total_pnl = sum(pnls)
            sharpe = _calc_sharpe(pnls)
            sortino = _calc_sortino(pnls)
            pf = _calc_profit_factor(pnls)
            max_dd = _calc_max_drawdown(pnls)
            p_val = _binomial_p_value(w, total)

            avg_win = sum(p for p in pnls if p > 0) / max(w, 1)
            avg_loss = sum(p for p in pnls if p < 0) / max(l, 1)
            kelly = _calc_kelly(wr, avg_win, avg_loss)

            portfolio = _simulate_portfolio(pnls)

            # Determine significance
            is_sig = (
                p_val < P_VALUE_THRESHOLD
                and wr > WIN_RATE_THRESHOLD
                and sharpe > SHARPE_THRESHOLD
                and pf > PROFIT_FACTOR_THRESHOLD
                and max_dd < MAX_DD_THRESHOLD * 100
            )

            is_winner = is_sig and total >= MIN_TRADES

            failure_reason = None
            if not is_winner:
                reasons = []
                if p_val >= P_VALUE_THRESHOLD:
                    reasons.append(f"p={p_val:.3f}>={P_VALUE_THRESHOLD}")
                if wr <= WIN_RATE_THRESHOLD:
                    reasons.append(f"WR={wr:.1%}<={WIN_RATE_THRESHOLD:.0%}")
                if sharpe <= SHARPE_THRESHOLD:
                    reasons.append(f"Sharpe={sharpe:.2f}<={SHARPE_THRESHOLD}")
                if pf <= PROFIT_FACTOR_THRESHOLD:
                    reasons.append(f"PF={pf:.2f}<={PROFIT_FACTOR_THRESHOLD}")
                if max_dd >= MAX_DD_THRESHOLD * 100:
                    reasons.append(f"DD={max_dd:.1f}%>={MAX_DD_THRESHOLD*100:.0f}%")
                failure_reason = "; ".join(reasons)

            metrics = {
                "total_trades": total,
                "wins": w,
                "losses": l,
                "win_rate": round(wr, 4),
                "avg_pnl_pct": round(avg_pnl, 4),
                "total_pnl_pct": round(total_pnl, 4),
                "sharpe": sharpe,
                "sortino": sortino,
                "max_drawdown_pct": portfolio["max_drawdown_pct"],
                "profit_factor": pf,
                "p_value": round(p_val, 6),
                "kelly_pct": kelly,
                "portfolio_final": portfolio["portfolio_final"],
                "portfolio_return_pct": portfolio["portfolio_return_pct"],
                "is_significant": is_sig,
                "is_winner": is_winner,
                "failure_reason": failure_reason,
                "eval_period": f"window_{window_minutes}min_{direction}",
            }

            save_result(meta_conn, combo_id, None, metrics)

            result_entry = {
                "combo_id": combo_id,
                "direction": direction,
                **metrics,
            }
            results.append(result_entry)

            if is_winner:
                winners.append(result_entry)

    meta_conn.close()

    # Sort by Sharpe
    winners.sort(key=lambda x: x["sharpe"], reverse=True)

    return {
        "tested": tested,
        "total_permutations": len(perms),
        "winners": len(winners),
        "winner_details": winners,
        "all_results": results,
    }


def run_elimination_cycle(conn=None) -> dict:
    """Check all active combos and eliminate persistent losers."""
    own_conn = conn is None
    if own_conn:
        conn = get_db()

    active = get_active_permutations(conn)
    stats = {"checked": 0, "eliminated": 0, "probation": 0, "resurrected": 0}

    for perm in active:
        combo_id = perm["combo_id"]
        stats["checked"] += 1

        # Get latest results
        row = conn.execute("""
            SELECT * FROM permutation_results
            WHERE combo_id = ? AND symbol IS NULL
            ORDER BY last_updated DESC LIMIT 1
        """, (combo_id,)).fetchone()

        if not row:
            continue

        result = dict(row)
        failures = perm.get("consecutive_failures", 0)

        # Check for failure
        if result.get("is_winner"):
            # Reset failure counter on win
            conn.execute("""
                UPDATE permutations SET consecutive_failures = 0
                WHERE combo_id = ?
            """, (combo_id,))
            conn.commit()
        else:
            failures += 1
            conn.execute("""
                UPDATE permutations SET consecutive_failures = ?
                WHERE combo_id = ?
            """, (failures, combo_id))
            conn.commit()

            if failures >= MAX_CONSECUTIVE_FAILURES:
                eliminate_combo(conn, combo_id,
                    f"Failed {failures} consecutive evaluations",
                    {"win_rate": result.get("win_rate"), "sharpe": result.get("sharpe")})
                stats["eliminated"] += 1
            elif failures >= PROBATION_THRESHOLD:
                conn.execute("""
                    UPDATE permutations SET status = 'PROBATION'
                    WHERE combo_id = ?
                """, (combo_id,))
                conn.commit()
                stats["probation"] += 1

    # Check for resurrection candidates
    eliminated = conn.execute("""
        SELECT * FROM permutations WHERE status = 'ELIMINATED'
        AND resurrection_count < 3
    """).fetchall()

    for perm in eliminated:
        combo_id = perm["combo_id"]
        # Re-evaluate with latest data
        # (simplified: check if any new results are positive)
        recent = conn.execute("""
            SELECT * FROM permutation_results
            WHERE combo_id = ? AND is_winner = 1
            AND last_updated > datetime('now', '-7 days')
        """, (combo_id,)).fetchone()

        if recent:
            resurrect_combo(conn, combo_id,
                f"New winning result found: Sharpe={recent['sharpe']}")
            stats["resurrected"] += 1

    if own_conn:
        conn.close()
    return stats


def export_active_picks(conn=None) -> list:
    """Export current winning combo signals as active_picks.json for the aggregator."""
    own_conn = conn is None
    if own_conn:
        conn = get_db()

    winners = conn.execute("""
        SELECT pr.combo_id, pr.win_rate, pr.sharpe, pr.total_trades,
               pr.portfolio_return_pct, p.systems, p.logic_type
        FROM permutation_results pr
        JOIN permutations p ON p.combo_id = pr.combo_id
        WHERE pr.is_winner = 1
          AND p.status IN ('ACTIVE', 'RESURRECTED')
          AND pr.total_trades >= ?
        ORDER BY pr.sharpe DESC
        LIMIT 10
    """, (MIN_TRADES,)).fetchall()

    picks = []
    for w in winners:
        picks.append({
            "combo_id": w["combo_id"],
            "systems": json.loads(w["systems"]),
            "logic": w["logic_type"],
            "win_rate": w["win_rate"],
            "sharpe": w["sharpe"],
            "total_trades": w["total_trades"],
            "portfolio_return_pct": w["portfolio_return_pct"],
        })

    output_path = Path(__file__).parent / "data" / "active_combos.json"
    output_path.write_text(json.dumps({
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "winning_combos": picks,
        "total_winners": len(picks),
    }, indent=2))

    if own_conn:
        conn.close()
    return picks


def main():
    """Main entry point — run full permutation evaluation."""
    print("=" * 60)
    print("META-STRATEGY PERMUTATION ENGINE v1.0")
    print("=" * 60)

    # Load signal data
    data = load_signal_data()
    print(f"Loaded {len(data['signals'])} signals from {len(data['systems'])} systems")
    print(f"Systems: {data['systems']}")
    print(f"Symbols: {data['symbols']}")

    if not data["signals"]:
        print("\nNo signal data with outcomes. Run signal recorder + outcome tracker first.")
        return

    # Test across multiple time windows
    all_winners = []
    for window in CONFLUENCE_WINDOWS:
        print(f"\n{'─' * 40}")
        print(f"Testing with {window}-minute confluence window")
        print(f"{'─' * 40}")

        result = evaluate_all_permutations(data, window_minutes=window)
        print(f"  Tested: {result['tested']} combos")
        print(f"  Winners: {result['winners']}")

        for w in result["winner_details"][:5]:
            print(f"    {w['combo_id']:40s} {w['direction']:4s} "
                  f"WR={w['win_rate']:.1%} Sharpe={w['sharpe']:.2f} "
                  f"trades={w['total_trades']} p={w['p_value']:.4f} "
                  f"portfolio=${w['portfolio_final']:.0f}")
            all_winners.append(w)

    # Run elimination cycle
    print(f"\n{'─' * 40}")
    print("Running elimination cycle...")
    elim_stats = run_elimination_cycle()
    print(f"  Checked: {elim_stats['checked']}")
    print(f"  Eliminated: {elim_stats['eliminated']}")
    print(f"  On probation: {elim_stats['probation']}")
    print(f"  Resurrected: {elim_stats['resurrected']}")

    # Export active picks
    picks = export_active_picks()
    print(f"\nExported {len(picks)} winning combos to data/active_combos.json")

    # Summary
    print(f"\n{'=' * 60}")
    print(f"TOTAL WINNERS FOUND: {len(all_winners)}")
    if all_winners:
        best = max(all_winners, key=lambda x: x["sharpe"])
        print(f"BEST: {best['combo_id']} ({best['direction']})")
        print(f"  Sharpe={best['sharpe']:.2f}, WR={best['win_rate']:.1%}, "
              f"PF={best['profit_factor']:.2f}, "
              f"Portfolio: $1000 → ${best['portfolio_final']:.0f}")
    print("=" * 60)


if __name__ == "__main__":
    main()
