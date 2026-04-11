"""Nightly rollup of the pick_outcome_ledger.

Reads every forward-signal row, groups by (asset_class, strategy), computes
trade counts, win rate, profit factor, max drawdown, and date bounds. Writes
a JSON artifact that downstream consumers (dashboard generator, trust-tier
engine, hyrotrader prop gate) read instead of recomputing.

Does NOT compute trust tiers — see forward_only_trust_gate.py for that.
Tier stamping is added in Task 6 of the foundation plan.
"""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from audit_trail.pick_outcome_ledger import LedgerRow, iter_rows
from audit_trail.forward_only_trust_gate import classify_strategy
from audit_trail.trust_tier_gate import wilson_lower_95, halves_drift_pp

_PF_SENTINEL = 999.0  # JSON-safe replacement for infinity


def _is_placeholder_row(row: LedgerRow) -> bool:
    """Detect resolver-placeholder ledger rows that pollute aggregates.

    2026-04-11 finding: 635 MATICUSDT rows in closed_picks.json are
    identical placeholders (entry==exit, pnl=-0.15, reason=TIME_EXIT).
    If a ledger ingestion ever pulls them in, they would drag the
    per-strategy WR down by ~6pp aggregate-wide without any real signal.

    Filter them here so the rollup stays clean even if upstream ingestion
    doesn't catch them. See redis key
    claude:data-bug:maticusdt-ghost-picks:2026-04-11 for the full finding.
    """
    try:
        if row.entry_price <= 0:
            return False
        if abs(row.entry_price - row.exit_price) > 1e-9:
            return False
        if abs(row.pnl_pct - (-0.15)) > 1e-9:
            return False
        if str(row.exit_reason or "").strip().lower() != "time_exit":
            return False
        return True
    except (AttributeError, TypeError, ValueError):
        return False


def _max_drawdown(pnl_sequence: list[float]) -> float:
    """Largest drop from a running equity peak, expressed as a positive
    fraction of peak."""
    if not pnl_sequence:
        return 0.0
    equity = 1.0
    peak = 1.0
    max_dd = 0.0
    for p in pnl_sequence:
        equity *= (1 + p)
        if equity > peak:
            peak = equity
        dd = (peak - equity) / peak if peak > 0 else 0.0
        if dd > max_dd:
            max_dd = dd
    return max_dd


def _aggregate(rows: list[LedgerRow]) -> dict:
    trades = len(rows)
    wins = sum(1 for r in rows if r.pnl_pct > 0)
    losses = sum(1 for r in rows if r.pnl_pct < 0)
    gross_win = sum(r.pnl_pct for r in rows if r.pnl_pct > 0)
    gross_loss = abs(sum(r.pnl_pct for r in rows if r.pnl_pct < 0))
    wr = wins / trades if trades else 0.0
    if gross_loss == 0:
        pf = _PF_SENTINEL if gross_win > 0 else 0.0
    else:
        pf = gross_win / gross_loss
    dates = sorted(r.closed_at for r in rows if r.closed_at)
    entry_dates = sorted(r.entry_time for r in rows if r.entry_time)
    max_dd = _max_drawdown([r.pnl_pct for r in rows])

    def _span_days(date_list: list[str]) -> int:
        if len(date_list) < 2:
            return 0
        try:
            first = datetime.fromisoformat(date_list[0].replace("Z", "+00:00"))
            last = datetime.fromisoformat(date_list[-1].replace("Z", "+00:00"))
            return (last - first).days
        except (ValueError, TypeError):
            return 0

    # 2026-04-11: take the MAX of closed_at-span and entry_time-span. Some
    # upstream sources (notably claude_gainer_ml) write all picks with the
    # same closed_at timestamp, which would falsely set window_days=0 even
    # though the picks were spread over weeks. The entry_time spread is the
    # honest measure of forward-test recency in those cases.
    window_days = max(_span_days(dates), _span_days(entry_dates))

    # Statistical refinements (2026-04-11 rating system enhancement):
    #   wilson_lower_95 — binomial CI floor for WR. Kills sentinels like
    #   100% WR on n=2 (returns 0.094) while accepting 972/972 (returns 0.996).
    #   halves_drift — curve-fit detector. Splits closed trades chronologically
    #   and flags >15pp drift between first and second half (catches strategies
    #   whose "edge" lived in one period and died).
    wilson_lo = wilson_lower_95(wins, trades)
    rows_sorted_by_close = sorted(rows, key=lambda r: r.closed_at or "")
    trades_for_halves = [
        {"status": ("WON" if r.pnl_pct > 0 else "LOST")}
        for r in rows_sorted_by_close
    ]
    drift_pp, h1_n, h2_n, h1_wr, h2_wr = halves_drift_pp(trades_for_halves)
    halves_stable = drift_pp <= 15.0 if (h1_n and h2_n) else True

    return {
        "fwd_trades": trades,
        "fwd_wins": wins,
        "fwd_losses": losses,
        "fwd_wr": round(wr, 6),
        "fwd_wr_wilson_lower_95": round(wilson_lo, 6),
        "fwd_pf": round(pf, 6),
        "fwd_max_dd": round(max_dd, 6),
        "fwd_window_days": window_days,
        "fwd_halves_drift_pp": round(drift_pp, 4),
        "fwd_halves_h1_wr": round(h1_wr, 6),
        "fwd_halves_h2_wr": round(h2_wr, 6),
        "fwd_halves_stable": halves_stable,
        "fwd_first_pick": dates[0] if dates else None,
        "fwd_last_pick": dates[-1] if dates else None,
    }


_CLOSED_STATES = frozenset({
    "closed", "CLOSED", "WON", "LOST", "WIN", "LOSS",
    "FLAT", "TP_HIT", "SL_HIT", "TIME_EXPIRED", "EXPIRED",
    "closed_won", "closed_lost",
})


def build_rollup(ledger_path: Path) -> dict:
    placeholders_skipped = 0
    groups: dict[tuple[str, str], list[LedgerRow]] = defaultdict(list)
    for row in iter_rows(ledger_path):
        if row.signal_type != "forward":
            continue
        if row.status not in _CLOSED_STATES:
            continue
        if _is_placeholder_row(row):
            placeholders_skipped += 1
            continue
        groups[(row.asset_class, row.strategy)].append(row)

    rows_out = []
    for (asset_class, strategy), rows in sorted(groups.items()):
        agg = _aggregate(rows)
        agg_with_tier = {**agg, "tier": classify_strategy(agg).value}
        rows_out.append({
            "asset_class": asset_class,
            "strategy": strategy,
            **agg_with_tier,
        })
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "placeholders_skipped": placeholders_skipped,
        "rows": rows_out,
    }


def write_rollup(ledger_path: Path, out_path: Path) -> dict:
    data = build_rollup(ledger_path)
    p = Path(out_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return data


def main() -> None:
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--ledger", type=Path,
                        default=Path("audit_trail/data/pick_outcome_ledger.jsonl"))
    parser.add_argument("--out", type=Path,
                        default=Path("audit_trail/data/strategy_stats_rollup.json"))
    args = parser.parse_args()
    data = write_rollup(args.ledger, args.out)
    print(f"Wrote rollup with {len(data['rows'])} strategy groups to {args.out}")


if __name__ == "__main__":
    main()
