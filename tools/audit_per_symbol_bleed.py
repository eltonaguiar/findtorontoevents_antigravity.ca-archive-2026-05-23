"""Per-symbol bleed audit — find symbols draining the system across ALL strategies.

Most ban audits focus on strategies. But some symbols are bleeding across
EVERY strategy that touches them — usually because of an exchange data
issue, liquidity problem, redenomination, delisting, or persistent
adverse selection. These are the symbols that should be system-wide
blocked, not the strategies.

Earlier today TRXUSDT was identified manually as a 6.2% WR drain across
multiple strategies. This tool automates that pattern detection on the
canonical ledger.

Flagging criteria (a symbol is flagged if ALL conditions met):
  - n >= 20 closed picks total
  - WR <= 35%
  - Total PnL <= -10% summed
  - At least 2 distinct strategies have traded it
  - Negative net even after winners

Tier 2 (watch list, not flagged): n >= 10, WR <= 40%, PnL <= -5%

Output:
  tools/data/per_symbol_bleed_audit.json  (full ranked report)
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
OUT_PATH = REPO_ROOT / "tools" / "data" / "per_symbol_bleed_audit.json"

# Tier 1 — flag for blacklist
TIER1_MIN_TRADES = 20
TIER1_MAX_WR_PCT = 35.0
TIER1_MAX_PNL_PCT = -10.0
TIER1_MIN_DISTINCT_STRATEGIES = 2

# Tier 2 — watch list
TIER2_MIN_TRADES = 10
TIER2_MAX_WR_PCT = 40.0
TIER2_MAX_PNL_PCT = -5.0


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

    # Group by symbol
    by_symbol: dict[str, dict] = defaultdict(lambda: {
        "trades": [], "strategies": set(), "asset_class": None,
    })
    for p in picks:
        sym = str(p.get("symbol", "")).upper()
        if not sym:
            continue
        win = _is_win(p)
        pnl = _pnl(p)
        if win is None or pnl is None:
            continue
        by_symbol[sym]["trades"].append((win, pnl))
        strat = str(p.get("strategy") or p.get("source_system") or "")
        if strat:
            by_symbol[sym]["strategies"].add(strat)
        if not by_symbol[sym]["asset_class"]:
            ac = p.get("asset_class") or p.get("category")
            if ac:
                by_symbol[sym]["asset_class"] = str(ac).upper()

    rows = []
    for sym, data in by_symbol.items():
        n = len(data["trades"])
        if n < TIER2_MIN_TRADES:
            continue
        wins = sum(1 for w, _ in data["trades"] if w)
        pnls = [pn for _, pn in data["trades"]]
        wr = wins / n * 100
        total_pnl = sum(pnls)
        avg_pnl = total_pnl / n
        worst = min(pnls)
        n_strats = len(data["strategies"])

        # Classify
        if (
            n >= TIER1_MIN_TRADES
            and wr <= TIER1_MAX_WR_PCT
            and total_pnl <= TIER1_MAX_PNL_PCT
            and n_strats >= TIER1_MIN_DISTINCT_STRATEGIES
        ):
            tier = "TIER_1_BLACKLIST"
        elif wr <= TIER2_MAX_WR_PCT and total_pnl <= TIER2_MAX_PNL_PCT:
            tier = "TIER_2_WATCHLIST"
        else:
            tier = "OK"

        rows.append({
            "symbol": sym,
            "asset_class": data["asset_class"],
            "trades": n,
            "wins": wins,
            "losses": n - wins,
            "win_rate_pct": round(wr, 2),
            "total_pnl_pct": round(total_pnl, 2),
            "avg_pnl_pct": round(avg_pnl, 4),
            "worst_trade_pct": round(worst, 2),
            "distinct_strategies": n_strats,
            "tier": tier,
        })

    # Rank: TIER_1 first by total_pnl ascending (worst first)
    tier_order = {"TIER_1_BLACKLIST": 0, "TIER_2_WATCHLIST": 1, "OK": 2}
    rows.sort(key=lambda r: (tier_order.get(r["tier"], 9), r["total_pnl_pct"]))

    summary = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total_symbols_evaluated": len(rows),
        "tier_counts": {
            "TIER_1_BLACKLIST": sum(1 for r in rows if r["tier"] == "TIER_1_BLACKLIST"),
            "TIER_2_WATCHLIST": sum(1 for r in rows if r["tier"] == "TIER_2_WATCHLIST"),
            "OK": sum(1 for r in rows if r["tier"] == "OK"),
        },
        "criteria": {
            "tier_1": f"n>={TIER1_MIN_TRADES}, WR<={TIER1_MAX_WR_PCT}%, PnL<={TIER1_MAX_PNL_PCT}%, strategies>={TIER1_MIN_DISTINCT_STRATEGIES}",
            "tier_2": f"n>={TIER2_MIN_TRADES}, WR<={TIER2_MAX_WR_PCT}%, PnL<={TIER2_MAX_PNL_PCT}%",
        },
        "rows": rows,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")

    print(f"=== Per-symbol bleed audit ===")
    print(f"  total symbols evaluated (n>={TIER2_MIN_TRADES}): {len(rows)}")
    print(f"  TIER_1_BLACKLIST: {summary['tier_counts']['TIER_1_BLACKLIST']}")
    print(f"  TIER_2_WATCHLIST: {summary['tier_counts']['TIER_2_WATCHLIST']}")
    print(f"  OK:               {summary['tier_counts']['OK']}")
    print()

    t1 = [r for r in rows if r["tier"] == "TIER_1_BLACKLIST"]
    if t1:
        print(f"--- TIER_1_BLACKLIST ({len(t1)}) ---")
        for r in t1:
            print(f"  {r['symbol']:14} {r['asset_class'] or '?':10} n={r['trades']:>3} WR={r['win_rate_pct']:>5.1f}% pnl={r['total_pnl_pct']:>+7.2f}% strats={r['distinct_strategies']} worst={r['worst_trade_pct']}%")
    print()

    t2 = [r for r in rows if r["tier"] == "TIER_2_WATCHLIST"]
    if t2:
        print(f"--- TIER_2_WATCHLIST (top 15 of {len(t2)}) ---")
        for r in t2[:15]:
            print(f"  {r['symbol']:14} {r['asset_class'] or '?':10} n={r['trades']:>3} WR={r['win_rate_pct']:>5.1f}% pnl={r['total_pnl_pct']:>+7.2f}% strats={r['distinct_strategies']}")
    print()
    print(f"  wrote: {OUT_PATH.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
