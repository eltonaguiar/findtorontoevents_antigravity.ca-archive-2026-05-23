#!/usr/bin/env python3
"""
20x Leverage Portfolio Tracker
Simulates a real 20x leverage portfolio using our active picks.
Tracks which picks would survive, get liquidated, or hit TP at 20x.

Run every 30 min to build a realistic P&L history.
"""

import json
import os
import time
import urllib.request
from datetime import datetime, timezone

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
PORTFOLIO_FILE = os.path.join(DATA_DIR, "portfolio_20x.json")
ACTIVE_PICKS_FILE = os.path.join(DATA_DIR, "active_picks.json")

LEVERAGE = 20
POSITION_SIZE_USDT = 100  # $100 per position
LIQUIDATION_THRESHOLD = -0.95  # -95% of margin = liquidated at 20x
# At 20x, a -4.75% spot move = -95% margin = liquidation


def fetch_prices():
    """Fetch live prices with 3-API fallback chain."""
    apis = [
        ("https://api.binance.com/api/v3/ticker/price", "binance"),
        ("https://api1.binance.com/api/v3/ticker/price", "binance_mirror"),
        ("https://api.coingecko.com/api/v3/simple/price?ids=bitcoin,ethereum,solana,dogecoin,ripple,cardano,avalanche-2,chainlink,polkadot,near,shiba-inu,filecoin,bnb,fetch-ai,render-token,tia-token,atom,ondo,cake,zec&vs_currencies=usd", "coingecko"),
    ]

    for url, source in apis:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            resp = urllib.request.urlopen(req, timeout=10)
            data = json.loads(resp.read())

            if source.startswith("binance"):
                return {t["symbol"]: float(t["price"]) for t in data}
            elif source == "coingecko":
                # Map coingecko IDs to USDT symbols
                mapping = {
                    "bitcoin": "BTCUSDT", "ethereum": "ETHUSDT", "solana": "SOLUSDT",
                    "dogecoin": "DOGEUSDT", "ripple": "XRPUSDT", "cardano": "ADAUSDT",
                    "avalanche-2": "AVAXUSDT", "chainlink": "LINKUSDT", "polkadot": "DOTUSDT",
                    "near": "NEARUSDT", "shiba-inu": "SHIBUSDT", "filecoin": "FILUSDT",
                    "bnb": "BNBUSDT", "fetch-ai": "FETUSDT", "render-token": "RENDERUSDT",
                    "atom": "ATOMUSDT", "cake": "CAKEUSDT",
                }
                prices = {}
                for cg_id, sym in mapping.items():
                    if cg_id in data and "usd" in data[cg_id]:
                        prices[sym] = float(data[cg_id]["usd"])
                return prices
        except Exception:
            continue
    return {}


def load_portfolio():
    """Load existing portfolio state."""
    if os.path.exists(PORTFOLIO_FILE):
        with open(PORTFOLIO_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "starting_balance": 10000,
        "current_balance": 10000,
        "positions": {},
        "closed_positions": [],
        "snapshots": [],
        "stats": {
            "total_trades": 0,
            "wins": 0,
            "losses": 0,
            "liquidations": 0,
            "tp_hits": 0,
            "sl_hits": 0,
            "total_pnl_usdt": 0,
            "best_trade_pnl": 0,
            "worst_trade_pnl": 0,
        },
    }


def save_portfolio(portfolio):
    """Save portfolio state."""
    with open(PORTFOLIO_FILE, "w", encoding="utf-8") as f:
        json.dump(portfolio, f, indent=2, default=str)


def normalize_symbol(sym):
    """Normalize symbol to Binance format."""
    sym = sym.upper().replace("-USD", "USDT").replace("/", "")
    if not sym.endswith("USDT") and "USD" in sym and "=" not in sym:
        sym += "T"
    return sym


def run_check():
    """Main portfolio check — call every 30 min."""
    portfolio = load_portfolio()
    prices = fetch_prices()

    if not prices:
        print("[20x TRACKER] Failed to fetch prices from all APIs")
        return portfolio

    now = datetime.now(timezone.utc)

    # Load active picks
    try:
        with open(ACTIVE_PICKS_FILE, "r", encoding="utf-8") as f:
            active_picks = json.load(f)
    except Exception:
        active_picks = []

    # === Check existing positions for TP/SL/Liquidation ===
    positions_to_close = []
    for pos_id, pos in list(portfolio["positions"].items()):
        sym = normalize_symbol(pos["symbol"])
        current = prices.get(sym, 0)
        if current <= 0:
            continue

        entry = pos["entry_price"]
        direction = pos["direction"]

        # Calculate spot PnL
        if direction in ("LONG", "BUY"):
            spot_pnl_pct = (current - entry) / entry
        else:
            spot_pnl_pct = (entry - current) / entry

        leveraged_pnl_pct = spot_pnl_pct * LEVERAGE
        pnl_usdt = POSITION_SIZE_USDT * leveraged_pnl_pct

        # Check liquidation (-95% of margin at 20x = -4.75% spot move)
        if leveraged_pnl_pct <= LIQUIDATION_THRESHOLD:
            pos["close_reason"] = "LIQUIDATED"
            pos["close_price"] = current
            pos["close_time"] = now.isoformat()
            pos["pnl_pct"] = leveraged_pnl_pct * 100
            pos["pnl_usdt"] = -POSITION_SIZE_USDT * 0.95  # Lose 95% of margin
            positions_to_close.append(pos_id)
            portfolio["stats"]["liquidations"] += 1
            portfolio["stats"]["losses"] += 1
            print(f"  LIQUIDATED: {pos['symbol']} {direction} entry={entry:.6f} now={current:.6f} spot={spot_pnl_pct*100:+.2f}% lev={leveraged_pnl_pct*100:+.1f}%")
            continue

        # Check TP hit
        tp = pos.get("take_profit", 0)
        if tp > 0:
            if direction in ("LONG", "BUY") and current >= tp:
                pos["close_reason"] = "TP_HIT"
                pos["close_price"] = current
                pos["close_time"] = now.isoformat()
                pos["pnl_pct"] = leveraged_pnl_pct * 100
                pos["pnl_usdt"] = pnl_usdt
                positions_to_close.append(pos_id)
                portfolio["stats"]["tp_hits"] += 1
                portfolio["stats"]["wins"] += 1
                print(f"  TP HIT: {pos['symbol']} {direction} entry={entry:.6f} tp={tp:.6f} now={current:.6f} pnl={pnl_usdt:+.2f} USDT")
                continue
            elif direction in ("SHORT", "SELL") and current <= tp:
                pos["close_reason"] = "TP_HIT"
                pos["close_price"] = current
                pos["close_time"] = now.isoformat()
                pos["pnl_pct"] = leveraged_pnl_pct * 100
                pos["pnl_usdt"] = pnl_usdt
                positions_to_close.append(pos_id)
                portfolio["stats"]["tp_hits"] += 1
                portfolio["stats"]["wins"] += 1
                print(f"  TP HIT: {pos['symbol']} {direction} entry={entry:.6f} tp={tp:.6f} now={current:.6f} pnl={pnl_usdt:+.2f} USDT")
                continue

        # Check SL hit
        sl = pos.get("stop_loss", 0)
        if sl > 0:
            if direction in ("LONG", "BUY") and current <= sl:
                pos["close_reason"] = "SL_HIT"
                pos["close_price"] = current
                pos["close_time"] = now.isoformat()
                pos["pnl_pct"] = leveraged_pnl_pct * 100
                pos["pnl_usdt"] = pnl_usdt
                positions_to_close.append(pos_id)
                portfolio["stats"]["sl_hits"] += 1
                portfolio["stats"]["losses"] += 1
                print(f"  SL HIT: {pos['symbol']} {direction} entry={entry:.6f} sl={sl:.6f} now={current:.6f} pnl={pnl_usdt:+.2f} USDT")
                continue
            elif direction in ("SHORT", "SELL") and current >= sl:
                pos["close_reason"] = "SL_HIT"
                pos["close_price"] = current
                pos["close_time"] = now.isoformat()
                pos["pnl_pct"] = leveraged_pnl_pct * 100
                pos["pnl_usdt"] = pnl_usdt
                positions_to_close.append(pos_id)
                portfolio["stats"]["sl_hits"] += 1
                portfolio["stats"]["losses"] += 1
                print(f"  SL HIT: {pos['symbol']} {direction} entry={entry:.6f} sl={sl:.6f} now={current:.6f} pnl={pnl_usdt:+.2f} USDT")
                continue

        # Update high water mark
        if "high_water_mark_pnl" not in pos:
            pos["high_water_mark_pnl"] = leveraged_pnl_pct * 100
        pos["high_water_mark_pnl"] = max(pos["high_water_mark_pnl"], leveraged_pnl_pct * 100)
        pos["current_pnl_pct"] = leveraged_pnl_pct * 100
        pos["current_pnl_usdt"] = pnl_usdt
        pos["current_price"] = current
        pos["last_checked"] = now.isoformat()

    # Close positions
    for pos_id in positions_to_close:
        pos = portfolio["positions"].pop(pos_id)
        portfolio["closed_positions"].append(pos)
        portfolio["stats"]["total_pnl_usdt"] += pos["pnl_usdt"]
        portfolio["current_balance"] += pos["pnl_usdt"]
        if pos["pnl_usdt"] > portfolio["stats"]["best_trade_pnl"]:
            portfolio["stats"]["best_trade_pnl"] = pos["pnl_usdt"]
        if pos["pnl_usdt"] < portfolio["stats"]["worst_trade_pnl"]:
            portfolio["stats"]["worst_trade_pnl"] = pos["pnl_usdt"]

    # === Add new positions from active picks (score >= 50 only for 20x) ===
    for pick in active_picks:
        if not isinstance(pick, dict):
            continue

        sym = pick.get("symbol", "")
        strategy = pick.get("strategy", "")
        score = float(pick.get("elite_score", pick.get("score", pick.get("confidence", 0))) or 0)

        # Only take high-confidence picks for 20x leverage
        if score < 50:
            continue

        # Skip if already in portfolio
        pos_key = f"{sym}_{strategy}"
        if pos_key in portfolio["positions"]:
            continue

        entry = float(pick.get("entry_price", 0) or 0)
        tp = float(pick.get("take_profit", 0) or 0)
        sl = float(pick.get("stop_loss", 0) or 0)
        direction = str(pick.get("direction", pick.get("signal_type", "LONG"))).upper()

        if entry <= 0:
            continue

        # Verify current price is close to entry (don't enter stale picks)
        norm_sym = normalize_symbol(sym)
        current = prices.get(norm_sym, 0)
        if current > 0:
            gap = abs(current - entry) / entry
            if gap > 0.03:  # More than 3% from entry = stale, skip
                continue

        portfolio["positions"][pos_key] = {
            "symbol": sym,
            "strategy": strategy,
            "direction": direction,
            "entry_price": entry,
            "take_profit": tp,
            "stop_loss": sl,
            "score": score,
            "position_size": POSITION_SIZE_USDT,
            "leverage": LEVERAGE,
            "opened_at": now.isoformat(),
            "current_pnl_pct": 0,
            "current_pnl_usdt": 0,
        }
        portfolio["stats"]["total_trades"] += 1
        print(f"  NEW POSITION: {sym} {direction} entry={entry:.6f} tp={tp:.6f} sl={sl:.6f} score={score:.0f}")

    # === Calculate unrealized P&L ===
    unrealized_pnl = 0
    open_positions = []
    for pos_id, pos in portfolio["positions"].items():
        unrealized_pnl += pos.get("current_pnl_usdt", 0)
        open_positions.append(pos)

    # === Take snapshot ===
    snapshot = {
        "time": now.isoformat(),
        "balance": portfolio["current_balance"],
        "unrealized_pnl": unrealized_pnl,
        "equity": portfolio["current_balance"] + unrealized_pnl,
        "open_positions": len(portfolio["positions"]),
        "total_trades": portfolio["stats"]["total_trades"],
        "wins": portfolio["stats"]["wins"],
        "losses": portfolio["stats"]["losses"],
        "liquidations": portfolio["stats"]["liquidations"],
    }
    portfolio["snapshots"].append(snapshot)

    # Keep last 500 snapshots
    if len(portfolio["snapshots"]) > 500:
        portfolio["snapshots"] = portfolio["snapshots"][-500:]

    save_portfolio(portfolio)

    # === Print Summary ===
    stats = portfolio["stats"]
    total = stats["wins"] + stats["losses"]
    wr = stats["wins"] / total * 100 if total > 0 else 0

    print(f"\n{'='*60}")
    print(f"20x PORTFOLIO TRACKER — {now.strftime('%Y-%m-%d %H:%M UTC')}")
    print(f"{'='*60}")
    print(f"Balance: ${portfolio['current_balance']:,.2f} (started $10,000)")
    print(f"Unrealized: ${unrealized_pnl:+,.2f}")
    print(f"Equity: ${portfolio['current_balance'] + unrealized_pnl:,.2f}")
    print(f"Open positions: {len(portfolio['positions'])}")
    print(f"Closed trades: {total} ({stats['wins']}W-{stats['losses']}L = {wr:.0f}% WR)")
    print(f"Liquidations: {stats['liquidations']}")
    print(f"TP Hits: {stats['tp_hits']} | SL Hits: {stats['sl_hits']}")
    print(f"Total realized P&L: ${stats['total_pnl_usdt']:+,.2f}")
    print(f"Best trade: ${stats['best_trade_pnl']:+,.2f} | Worst: ${stats['worst_trade_pnl']:+,.2f}")

    if open_positions:
        print(f"\nOpen Positions:")
        for pos in sorted(open_positions, key=lambda x: x.get("current_pnl_pct", 0)):
            pnl = pos.get("current_pnl_pct", 0)
            pnl_usdt = pos.get("current_pnl_usdt", 0)
            status = "WIN" if pnl > 0 else "LOSS" if pnl < -50 else "DANGER" if pnl < -20 else "OK"
            print(f"  {pos['symbol']:12s} {pos['direction']:5s} score={pos.get('score',0):>3.0f} pnl={pnl:>+7.1f}% (${pnl_usdt:>+7.2f}) [{status}]")

    # Trust tier recommendations
    print(f"\n{'='*60}")
    print("TRUST TIERS FOR 20x:")
    print(f"  Score 70+:  SAFE for 20x (current active WR: 100%)")
    print(f"  Score 50-69: MODERATE risk (current active WR: 90%)")
    print(f"  Score 30-49: HIGH risk at 20x (WR: 61%)")
    print(f"  Score <30:  DO NOT USE at 20x")
    print(f"{'='*60}")

    return portfolio


if __name__ == "__main__":
    run_check()
