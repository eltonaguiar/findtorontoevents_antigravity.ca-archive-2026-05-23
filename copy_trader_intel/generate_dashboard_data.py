#!/usr/bin/env python3
"""
Generate dashboard-compatible copy trader data files.
Reads from copy_trader_intel/data/ and writes to alpha_engine/data/
for the funds.html dashboard to consume.
"""

import json
from datetime import datetime, timezone
from pathlib import Path
from collections import Counter

CT_DATA = Path(__file__).parent / "data"
ALPHA_DATA = Path(__file__).parent.parent / "alpha_engine" / "data"


def load_json(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


SOURCE_ALIASES = {
    "hyperliquid": ["hyperliquid", "copy_hl_", "_hl_"],
    "okx": ["okx"],
    "bybit": ["bybit"],
    "bitget": ["bitget"],
    "bingx": ["bingx"],
    "gate": ["gate"],
    "dex": ["dex", "gmx", "dydx", "gains", "copin"],
}


def build_source_portfolio(source_key, picks, trader_profiles):
    """Build portfolio stats for a single exchange source."""
    aliases = SOURCE_ALIASES.get(source_key, [source_key])
    source_picks = [p for p in picks if any(
        a in (p.get("strategy", "") + p.get("source_system", "")).lower() for a in aliases
    )]

    open_picks = [p for p in source_picks if p.get("status") == "OPEN"]
    closed_picks = [p for p in source_picks if p.get("status") in ("TP_HIT", "SL_HIT", "CLOSED", "EXIT")]

    wins = sum(1 for p in closed_picks if (p.get("pnl_pct") or 0) > 0)
    losses = sum(1 for p in closed_picks if (p.get("pnl_pct") or 0) <= 0)
    total = wins + losses

    realized_pnl = sum(p.get("pnl_pct", 0) or 0 for p in closed_picks)
    unrealized_pnl = 0  # Would need live prices to calculate

    # Get trader stats for this source
    source_traders = []
    for tp in trader_profiles:
        label = (tp.get("label", "") + tp.get("name", "")).lower()
        if source_key in label or any(source_key in str(v).lower() for v in [tp.get("source", ""), tp.get("exchange", "")]):
            source_traders.append(tp)

    avg_wr = 0
    if source_traders:
        wrs = [t.get("win_rate", 0) for t in source_traders if t.get("win_rate", 0) > 0]
        avg_wr = sum(wrs) / len(wrs) * 100 if wrs else 0

    # Build recent trades list
    recent = []
    for p in (closed_picks + open_picks)[:20]:
        recent.append({
            "symbol": p.get("symbol", ""),
            "direction": p.get("direction", ""),
            "entry_price": p.get("entry_price", 0),
            "exit_price": p.get("exit_price"),
            "pnl_pct": p.get("pnl_pct", 0),
            "hold_time": f"{p.get('hold_days', 0) or 0}d" if p.get("hold_days") else "OPEN",
            "strategy": p.get("strategy", ""),
        })

    return {
        "name": source_key,
        "total_trades": total if total > 0 else len(open_picks),
        "wins": wins,
        "losses": losses,
        "win_rate": (wins / total * 100) if total > 0 else avg_wr,
        "realized_pnl": realized_pnl,
        "unrealized_pnl": unrealized_pnl,
        "sharpe_ratio": 0,
        "max_drawdown": 0,
        "expectancy": (realized_pnl / total) if total > 0 else 0,
        "avg_hold_time": "--",
        "open_positions": len(open_picks),
        "tracked_traders": len(source_traders),
        "trades_list": recent,
    }


def build_patterns(picks, qualified_traders):
    """Build aggregated pattern data for the dashboard."""
    # Top symbols
    symbols = Counter()
    directions = Counter()
    for p in picks:
        sym = p.get("symbol", "")
        if sym:
            symbols[sym] += 1
            directions[p.get("direction", "LONG")] += 1

    top_symbols = [{"symbol": s, "count": c} for s, c in symbols.most_common(10)]

    # Consensus picks (same symbol from multiple traders)
    symbol_traders = {}
    for p in picks:
        sym = p.get("symbol", "")
        trader = p.get("strategy", "")
        if sym and trader:
            symbol_traders.setdefault(sym, set()).add(trader)

    consensus = []
    for sym, traders in symbol_traders.items():
        if len(traders) >= 2:
            pick = next((p for p in picks if p.get("symbol") == sym), {})
            consensus.append({
                "symbol": sym,
                "direction": pick.get("direction", "LONG"),
                "trader_count": len(traders),
                "traders": list(traders)[:5],
                "avg_confidence": pick.get("confidence", 0.5),
            })

    # Trader quality overview
    trader_stats = []
    traders_data = qualified_traders.get("traders", []) if isinstance(qualified_traders, dict) else []
    for t in traders_data[:10]:
        trader_stats.append({
            "label": t.get("label", t.get("address", "")[:8]),
            "win_rate": round(t.get("win_rate", 0) * 100, 1),
            "pnl": round(t.get("total_realized_pnl", 0), 2),
            "edge_score": t.get("edge_score", 0),
            "trades": t.get("total_trades", 0),
            "profit_factor": t.get("profit_factor", 0),
        })

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "top_symbols": top_symbols,
        "consensus_picks": len(consensus),
        "consensus": consensus,
        "avg_hold_time": "--",
        "total_picks_tracked": len(picks),
        "total_traders_qualified": len(traders_data),
        "long_short_ratio": f"{directions.get('LONG', 0)}L / {directions.get('SHORT', 0)}S",
        "top_traders": trader_stats,
    }


def main():
    # Load all data
    all_picks = load_json(CT_DATA / "active_picks.json") or []
    qualified = load_json(CT_DATA / "qualified_traders.json") or {}

    # Load per-exchange picks
    for exchange in ["okx", "bybit", "bitget", "bingx", "gate"]:
        exchange_picks = load_json(CT_DATA / f"{exchange}_picks.json") or []
        if exchange_picks:
            # Tag with source if not already
            for p in exchange_picks:
                if "strategy" not in p:
                    p["strategy"] = f"copy_{exchange}"
            all_picks.extend(exchange_picks)

    # Deduplicate by id
    seen_ids = set()
    unique_picks = []
    for p in all_picks:
        pid = p.get("id", str(p))
        if pid not in seen_ids:
            seen_ids.add(pid)
            unique_picks.append(p)

    # Load trader profiles
    all_profiles = []
    for f in CT_DATA.glob("*_trader_profiles.json"):
        data = load_json(f)
        if isinstance(data, dict):
            all_profiles.extend(data.get("profiles", data.get("traders", [])))
        elif isinstance(data, list):
            all_profiles.extend(data)

    # Build portfolio data per source
    portfolio = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "portfolios": []
    }
    for source in ["hyperliquid", "okx", "bybit", "bitget", "bingx", "gate", "dex"]:
        src_data = build_source_portfolio(source, unique_picks, all_profiles)
        if src_data["total_trades"] > 0 or src_data["open_positions"] > 0:
            portfolio["portfolios"].append(src_data)

    # Build patterns
    patterns = build_patterns(unique_picks, qualified)

    # Save to alpha_engine/data/
    ALPHA_DATA.mkdir(parents=True, exist_ok=True)

    with open(ALPHA_DATA / "portfolio_copytrader.json", "w", encoding="utf-8") as f:
        json.dump(portfolio, f, indent=2)
    print(f"[OK] Wrote portfolio_copytrader.json ({len(portfolio['portfolios'])} sources)")

    with open(ALPHA_DATA / "copy_trader_patterns.json", "w", encoding="utf-8") as f:
        json.dump(patterns, f, indent=2)
    print(f"[OK] Wrote copy_trader_patterns.json ({patterns['total_picks_tracked']} picks, {patterns['consensus_picks']} consensus)")


if __name__ == "__main__":
    main()
