"""TradingView 6-strategy benchmark runner for /audit Tier-promotion gate.

Wraps tradingview-mcp/src/tradingview_mcp/core/services/backtest_service.py
(atilaahmettaner v0.7.0, in-repo).

Runs:
  1. compare_strategies for 7 symbols × 6 strategies = 42 backtests
  2. walk_forward_backtest on the winning strategy per symbol (overfit detection)

Output:
  reports/tv_backtest_benchmark_<UTC>.json — machine-readable
  reports/tv_backtest_benchmark_<UTC>.md   — human summary

Per reports/tradingview_backtest_benchmark_2026-05-11.md Option C.

Usage:
  python tools/run_tv_backtest_benchmark.py [--period 2y] [--quick]
"""
from __future__ import annotations
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tradingview-mcp" / "src"))

try:
    from tradingview_mcp.core.services.backtest_service import compare_strategies, walk_forward_backtest
except ImportError as e:
    print(f"FATAL: tradingview-mcp not importable: {e}", file=sys.stderr)
    sys.exit(1)

# Per-class symbols. (symbol, asset_class)
SYMBOLS = [
    ("BTC-USD", "CRYPTO"),
    ("ETH-USD", "CRYPTO"),
    ("SPY", "EQUITY"),
    ("QQQ", "EQUITY"),
    ("GLD", "COMMODITY"),
    ("USO", "COMMODITY"),
    ("TLT", "BOND"),
]

# In quick mode: 3 symbols only
QUICK_SYMBOLS = [("BTC-USD", "CRYPTO"), ("SPY", "EQUITY"), ("GLD", "COMMODITY")]

# Promotion-gate thresholds (per reports/tradingview_backtest_benchmark_2026-05-11.md)
ROBUSTNESS_GATE = 0.60  # walk-forward score >= 0.6 = NOT overfit


def run_benchmark(period: str = "2y", interval: str = "1d", quick: bool = False, capital: float = 10000.0) -> dict:
    symbols = QUICK_SYMBOLS if quick else SYMBOLS
    ts = datetime.now(timezone.utc)
    out = {
        "generated_at": ts.isoformat(),
        "period": period,
        "interval": interval,
        "initial_capital": capital,
        "robustness_gate": ROBUSTNESS_GATE,
        "results": [],
    }

    for sym, cls in symbols:
        print(f"[bench] {sym} ({cls}) period={period} interval={interval}", flush=True)
        entry = {"symbol": sym, "asset_class": cls, "ranking": None, "walk_forward": None, "error": None}
        try:
            r = compare_strategies(symbol=sym, period=period, interval=interval, initial_capital=capital)
            entry["buy_hold_pct"] = r.get("buy_and_hold_return_pct")
            entry["winner"] = r.get("winner")
            entry["candles"] = r.get("candles_analyzed")
            entry["ranking"] = [
                {
                    "rank": s.get("rank"),
                    "strategy": s.get("strategy"),
                    "return_pct": s.get("total_return_pct"),
                    "sharpe": s.get("sharpe_ratio"),
                    "pf": s.get("profit_factor"),
                    "wr_pct": s.get("win_rate_pct"),
                    "mdd_pct": s.get("max_drawdown_pct"),
                    "trades": s.get("total_trades"),
                }
                for s in (r.get("ranking") or [])
            ]
        except Exception as e:
            entry["error"] = f"compare: {type(e).__name__}: {e}"
            out["results"].append(entry)
            continue

        # Walk-forward on the winner only (overfit detection)
        winner = entry.get("winner")
        if winner:
            try:
                wf = walk_forward_backtest(symbol=sym, strategy=winner, period=period, interval=interval, initial_capital=capital, n_splits=4)
                entry["walk_forward"] = {
                    "strategy": winner,
                    "n_splits": wf.get("n_splits"),
                    "avg_train_return_pct": wf.get("avg_train_return_pct"),
                    "avg_test_return_pct": wf.get("avg_test_return_pct"),
                    "robustness_score": wf.get("robustness_score"),
                    "verdict": wf.get("verdict"),
                    "oos_total_return_pct": wf.get("oos_total_return_pct"),
                    "oos_sharpe": wf.get("oos_sharpe_ratio"),
                    "oos_total_trades": wf.get("oos_total_trades"),
                    "promotion_gate_pass": (wf.get("robustness_score") or 0) >= ROBUSTNESS_GATE,
                }
            except Exception as e:
                entry["walk_forward"] = {"error": f"walkforward: {type(e).__name__}: {e}"}

        out["results"].append(entry)

    # Per-class aggregation
    by_class = {}
    for e in out["results"]:
        cls = e["asset_class"]
        by_class.setdefault(cls, {"symbols": [], "best_winners": [], "any_passing_gate": False, "buy_hold_avg": []})
        by_class[cls]["symbols"].append(e["symbol"])
        if e.get("winner"):
            by_class[cls]["best_winners"].append(e["winner"])
        if e.get("buy_hold_pct") is not None:
            by_class[cls]["buy_hold_avg"].append(e["buy_hold_pct"])
        if (e.get("walk_forward") or {}).get("promotion_gate_pass"):
            by_class[cls]["any_passing_gate"] = True
    # Compute avg buy-hold per class
    for cls, agg in by_class.items():
        if agg["buy_hold_avg"]:
            agg["avg_buy_hold_pct"] = round(sum(agg["buy_hold_avg"]) / len(agg["buy_hold_avg"]), 2)
        agg.pop("buy_hold_avg", None)
    out["by_class"] = by_class
    return out


def write_outputs(data: dict, run_dir: Path) -> tuple[Path, Path]:
    ts_compact = data["generated_at"].replace(":", "").replace("-", "").split(".")[0] + "Z"
    json_path = run_dir / f"tv_backtest_benchmark_{ts_compact}.json"
    md_path = run_dir / f"tv_backtest_benchmark_{ts_compact}.md"

    run_dir.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")

    lines = [
        f"# TradingView 6-Strategy Benchmark — {data['generated_at']}",
        "",
        f"**Period:** {data['period']} {data['interval']}",
        f"**Initial capital:** ${data['initial_capital']}",
        f"**Robustness gate (Tier-promotion):** ≥{data['robustness_gate']}",
        "",
        "## Per-symbol summary",
        "",
        "| Symbol | Class | Buy-hold % | Winner strategy | Winner return % | Sharpe | MDD % | Trades | Robustness | Verdict |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for e in data["results"]:
        if e.get("error"):
            lines.append(f"| {e['symbol']} | {e['asset_class']} | ERR | - | - | - | - | - | - | {e['error'][:50]} |")
            continue
        wf = e.get("walk_forward") or {}
        if e.get("ranking"):
            w = e["ranking"][0]
            lines.append(
                f"| {e['symbol']} | {e['asset_class']} | "
                f"{e.get('buy_hold_pct', '?')} | {e.get('winner','?')} | "
                f"{w['return_pct']} | {w['sharpe']} | {w['mdd_pct']} | {w['trades']} | "
                f"{wf.get('robustness_score','?')} | "
                f"{'PASS' if wf.get('promotion_gate_pass') else 'FAIL'} |"
            )
    lines.append("")
    lines.append("## Per-class summary")
    lines.append("")
    lines.append("| Class | Symbols | Avg buy-hold % | Best winners | Any-pass-gate |")
    lines.append("|---|---|---|---|---|")
    for cls, agg in data.get("by_class", {}).items():
        lines.append(
            f"| {cls} | {','.join(agg['symbols'])} | "
            f"{agg.get('avg_buy_hold_pct','?')} | {','.join(set(agg['best_winners']))} | "
            f"{'YES' if agg['any_passing_gate'] else 'NO'} |"
        )
    lines.append("")
    lines.append("## Implication for /audit Tier-promotion")
    lines.append("")
    lines.append(
        "Per `reports/tradingview_backtest_benchmark_2026-05-11.md` Option B: a /audit "
        "Tier-2-cumulative system promoting to Tier-1 must have an analog walk-forward "
        f"robustness_score ≥{data['robustness_gate']}. This benchmark establishes the BASELINE — "
        "if even the best TA strategy (ema_cross) fails the gate, our composite systems claiming "
        "PF 6+ either have genuine multi-strategy edge OR are regime-lucky."
    )
    lines.append("")
    lines.append("Source backtester: `tradingview-mcp/src/tradingview_mcp/core/services/backtest_service.py` (atilaahmettaner v0.7.0).")
    md_path.write_text("\n".join(lines), encoding="utf-8")
    return json_path, md_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--period", default="2y", choices=["1mo", "3mo", "6mo", "1y", "2y"])
    ap.add_argument("--interval", default="1d", choices=["1d", "1h"])
    ap.add_argument("--quick", action="store_true", help="3 symbols only")
    ap.add_argument("--capital", type=float, default=10000.0)
    ap.add_argument("--out-dir", default=str(ROOT / "reports"))
    args = ap.parse_args()

    data = run_benchmark(period=args.period, interval=args.interval, quick=args.quick, capital=args.capital)
    json_path, md_path = write_outputs(data, Path(args.out_dir))
    print(f"[bench] JSON: {json_path}")
    print(f"[bench] MD:   {md_path}")
    print(f"[bench] Results: {len(data['results'])} symbols, gate_passes={sum(1 for r in data['results'] if (r.get('walk_forward') or {}).get('promotion_gate_pass'))}")


if __name__ == "__main__":
    main()
