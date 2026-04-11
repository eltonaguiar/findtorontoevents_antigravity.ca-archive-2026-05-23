"""Strategy x Symbol pair bleed audit — find targeted blocks WITHOUT killing whole strategies.

Most ban audits focus on either strategies (audit_stale_bans_pass2.py) or
symbols (audit_per_symbol_bleed.py). But the most surgical surface is the
(strategy, symbol) PAIR — when a profitable strategy has a single toxic
symbol, banning the strategy is overkill and banning the symbol is
collateral damage. The right surface is the BLOCKED_STRATEGY_SYMBOL_PAIRS
set in audit_trail/quality_gates.py:893+.

This tool finds combos that meet ALL:
  - n >= 5 closed picks for the (strategy, symbol) pair
  - WR <= 25% (very bad)
  - Total PnL <= -3% summed
  - The PARENT strategy has a positive total PnL on OTHER symbols
    (so the strategy itself isn't the problem)
  - The PARENT symbol has a positive total PnL with OTHER strategies
    (so the symbol itself isn't the problem)

This last constraint is what makes it surgical: we only flag pairs where
the targeted block is strictly necessary — neither the strategy nor the
symbol alone is bad, only the combination.

Output:
  tools/data/strategy_symbol_pair_bleed_audit.json
  + stdout summary

Read-only. No production files modified.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DASHBOARD_DATA = REPO_ROOT / "audit_dashboard" / "data" / "dashboard_data.json"
OUT_PATH = REPO_ROOT / "tools" / "data" / "strategy_symbol_pair_bleed_audit.json"

# Hard criteria
PAIR_MIN_TRADES = 5
PAIR_MAX_WR_PCT = 25.0
PAIR_MAX_PNL_PCT = -3.0
# Surgical criteria
STRATEGY_OTHER_SYMS_PNL_MIN = 0.0  # parent strategy must be net-positive on OTHER symbols
SYMBOL_OTHER_STRATS_PNL_MIN = 0.0  # parent symbol must be net-positive with OTHER strategies


def _load_picks() -> list[dict]:
    if not DASHBOARD_DATA.exists():
        return []
    try:
        d = json.loads(DASHBOARD_DATA.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return d.get("picks", {}).get("recent_closed", []) or []


def _is_win(p: dict) -> bool | None:
    s = str(p.get("status") or p.get("outcome") or "").upper()
    if s in ("WON", "WIN", "TP_HIT"):
        return True
    if s in ("LOST", "LOSS", "SL_HIT"):
        return False
    pnl = p.get("pnl_pct")
    if pnl is None:
        return None
    try:
        return float(pnl) > 0
    except (TypeError, ValueError):
        return None


def _pnl(p: dict) -> float | None:
    v = p.get("pnl_pct")
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def main() -> int:
    picks = _load_picks()
    if not picks:
        print("[error] no closed picks loaded", file=sys.stderr)
        return 2

    # Build per-pair stats AND parent rollups
    pair_trades: dict[tuple[str, str], list[tuple[bool, float]]] = defaultdict(list)
    strat_total_pnl: dict[str, float] = defaultdict(float)
    strat_total_n: dict[str, int] = defaultdict(int)
    sym_total_pnl: dict[str, float] = defaultdict(float)
    sym_total_n: dict[str, int] = defaultdict(int)
    pair_asset_class: dict[tuple[str, str], str] = {}

    for p in picks:
        sym = str(p.get("symbol", "")).upper()
        strat = str(p.get("strategy") or p.get("source_system") or "")
        if not (sym and strat):
            continue
        win = _is_win(p)
        pnl = _pnl(p)
        if win is None or pnl is None:
            continue
        key = (strat, sym)
        pair_trades[key].append((win, pnl))
        strat_total_pnl[strat] += pnl
        strat_total_n[strat] += 1
        sym_total_pnl[sym] += pnl
        sym_total_n[sym] += 1
        if key not in pair_asset_class:
            ac = p.get("asset_class") or p.get("category")
            if ac:
                pair_asset_class[key] = str(ac).upper()

    flagged = []
    no_flag_with_data = 0

    for (strat, sym), trades in pair_trades.items():
        n = len(trades)
        if n < PAIR_MIN_TRADES:
            continue
        wins = sum(1 for w, _ in trades if w)
        wr = wins / n * 100
        total_pnl = sum(pn for _, pn in trades)
        # Hard pair criteria
        if not (wr <= PAIR_MAX_WR_PCT and total_pnl <= PAIR_MAX_PNL_PCT):
            no_flag_with_data += 1
            continue
        # Parent strategy on OTHER symbols
        strat_other_pnl = strat_total_pnl[strat] - total_pnl
        strat_other_n = strat_total_n[strat] - n
        if strat_other_n <= 0 or strat_other_pnl < STRATEGY_OTHER_SYMS_PNL_MIN:
            continue  # strategy as a whole is bad — broader fix needed
        # Parent symbol with OTHER strategies
        sym_other_pnl = sym_total_pnl[sym] - total_pnl
        sym_other_n = sym_total_n[sym] - n
        if sym_other_n <= 0 or sym_other_pnl < SYMBOL_OTHER_STRATS_PNL_MIN:
            continue  # symbol as a whole is bad — symbol-level block (different audit)

        flagged.append({
            "strategy": strat,
            "symbol": sym,
            "asset_class": pair_asset_class.get((strat, sym)),
            "pair_n": n,
            "pair_wins": wins,
            "pair_wr_pct": round(wr, 2),
            "pair_total_pnl_pct": round(total_pnl, 2),
            "pair_avg_pnl_pct": round(total_pnl / n, 4),
            "strategy_other_n": strat_other_n,
            "strategy_other_pnl_pct": round(strat_other_pnl, 2),
            "symbol_other_n": sym_other_n,
            "symbol_other_pnl_pct": round(sym_other_pnl, 2),
        })

    # Rank: worst pair PnL first
    flagged.sort(key=lambda r: r["pair_total_pnl_pct"])

    summary = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "criteria": {
            "pair_min_trades": PAIR_MIN_TRADES,
            "pair_max_wr_pct": PAIR_MAX_WR_PCT,
            "pair_max_pnl_pct": PAIR_MAX_PNL_PCT,
            "surgical_filter": "strategy positive on OTHER symbols AND symbol positive with OTHER strategies",
        },
        "total_pairs_evaluated": len(pair_trades),
        "pairs_with_min_trades": sum(1 for trades in pair_trades.values() if len(trades) >= PAIR_MIN_TRADES),
        "flagged_count": len(flagged),
        "flagged": flagged,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")

    print(f"=== Strategy x Symbol pair bleed audit ===")
    print(f"  total pairs: {len(pair_trades)}")
    print(f"  pairs with n>={PAIR_MIN_TRADES}: {summary['pairs_with_min_trades']}")
    print(f"  flagged surgical (strategy OK + symbol OK + pair toxic): {len(flagged)}")
    print()

    if flagged:
        print(f"--- SURGICAL BLOCKS RECOMMENDED (top 20) ---")
        print(f"  {'strategy':<38} {'symbol':<12} {'class':<10} pair_n  pair_WR  pair_pnl   strat_other  sym_other")
        for r in flagged[:20]:
            print(
                f"  {r['strategy'][:38]:<38} "
                f"{r['symbol']:<12} "
                f"{(r['asset_class'] or '?'):<10} "
                f"{r['pair_n']:>6} "
                f"{r['pair_wr_pct']:>6.1f}% "
                f"{r['pair_total_pnl_pct']:>+8.2f}% "
                f"  n={r['strategy_other_n']:>3}/+{r['strategy_other_pnl_pct']:>6.1f}%  "
                f"n={r['symbol_other_n']:>3}/+{r['symbol_other_pnl_pct']:>6.1f}%"
            )
    else:
        print("  No surgical blocks needed — every toxic pair has either a bad parent strategy or bad parent symbol.")

    print()
    print(f"  wrote: {OUT_PATH.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
