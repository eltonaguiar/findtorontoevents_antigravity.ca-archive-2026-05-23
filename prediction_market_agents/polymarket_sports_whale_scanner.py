#!/usr/bin/env python3
"""
Inspect Polymarket for active sports betting markets and whale wallet signals.
This script searches for sports-related prediction markets and identifies
top wallets betting on them.
"""

import json
import ssl
import urllib.request
import urllib.parse
import re
import sys
from pathlib import Path

# Fix Windows terminal encoding
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass
from datetime import datetime, timezone

# Polymarket APIs
GAMMA_MARKETS_API = "https://gamma-api.polymarket.com/markets"
POSITIONS_API = "https://data-api.polymarket.com/positions"
DATA_TRADES_API = "https://data-api.polymarket.com/trades"

# SSL context
SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE


def fetch_json(url, params=None):
    """Fetch JSON from API."""
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"

    req = urllib.request.Request(
        url,
        headers={"User-Agent": "SportsWhaleHunter/1.0", "Accept": "application/json"}
    )

    try:
        with urllib.request.urlopen(req, timeout=15, context=SSL_CTX) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"Error fetching {url}: {e}")
        return None


def is_sports_market(market):
    """Check if a market is sports-related."""
    question = market.get("question", "").lower()

    # Sports keywords
    sports_patterns = [
        r"\bnba\b",
        r"\bnhl\b",
        r"\bnfl\b",
        r"\bmlb\b",
        r"\bbasketball\b",
        r"\bhockey\b",
        r"\bfootball\b",
        r"\bbaseball\b",
        r"\basketball_nba\b",
        r"\bicehockey_nhl\b",
        r"\bamericanfootball_nfl\b",
        r"\bbaseball_mlb\b",
        r"\bsuper bowl\b",
        r"\bfinals\b",
        r"\bplayoff\b",
        r"\bchampionship\b",
        r"\bseason\b",
        r"\bmvp\b",
    ]

    for pattern in sports_patterns:
        if re.search(pattern, question):
            return True

    # Check for specific team names
    team_patterns = [
        # NBA
        r"\b(lakers|celtics|warriors|bulls|mavericks|heat|bucks|nets|knicks|raptors|sixers|mavs|spurs|clippers)\b",
        # NFL
        r"\b(chiefs|eagles|cowboys|packers|49ers|seahawks|ravens|bills|dolphins|patriots|jets|giants)\b",
        # MLB
        r"\b(yankees|dodgers|braves|cubs|red sox|astros|mets|cardinals|blue jays|giants)\b",
        # NHL
        r"\b(bruins|penguins|rangers|jets|oilers|flames|canucks|maple leafs|avalanche|lightning)\b",
    ]

    for pattern in team_patterns:
        if re.search(pattern, question):
            return True

    return False


def find_sports_markets(limit=100):
    """Find active sports markets on Polymarket."""
    print("Fetching active markets...")

    params = {
        "active": "true",
        "closed": "false",
        "order": "volume",
        "ascending": "false",
        "limit": str(limit),
    }

    data = fetch_json(GAMMA_MARKETS_API, params)
    if not data or not isinstance(data, list):
        print("Failed to fetch markets")
        return []

    print(f"Total markets fetched: {len(data)}")

    sports_markets = [m for m in data if is_sports_market(m)]

    print(f"Sports markets found: {len(sports_markets)}")
    return sports_markets


def get_top_traders_for_market(condition_id, limit=20):
    """Get top traders for a specific market."""
    trades = fetch_json(DATA_TRADES_API, {"conditionId": condition_id, "limit": "200"})

    if not trades or not isinstance(trades, list):
        return []

    # Aggregate by wallet
    wallet_notional = {}
    wallet_trades = {}

    for trade in trades:
        wallet = trade.get("proxyWallet", "").lower()
        if not wallet or len(wallet) < 10:
            continue

        notional = float(trade.get("size", 0)) * float(trade.get("price", 0))
        if notional < 10:
            continue

        wallet_notional[wallet] = wallet_notional.get(wallet, 0) + notional
        wallet_trades[wallet] = wallet_trades.get(wallet, 0) + 1

    # Sort by volume
    sorted_wallets = sorted(
        wallet_notional.items(), key=lambda x: x[1], reverse=True
    )[:limit]

    return [
        {
            "wallet": wallet,
            "total_volume": volume,
            "trade_count": wallet_trades.get(wallet, 0),
        }
        for wallet, volume in sorted_wallets
    ]


def analyze_wallet_positions(wallet):
    """Analyze a wallet's current positions."""
    positions = fetch_json(
        POSITIONS_API,
        {
            "user": wallet,
            "sizeThreshold": "100",
            "sortBy": "CURRENT",
            "limit": "50",
        },
    )

    if not positions:
        return []

    # Filter for sports positions
    sports_positions = []
    for pos in positions:
        question = pos.get("title", "") or pos.get("question", "")
        if is_sports_market({"question": question}):
            sports_positions.append(pos)

    return sports_positions


def find_reliable_sports_bets():
    """Main function to find reliable sports bets from polymarket."""
    print("=" * 70)
    print("Polymarket Sports Whale Scanner")
    print("=" * 70)
    print()

    # Step 1: Find sports markets
    sports_markets = find_sports_markets(limit=200)

    if not sports_markets:
        print("No sports markets found. Exiting.")
        return {}

    print("\n" + "=" * 70)
    print("TOP SPORTS MARKETS BY VOLUME")
    print("=" * 70)

    # Sort by volume
    sports_markets.sort(
        key=lambda m: float(m.get("volume", 0)), reverse=True
    )

    reliable_bets = []

    for i, market in enumerate(sports_markets[:20]):
        print(f"\n{i+1}. {market.get('question')[:80]}")
        print(f"   Volume: ${float(market.get('volume', 0)):,.0f}")
        print(f"   Probability: {float(market.get('probability', 0)):.2%}")
        print(f"   Ends: {market.get('endDate', 'Unknown')[:10]}")

        # Check if this is a reliable bet
        volume = float(market.get("volume", 0))
        probability = float(market.get("probability", 0))
        liquidity = volume > 5000  # $5,000 minimum volume
        clear_bias = probability > 0.65 or probability < 0.35  # Clear directional bias

        reliability_score = 0
        reasons = []

        if liquidity:
            reliability_score += 40
            reasons.append("Strong liquidity")

        if clear_bias:
            reliability_score += 30
            reasons.append("Clear prediction bias")

        if volume > 10000:
            reliability_score += 20
            reasons.append("High volume")

        if probability > 0.75 or probability < 0.25:
            reliability_score += 10
            reasons.append("Strong conviction")

        print(f"   Reliability Score: {reliability_score}/100")
        print(f"   Reasons: {', '.join(reasons) if reasons else 'None'}")

        if reliability_score >= 60:
            # Get top traders for this market
            condition_id = market.get("conditionId")
            if condition_id:
                top_traders = get_top_traders_for_market(condition_id, limit=5)
                print(f"   Top Traders: {len(top_traders)} wallets")

                # Get whale consensus
                if top_traders:
                    bet_info = {
                        "market_id": condition_id,
                        "question": market.get("question"),
                        "probability": probability,
                        "volume": volume,
                        "reliability_score": reliability_score,
                        "reasons": reasons,
                        "top_traders": top_traders,
                        "end_date": market.get("endDate"),
                    }

                    reliable_bets.append(bet_info)

    print("\n" + "=" * 70)
    print("RELIABLE SPORTS BETS SUMMARY")
    print("=" * 70)
    print(f"Found {len(reliable_bets)} reliable sports bets (reliability >= 60)")

    # Sort by reliability score
    reliable_bets.sort(key=lambda b: b["reliability_score"], reverse=True)

    results = {
        "scan_time": datetime.now(timezone.utc).isoformat(),
        "total_sports_markets": len(sports_markets),
        "reliable_bets_count": len(reliable_bets),
        "reliable_bets": reliable_bets,
    }

    return results


if __name__ == "__main__":
    results = find_reliable_sports_bets()

    # Save results
    output_file = Path(__file__).parent / "data" / "polymarket_sports_whale_analysis.json"
    output_file.parent.mkdir(parents=True, exist_ok=True)

    with open(output_file, "w") as f:
        json.dump(results, f, indent=2, default=str)

    print(f"\nResults saved to: {output_file}")