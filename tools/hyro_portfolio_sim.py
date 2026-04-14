"""Portfolio-level HyroTrader prop-challenge simulator.

Runs the v4 playbook combos concurrently against a single $5K equity
curve, enforcing prop-firm DD rules at the PORTFOLIO level rather than
per strategy. This is the validation missing from PR #181: summing the
per-combo PnLs from isolated HyroSimulator runs hides the case where
simultaneous alt-down candles trip the $500 trailing-DD cap before the
combined $1,084 target is reached.

Method
------
1. For each (symbol, strategy, params) combo in the playbook, fetch 1h
   candles once and generate the strategy's signal list.
2. Simulate each signal in isolation to compute entry_time, exit_time,
   exit_px, and realised PnL at HYRO risk ($37.50/trade on $5K @ 0.75%).
3. Merge all trades across combos, sort by exit_time (realised-PnL
   replay), and feed them sequentially to a single equity curve that
   enforces:
       - overall trailing DD from high-water equity (<= $500)
       - daily realised loss (<= $250)
       - consistency cap (daily realised profit <= $200 phase 1)
4. Report combined PnL, per-combo contribution, trailing DD, pass/fail.

Limitation honestly flagged
---------------------------
Trades are evaluated at close rather than intrabar across all symbols
simultaneously. Two positions open in the same hour on correlated alts
could both be underwater mid-bar without this sim detecting it. The
output is therefore an UPPER BOUND on portfolio survivability: if the
playbook fails under this relaxed check, it certainly fails under the
stricter intrabar rule. Passing this check is necessary but not
sufficient for prop-firm readiness.

Run
---
    python tools/hyro_portfolio_sim.py \
        --months 6 --risk 0.75 \
        --output audit_dashboard/data/hyro_portfolio_sim.json

Does NOT overwrite any live dashboard file. Output path is a new
artifact; safe to run locally per CLAUDE.md (not a dashboard generator).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

_REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO))

from tools.hyro_backtest import (  # noqa: E402
    HYRO,
    STRATEGIES,
    STRATEGY_NAMES,
    fetch_candles,
    parse_candles,
)


# v4 playbook from PR #181 hyro_live_strategies.json "proven" tier.
# Each entry reproduces the params the PR claims were backtested.
PLAYBOOK_V4 = [
    {
        "id": "xrp_volume_breakout",
        "symbol": "XRPUSDT",
        "strategy": "volume",
        "params": {"vol_lookback": 20, "vol_mult": 2.0, "atr_period": 14, "tp_r": 2.0, "sl_atr": 1.0},
    },
    {
        "id": "apt_bollinger",
        "symbol": "APTUSDT",
        "strategy": "bollinger",
        "params": {"bb_period": 20, "bb_std_mult": 2.0, "rsi_period": 14, "rsi_long": 35, "rsi_short": 65, "atr_period": 14},
    },
    {
        "id": "avax_volume_breakout",
        "symbol": "AVAXUSDT",
        "strategy": "volume",
        "params": {"vol_lookback": 20, "vol_mult": 2.0, "atr_period": 14, "tp_r": 2.0, "sl_atr": 1.0},
    },
    {
        "id": "etc_bollinger",
        "symbol": "ETCUSDT",
        "strategy": "bollinger",
        "params": {"bb_period": 20, "bb_std_mult": 2.0, "rsi_period": 14, "rsi_long": 35, "rsi_short": 65, "atr_period": 14},
    },
    {
        "id": "avax_bollinger",
        "symbol": "AVAXUSDT",
        "strategy": "bollinger",
        "params": {"bb_period": 20, "bb_std_mult": 2.0, "rsi_period": 14, "rsi_long": 35, "rsi_short": 65, "atr_period": 14},
    },
]


@dataclass
class Trade:
    combo_id: str
    symbol: str
    strategy: str
    direction: str
    entry_time_ms: int
    exit_time_ms: int
    entry_px: float
    exit_px: float
    pnl: float
    exit_reason: str


def _simulate_signal_trade(
    signal: dict, candles: list[dict], risk_usdt: float
) -> tuple[float, int, float, str] | None:
    """Return (pnl, exit_time_ms, exit_px, exit_reason) for one signal.

    Independent per-trade walk: entry at signal index+1 open, exit on
    SL/TP/end. Intrabar order favors SL first (conservative). Uses
    fixed notional risk sizing to match HyroSimulator at $5K * risk%.
    """
    entry_idx = signal["index"]
    direction = signal["direction"]
    entry = signal["entry"]
    sl = signal["sl"]
    tp = signal["tp"]

    price_risk = (entry - sl) if direction == "LONG" else (sl - entry)
    if price_risk <= 0:
        return None
    size = risk_usdt / price_risk

    for j in range(entry_idx + 1, len(candles)):
        c = candles[j]
        if direction == "LONG":
            if c["open"] <= sl:
                return ((c["open"] - entry) * size, c["open_time"], c["open"], "sl_gap")
            if c["low"] <= sl:
                return ((sl - entry) * size, c["open_time"], sl, "sl_hit")
            if c["high"] >= tp:
                return ((tp - entry) * size, c["open_time"], tp, "tp_hit")
        else:
            if c["open"] >= sl:
                return ((entry - c["open"]) * size, c["open_time"], c["open"], "sl_gap")
            if c["high"] >= sl:
                return ((entry - sl) * size, c["open_time"], sl, "sl_hit")
            if c["low"] <= tp:
                return ((entry - tp) * size, c["open_time"], tp, "tp_hit")

    last = candles[-1]
    pnl = (last["close"] - entry) * size if direction == "LONG" else (entry - last["close"]) * size
    return (pnl, last["open_time"], last["close"], "end_of_data")


def collect_playbook_trades(
    playbook: list[dict], months: int, risk_pct: float, long_only: bool, quiet: bool
) -> list[Trade]:
    risk_usdt = HYRO["account_size"] * risk_pct / 100
    now = datetime.now(timezone.utc)
    start = now - timedelta(days=months * 30)
    start_ms = int(start.timestamp() * 1000)
    end_ms = int(now.timestamp() * 1000)

    candles_cache: dict[str, list[dict]] = {}
    trades: list[Trade] = []

    for combo in playbook:
        sym = combo["symbol"]
        strat_key = combo["strategy"]
        if strat_key not in STRATEGIES:
            print(f"  skip {combo['id']}: strategy '{strat_key}' not in STRATEGIES", file=sys.stderr)
            continue
        if not quiet:
            print(f"[{combo['id']}] fetch {sym} 1h x{months}mo")
        if sym not in candles_cache:
            raw = fetch_candles(sym, "1h", start_ms, end_ms)
            parsed = parse_candles(raw)
            if not parsed:
                print(f"  no candles for {sym}", file=sys.stderr)
                continue
            candles_cache[sym] = parsed
        candles = candles_cache[sym]
        signals = STRATEGIES[strat_key](candles, combo.get("params"))
        signals.sort(key=lambda s: s["index"])
        if not quiet:
            print(f"  {len(signals)} signals -> simulating")

        last_exit_idx = -1
        combo_trades = 0
        for sig in signals:
            if sig["index"] <= last_exit_idx:
                continue
            if long_only and sig["direction"] != "LONG":
                continue
            res = _simulate_signal_trade(sig, candles, risk_usdt)
            if not res:
                continue
            pnl, exit_time_ms, exit_px, reason = res
            entry_time_ms = candles[sig["index"]]["open_time"]
            trades.append(
                Trade(
                    combo_id=combo["id"],
                    symbol=sym,
                    strategy=strat_key,
                    direction=sig["direction"],
                    entry_time_ms=entry_time_ms,
                    exit_time_ms=exit_time_ms,
                    entry_px=sig["entry"],
                    exit_px=exit_px,
                    pnl=round(pnl, 2),
                    exit_reason=reason,
                )
            )
            combo_trades += 1
            # Prevent stacking many entries on the same bar range for
            # this combo — mirrors hyro_backtest.py's last_exit_idx gate.
            bars_held = next(
                (k for k, c in enumerate(candles[sig["index"] :], start=sig["index"])
                 if c["open_time"] == exit_time_ms),
                sig["index"],
            )
            last_exit_idx = bars_held
        if not quiet:
            print(f"  took {combo_trades} trades")

    return trades


@dataclass
class PortfolioResult:
    passed: bool
    failed: bool
    fail_reason: str | None
    total_pnl: float
    peak_equity: float
    max_trailing_dd: float
    final_equity: float
    trading_days: int
    total_trades: int
    pool_size: int
    wins: int
    per_combo: dict[str, dict] = field(default_factory=dict)
    equity_curve: list[tuple[int, float]] = field(default_factory=list)


def simulate_portfolio(trades: list[Trade], account_size: float) -> PortfolioResult:
    max_overall = HYRO["max_overall_loss_usdt"]
    max_daily = HYRO["max_daily_loss_usdt"]
    cons_cap = HYRO["consistency_max_daily_phase1"]
    target = HYRO["profit_target_phase1"]
    min_days = HYRO["min_trading_days_phase1"]

    # Replay in exit-time order (realised-PnL sequence).
    trades_sorted = sorted(trades, key=lambda t: t.exit_time_ms)

    equity = account_size
    peak = account_size
    max_dd = 0.0
    daily_pnl: dict[str, float] = {}
    daily_equity_start: dict[str, float] = {}
    trading_days: set[str] = set()
    failed = False
    fail_reason: str | None = None
    total_pnl = 0.0
    wins = 0
    processed = 0
    per_combo: dict[str, dict] = {}
    equity_curve: list[tuple[int, float]] = [(trades_sorted[0].exit_time_ms if trades_sorted else 0, equity)]

    for t in trades_sorted:
        processed += 1
        day = datetime.fromtimestamp(t.exit_time_ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
        if day not in daily_equity_start:
            daily_equity_start[day] = equity
            daily_pnl[day] = 0.0
        equity += t.pnl
        total_pnl += t.pnl
        daily_pnl[day] += t.pnl
        trading_days.add(day)
        if t.pnl > 0:
            wins += 1

        pc = per_combo.setdefault(t.combo_id, {"trades": 0, "wins": 0, "pnl": 0.0})
        pc["trades"] += 1
        pc["pnl"] += t.pnl
        if t.pnl > 0:
            pc["wins"] += 1

        if equity > peak:
            peak = equity
        dd = peak - equity
        if dd > max_dd:
            max_dd = dd

        equity_curve.append((t.exit_time_ms, round(equity, 2)))

        if not failed and dd >= max_overall - 1e-6:
            failed = True
            fail_reason = f"portfolio trailing DD ${dd:.2f} >= ${max_overall:.0f}"

        daily_loss = daily_equity_start[day] - equity
        if not failed and daily_loss >= max_daily - 1e-6:
            failed = True
            fail_reason = f"portfolio daily loss ${daily_loss:.2f} >= ${max_daily:.0f} on {day}"

        if not failed and daily_pnl[day] > cons_cap + 1e-6:
            failed = True
            fail_reason = (
                f"consistency cap: realised ${daily_pnl[day]:.2f} > ${cons_cap:.0f} on {day}"
            )

        if failed:
            break

    passed = (not failed) and total_pnl >= target and len(trading_days) >= min_days

    for cid, pc in per_combo.items():
        pc["pnl"] = round(pc["pnl"], 2)
        pc["win_rate"] = round(pc["wins"] / pc["trades"] * 100, 1) if pc["trades"] else 0

    return PortfolioResult(
        passed=passed,
        failed=failed,
        fail_reason=fail_reason,
        total_pnl=round(total_pnl, 2),
        peak_equity=round(peak, 2),
        max_trailing_dd=round(max_dd, 2),
        final_equity=round(equity, 2),
        trading_days=len(trading_days),
        total_trades=processed,
        pool_size=len(trades_sorted),
        wins=wins,
        per_combo=per_combo,
        equity_curve=equity_curve,
    )


def print_report(res: PortfolioResult) -> None:
    status = "FAILED" if res.failed else ("PASSED" if res.passed else "INCOMPLETE")
    print("=" * 60)
    print("  HYRO v4 PORTFOLIO SIMULATION")
    print("=" * 60)
    print(f"  Challenge:        {status}")
    if res.fail_reason:
        print(f"  Fail reason:      {res.fail_reason}")
    print(f"  Total PnL:        ${res.total_pnl:.2f}  (target ${HYRO['profit_target_phase1']:.0f})")
    print(f"  Peak equity:      ${res.peak_equity:.2f}")
    print(f"  Final equity:     ${res.final_equity:.2f}")
    print(f"  Max trailing DD:  ${res.max_trailing_dd:.2f}  (limit ${HYRO['max_overall_loss_usdt']:.0f})")
    wr = (res.wins / res.total_trades * 100) if res.total_trades else 0
    print(f"  Trades processed: {res.total_trades}/{res.pool_size}  |  "
          f"Wins: {res.wins} ({wr:.1f}% WR)")
    print(f"  Trading days:     {res.trading_days}  (min {HYRO['min_trading_days_phase1']})")
    print()
    print("  Per-combo contribution:")
    for cid, pc in sorted(res.per_combo.items(), key=lambda kv: -kv[1]["pnl"]):
        print(f"    {cid:<28} n={pc['trades']:<4} WR={pc['win_rate']:>5.1f}%  pnl=${pc['pnl']:>8.2f}")
    print("=" * 60)


def apply_sequential_rotation(
    trades: list[Trade], rotation_days: int, combo_order: list[str] | None = None
) -> list[Trade]:
    """Filter trades to a round-robin rotation schedule.

    Each combo owns a contiguous window of `rotation_days` days; only
    trades whose ENTRY timestamp falls inside that combo's assigned
    window are kept. When the rotation reaches the last combo it wraps
    to the first. This models Cursor's "Option 3": run one combo at a
    time, never overlapping.

    A trade's exit can land after its window closes — the position is
    already open, and prop firms don't object to holding a single open
    position across a calendar boundary. What they object to is
    stacking new entries from other combos simultaneously, which is
    exactly what the window filter prevents.
    """
    if not trades:
        return []
    combo_ids = combo_order or sorted({t.combo_id for t in trades})
    window_ms = rotation_days * 24 * 60 * 60 * 1000
    start_ms = min(t.entry_time_ms for t in trades)

    def combo_for(ts_ms: int) -> str:
        slot = (ts_ms - start_ms) // window_ms
        return combo_ids[slot % len(combo_ids)]

    kept: list[Trade] = []
    for t in trades:
        if combo_for(t.entry_time_ms) == t.combo_id:
            kept.append(t)
    return kept


def main() -> None:
    parser = argparse.ArgumentParser(description="HyroTrader v4 portfolio-level prop-challenge simulator")
    parser.add_argument("--months", type=int, default=6)
    parser.add_argument("--risk", type=float, default=0.75)
    parser.add_argument("--long-only", action="store_true", default=True)
    parser.add_argument(
        "--mode",
        choices=("concurrent", "sequential"),
        default="concurrent",
        help="concurrent: all combos run simultaneously (v4 as-written); "
        "sequential: round-robin rotation, one combo at a time",
    )
    parser.add_argument(
        "--rotation-days",
        type=int,
        default=7,
        help="Days each combo owns before rotating (sequential mode only)",
    )
    parser.add_argument("--output", default="audit_dashboard/data/hyro_portfolio_sim.json")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    trades = collect_playbook_trades(
        PLAYBOOK_V4, args.months, args.risk, args.long_only, args.quiet
    )
    if not trades:
        print("No trades collected. Check network / symbol availability.", file=sys.stderr)
        sys.exit(2)

    pool_before_rotation = len(trades)
    if args.mode == "sequential":
        combo_order = [c["id"] for c in PLAYBOOK_V4]
        trades = apply_sequential_rotation(trades, args.rotation_days, combo_order)
        if not args.quiet:
            print(
                f"\nsequential mode: rotation={args.rotation_days}d, "
                f"kept {len(trades)}/{pool_before_rotation} trades"
            )

    res = simulate_portfolio(trades, HYRO["account_size"])
    print_report(res)

    out_path = _REPO / args.output
    os.makedirs(out_path.parent, exist_ok=True)
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "playbook_version": "v4",
        "mode": args.mode,
        "rotation_days": args.rotation_days if args.mode == "sequential" else None,
        "pool_before_rotation": pool_before_rotation,
        "months": args.months,
        "risk_pct": args.risk,
        "account_size": HYRO["account_size"],
        "challenge_params": HYRO,
        "result": {
            "passed": res.passed,
            "failed": res.failed,
            "fail_reason": res.fail_reason,
            "total_pnl": res.total_pnl,
            "peak_equity": res.peak_equity,
            "final_equity": res.final_equity,
            "max_trailing_dd": res.max_trailing_dd,
            "trading_days": res.trading_days,
            "total_trades_processed": res.total_trades,
            "pool_size": res.pool_size,
            "wins": res.wins,
            "per_combo": res.per_combo,
        },
        "trades": [
            {
                "combo_id": t.combo_id,
                "symbol": t.symbol,
                "strategy": t.strategy,
                "direction": t.direction,
                "entry_time_ms": t.entry_time_ms,
                "exit_time_ms": t.exit_time_ms,
                "entry_px": t.entry_px,
                "exit_px": t.exit_px,
                "pnl": t.pnl,
                "exit_reason": t.exit_reason,
            }
            for t in sorted(trades, key=lambda x: x.exit_time_ms)
        ],
        "equity_curve": res.equity_curve,
        "methodology_note": (
            "Realised-PnL replay: each combo's trades are simulated in isolation, "
            "then merged and replayed at close on one equity curve with portfolio-level "
            "trailing DD. Upper bound on survivability — does not model intrabar "
            "correlation across concurrent positions."
        ),
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    print(f"\nSaved -> {out_path}")
    sys.exit(0 if not res.failed else 1)


if __name__ == "__main__":
    main()
