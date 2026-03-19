#!/usr/bin/env python3
"""
Generate dashboard-compatible copy trader data files.
Reads from copy_trader_intel/data/ and writes to alpha_engine/data/
for the funds.html dashboard to consume.

Produces TWO clear categories per source:
  1. "Their Positions" — actual open positions scraped from on-chain/exchange
  2. "Our Strategy Clones" — our reverse-engineered picks (proven_trader_strategy_clone)
"""

import json
import requests
from datetime import datetime, timezone
from pathlib import Path
from collections import Counter

# Binance price API (geo-safe)
BINANCE_APIS = [
    "https://data-api.binance.vision",
    "https://api.binance.us",
    "https://api.binance.com",
]

_price_cache = {}


def get_live_price(symbol):
    """Fetch current price from Binance with caching."""
    if symbol in _price_cache:
        return _price_cache[symbol]
    for base in BINANCE_APIS:
        try:
            r = requests.get(f"{base}/api/v3/ticker/price",
                             params={"symbol": symbol}, timeout=5)
            if r.status_code == 200:
                price = float(r.json()["price"])
                _price_cache[symbol] = price
                return price
        except Exception:
            continue
    return None


def calc_unrealized_pnl(entry_price, current_price, direction):
    """Calculate unrealized PnL percentage."""
    if not entry_price or not current_price or entry_price == 0:
        return 0.0
    if direction == "LONG" or direction == "BUY":
        return round((current_price - entry_price) / entry_price * 100, 2)
    else:  # SHORT / SELL
        return round((entry_price - current_price) / entry_price * 100, 2)

CT_DATA = Path(__file__).parent / "data"
ALPHA_DATA = Path(__file__).parent.parent / "alpha_engine" / "data"


def load_json(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


# Aliases to match picks to sources — expanded to catch all naming patterns
SOURCE_ALIASES = {
    "hyperliquid": ["hyperliquid", "hl_copy_", "copy_hl_", "_hl_", "clone_hl_"],
    "okx": ["okx"],
    "bybit": ["bybit"],
    "bitget": ["bitget"],
    "bingx": ["bingx"],
    "gate": ["gate"],
    "dex": ["dex", "gmx", "dydx", "gains", "copin"],
}


def classify_pick(pick):
    """Classify a pick as 'their_position' or 'our_clone'."""
    stype = pick.get("source_strategy_type", "")
    strategy = pick.get("strategy", "")
    if stype == "proven_trader_strategy_clone" or strategy.startswith("clone_"):
        return "our_clone"
    return "their_position"


def pick_matches_source(pick, source_key):
    """Check if a pick belongs to a particular exchange source."""
    aliases = SOURCE_ALIASES.get(source_key, [source_key])
    combined = (
        pick.get("strategy", "") +
        pick.get("source_system", "") +
        pick.get("id", "")
    ).lower()
    return any(a in combined for a in aliases)


def build_source_portfolio(source_key, picks, trader_profiles):
    """Build portfolio stats for a single exchange source, split by type."""
    source_picks = [p for p in picks if pick_matches_source(p, source_key)]

    # Split into their positions vs our clones
    their_picks = [p for p in source_picks if classify_pick(p) == "their_position"]
    our_clones = [p for p in source_picks if classify_pick(p) == "our_clone"]

    # Stats for their positions
    their_open = [p for p in their_picks if p.get("status") == "OPEN"]
    their_closed = [p for p in their_picks if p.get("status") in ("TP_HIT", "SL_HIT", "CLOSED", "EXIT")]
    their_wins = sum(1 for p in their_closed if (p.get("pnl_pct") or 0) > 0)
    their_losses = sum(1 for p in their_closed if (p.get("pnl_pct") or 0) <= 0)
    their_total = their_wins + their_losses
    their_pnl = sum(p.get("pnl_pct", 0) or 0 for p in their_closed)

    # Stats for our clones
    clone_open = [p for p in our_clones if p.get("status") == "OPEN"]
    clone_closed = [p for p in our_clones if p.get("status") in ("TP_HIT", "SL_HIT", "CLOSED", "EXIT")]
    clone_wins = sum(1 for p in clone_closed if (p.get("pnl_pct") or 0) > 0)
    clone_losses = sum(1 for p in clone_closed if (p.get("pnl_pct") or 0) <= 0)
    clone_total = clone_wins + clone_losses
    clone_pnl = sum(p.get("pnl_pct", 0) or 0 for p in clone_closed)

    # Get trader profiles for this source
    source_traders = []
    for tp in trader_profiles:
        label = (tp.get("label", "") + tp.get("name", "")).lower()
        if source_key in label or any(source_key in str(v).lower() for v in [tp.get("source", ""), tp.get("exchange", "")]):
            source_traders.append(tp)

    avg_wr = 0
    if source_traders:
        wrs = [t.get("win_rate", 0) for t in source_traders if t.get("win_rate", 0) > 0]
        avg_wr = sum(wrs) / len(wrs) * 100 if wrs else 0

    # Build recent trades list — OUR CLONES FIRST so they're always visible
    recent = []
    total_unrealized = 0.0
    for p in (our_clones + their_picks):
        ptype = classify_pick(p)
        entry = p.get("entry_price", 0)
        sym = p.get("symbol", "")
        direction = p.get("direction", "LONG")
        pnl = p.get("pnl_pct", 0) or 0

        # Calculate unrealized PnL for OPEN positions
        if p.get("status") == "OPEN" and entry and entry > 0:
            current = get_live_price(sym)
            if current:
                pnl = calc_unrealized_pnl(entry, current, direction)
                total_unrealized += pnl

        # Get entry timestamp (from pick data)
        entry_ts = p.get("timestamp", p.get("entry_date", p.get("created_at", "")))

        # Type label for dashboard display
        if ptype == "our_clone":
            type_label = "OUR CLONE"
        else:
            type_label = "THEIR PICK"

        recent.append({
            "symbol": sym,
            "direction": direction,
            "entry_price": entry,
            "exit_price": p.get("exit_price"),
            "pnl_pct": pnl,
            "hold_time": f"{p.get('hold_days', 0) or 0}d" if p.get("hold_days") else "OPEN",
            "strategy": p.get("strategy", ""),
            "type": ptype,
            "type_label": type_label,
            "entry_date": entry_ts,
            "take_profit": p.get("take_profit"),
            "stop_loss": p.get("stop_loss"),
            "clone_source": p.get("clone_source_trader", ""),
            "clone_expected_wr": p.get("clone_expected_wr", None),
        })

    all_total = (their_total or len(their_open)) + (clone_total or len(clone_open))

    return {
        "name": source_key,
        "total_trades": all_total,
        "wins": their_wins + clone_wins,
        "losses": their_losses + clone_losses,
        "win_rate": ((their_wins + clone_wins) / max(their_total + clone_total, 1) * 100) if (their_total + clone_total) > 0 else avg_wr,
        "realized_pnl": their_pnl + clone_pnl,
        "unrealized_pnl": round(total_unrealized, 2),
        "sharpe_ratio": 0,
        "max_drawdown": 0,
        "expectancy": ((their_pnl + clone_pnl) / max(their_total + clone_total, 1)) if (their_total + clone_total) > 0 else 0,
        "avg_hold_time": "--",
        "open_positions": len(their_open) + len(clone_open),
        "tracked_traders": len(source_traders),
        "trades_list": recent,
        # NEW: breakdown by type
        "their_positions": {
            "open": len(their_open),
            "closed": their_total,
            "wins": their_wins,
            "losses": their_losses,
            "pnl": round(their_pnl, 2),
        },
        "our_clones": {
            "open": len(clone_open),
            "closed": clone_total,
            "wins": clone_wins,
            "losses": clone_losses,
            "pnl": round(clone_pnl, 2),
        },
    }


def build_patterns(picks, qualified_traders):
    """Build aggregated pattern data for the dashboard."""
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

    # Trader quality overview from qualified_traders.json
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

    # Separate clone picks vs copy picks
    clone_count = sum(1 for p in picks if classify_pick(p) == "our_clone")
    copy_count = sum(1 for p in picks if classify_pick(p) == "their_position")

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "top_symbols": top_symbols,
        "consensus_picks": len(consensus),
        "consensus": consensus,
        "avg_hold_time": "--",
        "total_picks_tracked": len(picks),
        "their_positions_count": copy_count,
        "our_clones_count": clone_count,
        "total_traders_qualified": len(traders_data),
        "long_short_ratio": f"{directions.get('LONG', 0)}L / {directions.get('SHORT', 0)}S",
        "top_traders": trader_stats,
    }


def main():
    # Load all data
    all_picks = load_json(CT_DATA / "active_picks.json") or []
    qualified = load_json(CT_DATA / "qualified_traders.json") or {}

    # Always merge clone_picks.json (our strategy clones) into active_picks
    # This ensures clones aren't lost when the scraper overwrites active_picks
    clone_picks = load_json(CT_DATA / "clone_picks.json") or []
    if clone_picks:
        # Remove old clones from active, then add fresh
        all_picks = [p for p in all_picks if p.get("source_strategy_type") != "proven_trader_strategy_clone"]

        # DIRECTIONAL CONFLICT FILTER:
        # If the trader is SHORT on BTCUSDT, remove our clone LONG on BTCUSDT.
        # Build a lookup of trader actual directions per symbol
        their_directions = {}
        for p in all_picks:
            sym = p.get("symbol", "")
            d = p.get("direction", "").upper()
            if sym and d and p.get("source_strategy_type") != "proven_trader_strategy_clone":
                if sym not in their_directions:
                    their_directions[sym] = set()
                their_directions[sym].add(d)

        # Filter clones: keep only those that agree with the trader's actual direction
        filtered_clones = []
        removed = 0
        for c in clone_picks:
            sym = c.get("symbol", "")
            clone_dir = c.get("direction", "").upper()
            actual_dirs = their_directions.get(sym, set())
            if actual_dirs and clone_dir and clone_dir not in actual_dirs:
                removed += 1  # Clone disagrees with every trader's direction — skip
            else:
                filtered_clones.append(c)

        all_picks.extend(filtered_clones)
        # Persist merged file so /audit also sees the clones
        with open(CT_DATA / "active_picks.json", "w", encoding="utf-8") as f:
            json.dump(all_picks, f, indent=2, default=str)
        print(f"  [MERGE] {len(filtered_clones)} clone picks merged ({removed} removed — disagreed with trader direction)")

    # Load per-exchange picks
    for exchange in ["okx", "bybit", "bitget", "bingx", "gate"]:
        exchange_picks = load_json(CT_DATA / f"{exchange}_picks.json") or []
        if exchange_picks:
            for p in exchange_picks:
                if "strategy" not in p:
                    p["strategy"] = f"copy_{exchange}"
            all_picks.extend(exchange_picks)

    # Deduplicate by id
    seen_ids = set()
    unique_picks = []
    for p in all_picks:
        pid = p.get("id", str(id(p)))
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
    for p in portfolio["portfolios"]:
        tp = p.get("their_positions", {})
        oc = p.get("our_clones", {})
        print(f"     {p['name']}: their_positions={tp.get('open',0)} open / {tp.get('closed',0)} closed | "
              f"our_clones={oc.get('open',0)} open / {oc.get('closed',0)} closed")

    with open(ALPHA_DATA / "copy_trader_patterns.json", "w", encoding="utf-8") as f:
        json.dump(patterns, f, indent=2)
    print(f"[OK] Wrote copy_trader_patterns.json ({patterns['total_picks_tracked']} picks, "
          f"{patterns.get('their_positions_count', 0)} their + {patterns.get('our_clones_count', 0)} clones, "
          f"{patterns['consensus_picks']} consensus)")


if __name__ == "__main__":
    main()
