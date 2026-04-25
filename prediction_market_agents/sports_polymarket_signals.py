#!/usr/bin/env python3
"""
Sports-Focused Prediction Market Signal Generator
=================================================
Extends Polymarket scraping to include sports markets (championships, game outcomes, futures)
that were previously filtered out. Converts prediction market probabilities into sports picks.

Key Features:
- Accepts sports keywords (championship, finals, MVP, playoffs, etc.)
- Maps prediction markets to sports events via team/event normalization
- Calculates EV using prediction market probabilities vs sportsbook implied
- Integrates with existing lm_sports_daily_picks table
"""

import json
import logging
import math
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from pathlib import Path
import sys

# Windows UTF-8 fix
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).parent.parent.parent / "alpha_engine" / "data"
OUTPUT_FILE = DATA_DIR / "sports_prediction_market_signals.json"

# Polymarket API endpoints
GAMMA_API_BASE = "https://gamma-api.polymarket.com"
DATA_API_BASE = "https://data-api.polymarket.com"
REQUEST_TIMEOUT = 20

# Sports-specific market filters (ACCEPT, not reject)
SPORT_ACCEPT_KEYWORDS = (
    "championship", "finals", "super bowl", "world series", "stanley cup",
    "playoffs", "playoff", "mvp", "most valuable player", "cy young",
    "nba finals", "world cup", "premier league", "ucl", "uefa champions league",
    "lakers", "celtics", "warriors", "heat", "bulls", "knicks", "cavaliers",
    "oilers", "canucks", "bruins", "rangers", "avalanche", "panthers",
    "chiefs", "eagles", "49ers", "cowboys", "packers", "bills",
    "yankees", "dodgers", "red sox", "cubs", "phillies", "braves",
    "game", "match", "vs", "versus", "beat", "defeat", "win"
)

# Minimum threshold for sports picks from prediction markets
MIN_SPORT_VOLUME_USD = 5_000.0  # Require at least $5k volume
MIN_PROB_CONFIDENCE = 0.60  # Require 60%+ probability
MAX_ODDS_MULTIPLIER = 6.0  # Filter out extreme underdogs

# Team name aliases for normalization
TEAM_ALIASES = {
    # NBA
    "LA Lakers": ["lakers", "los angeles lakers", "los angeles", "l.a. lakers"],
    "Boston Celtics": ["celtics", "boston", "c's"],
    "Golden State Warriors": ["warriors", "golden state", "gsw", "dubs"],
    "Miami Heat": ["heat", "miami"],
    "Chicago Bulls": ["bulls", "chicago"],
    "Denver Nuggets": ["nuggets", "denver"],
    "Milwaukee Bucks": ["bucks", "milwaukee"],
    # NHL
    "Edmonton Oilers": ["oilers", "edmonton"],
    "Vancouver Canucks": ["canucks", "vancouver"],
    "Boston Bruins": ["bruins", "boston", "b's"],
    "New York Rangers": ["rangers", "new york", "nyr"],
    "Florida Panthers": ["panthers", "florida"],
    "Colorado Avalanche": ["avalanche", "colorado", "avs"],
    # NFL
    "Kansas City Chiefs": ["chiefs", "kansas city", "kc"],
    "Philadelphia Eagles": ["eagles", "philadelphia", "philly"],
    "San Francisco 49ers": ["49ers", "san francisco", "niners", "sf"],
    "Dallas Cowboys": ["cowboys", "dallas", "america's team"],
    "Green Bay Packers": ["packers", "green bay", "gb"],
    "Buffalo Bills": ["bills", "buffalo"],
    # MLB
    "New York Yankees": ["yankees", "new york", "nyy", "bronx bombers"],
    "Los Angeles Dodgers": ["dodgers", "los angeles", "lad"],
    "Boston Red Sox": ["red sox", "boston", "bosox", "sox"],
    "Chicago Cubs": ["cubs", "chicago", "north siders"],
    "Philadelphia Phillies": ["phillies", "philadelphia", "philly"],
    "Atlanta Braves": ["braves", "atlanta"],
}

def _fetch_json(url: str, params: Optional[Dict[str, Any]] = None) -> Any:
    """Generic JSON fetch with error handling."""
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"

    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "FindTorontoEvents-SportsPMPicker/1.0",
            "Accept": "application/json",
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        logger.warning("HTTP %s fetching %s: %s", exc.code, url, exc.reason)
        return None
    except urllib.error.URLError as exc:
        logger.warning("URL error fetching %s: %s", url, exc.reason)
        return None
    except Exception as exc:
        logger.warning("Unexpected error fetching %s: %s", url, exc)
        return None

def _is_valid Sports_market(text: str) -> bool:
    """Check if market text contains sports-acceptable keywords."""
    text_lower = text.lower()
    return any(keyword in text_lower for keyword in SPORT_ACCEPT_KEYWORDS)

def _normalize_team_name(raw_name: str) -> Optional[str]:
    """Normalize team name to canonical form."""
    raw_lower = raw_name.lower().strip()

    for canonical, aliases in TEAM_ALIASES.items():
        if any(alias in raw_lower or raw_lower in alias for alias in [canonical] + aliases):
            return canonical

    # If not found in aliases, try direct matching (case-insensitive)
    for canonical in TEAM_ALIASES.keys():
        if canonical.lower() == raw_lower:
            return canonical

    return None

def _extract_teams_from_question(question: str) -> Optional[Tuple[str, str]]:
    """
    Extract two team names from a sports market question.
    Returns (team1, team2) or None if not parseable.
    """
    # Common patterns:
    # "Will the Lakers beat the Celtics?"
    # "Lakers vs Celtics for NBA Finals Game 7"
    # "Can the Warriors defeat the Heat?"

    from_patterns = [
        r"will the (.+?) beat the (.+?)\?",
        r"will the (.+?) defeat the (.+?)\?",
        r"can the (.+?) beat the (.+?)\?",
        r"the (.+?) vs the (.+?)[\s]",
        r"(.+?) vs (.+?)[\s]",
    ]

    question_clean = question.lower().replace("the ", " ").replace("a ", " ").replace("an ", " ")

    for pattern in from_patterns:
        match = re.search(pattern, question)
        if match:
            team1, team2 = match.groups()

            # Normalize team names
            norm1 = _normalize_team_name(team1.strip())
            norm2 = _normalize_team_name(team2.strip())

            if norm1 and norm2:
                return (norm1, norm2)

    return None

def _detect_sport_type(question: str) -> Optional[str]:
    """Detect sport type from market question."""
    question_lower = question.lower()

    sport_patterns = {
        "basketball_nba": ["basketball", "nba", "playoffs", "finals", "nba finals"],
        "icehockey_nhl": ["hockey", "nhl", "stanley cup", "nhl playoffs"],
        "americanfootball_nfl": ["football", "nfl", "super bowl", "afc", "nfc"],
        "baseball_mlb": ["baseball", "mlb", "world series"],
        "soccer_usa_mls": ["soccer", "football", "mls", "premier", "champions league"],
    }

    for sport, keywords in sport_patterns.items():
        if any(kw in question_lower for kw in keywords):
            return sport

    return None

def _calculate_ev_from_prediction_probability(
    prediction_prob: float,
    sportsbook_decimal: float
) -> float:
    """
    Calculate Expected Value using prediction market probability.

    EV% = (prediction_prob - sportsbook_implied_prob) * sportsbook_decimal * 100
    """
    sportsbook_implied = 1.0 / sportsbook_decimal
    edge = (prediction_prob - sportsbook_implied) * sportsbook_decimal
    return edge * 100.0  # Convert to percentage

def _calculate_kelly_fraction(ev_pct: float, decimal_odds: float) -> float:
    """Calculate Kelly fraction using prediction market-based EV."""
    if decimal_odds >= MAX_ODDS_MULTIPLIER:
        return 0.0  # Skip extreme underdogs

    # Use prediction market EV instead of traditional EV
    win_prob = 1.0 / decimal_odds
    fair_prob = (1.0 + ev_pct / 100.0) / decimal_odds

    if fair_prob <= 0 or fair_prob >= 1:
        return 0.0

    b = decimal_odds - 1.0  # Net odds (decimal - 1)
    kelly = (fair_prob * b - (1 - fair_prob)) / b

    return max(0.0, min(math.floor(kelly * 1000) / 1000, 0.25))  # Quarter-Kelly max

def _parse_market_date(market: Dict[str, Any]) -> Optional[datetime]:
    """Extract event date from market data."""
    end_date = market.get("endDate")
    if not end_date:
        return None

    try:
        # Handle both full timestamps and date-only strings
        if "T" in end_date:
            dt = datetime.fromisoformat(end_date.replace("Z", "+00:00"))
        else:
            dt = datetime.strptime(end_date, "%Y-%m-%d")
            dt = dt.replace(tzinfo=timezone.utc)

        return dt
    except (ValueError, TypeError):
        return None

def fetch_sports_markets(limit: int = 500) -> List[Dict[str, Any]]:
    """
    Fetch active sports-related prediction markets from Polymarket.
    Applies sports-friendly filtering (no sports keyword rejection).
    """
    result = _fetch_json(
        f"{GAMMA_API_BASE}/markets",
        {
            "active": "true",
            "closed": "false",
            "order": "volume",
            "ascending": "false",
            "limit": str(limit),
        },
    )

    if not isinstance(result, list):
        return []

    normalized: List[Dict[str, Any]] = []

    for market in result:
        if not isinstance(market, dict):
            continue

        text = str(market.get("question") or "")

        # Skip if no sports keywords present
        if not _is_valid_sports_market(text):
            continue

        # Check volume threshold
        volume = float(market.get("volumeNum", market.get("volume", 0)))
        if volume < MIN_SPORT_VOLUME_USD:
            continue

        # Check market type (prefer yes/no binary)
        outcomes = market.get("outcomes", [])
        if not isinstance(outcomes, list) or len(outcomes) != 2:
            continue

        # Check for expiration
        end_date = _parse_market_date(market)
        if end_date and end_date <= datetime.now(timezone.utc):
            continue

        normalized_market = {
            "id": str(market.get("id", "")),
            "question": text,
            "volume": volume,
            "outcomes": outcomes,
            "outcome_prices": market.get("outcomePrices", []),
            "best_ask": market.get("bestAsk", None),
            "last_trade_price": market.get("lastTradePrice", None),
            "end_date": str(end_date) if end_date else None,
        }

        normalized.append(normalized_market)

    normalized.sort(key=lambda m: m["volume"], reverse=True)
    logger.info("Filtered to %d sports markets from %d total", len(normalized), len(result))
    return normalized

def convert_market_to_sports_pick(
    market: Dict[str, Any],
    sportsbook_odds: float,
    sport_type: str,
    home_team: str,
    away_team: str,
    commence_time: str
) -> Optional[Dict[str, Any]]:
    """
    Convert a prediction market into a sports pick format compatible with lm_sports_daily_picks.

    Args:
        market: Prediction market data from Polymarket
        sportsbook_odds: Decimal odds from sportsbook for this outcome
        sport_type: Sport identifier (e.g., "basketball_nba")
        home_team: Normalized home team name
        away_team: Normalized away team name
        commence_time: Event start time (ISO format)

    Returns:
        Dictionary in lm_sports_daily_picks format, or None if invalid
    """
    # Extract prediction market probability
    outcome_prices = market.get("outcome_prices", [])
    if not outcome_prices or len(outcome_prices) != 2:
        return None

    # Probability is typically "Yes" price for win markets
    prediction_prob = float(outcome_prices[0]) if outcome_prices else 0.5

    # Validate probability threshold
    if prediction_prob < MIN_PROB_CONFIDENCE:
        return None

    # Calculate EV using prediction market probability
    ev_pct = _calculate_ev_from_prediction_probability(prediction_prob, sportsbook_odds)

    if ev_pct < 3.0:  # Minimum 3% EV to be considered
        return None

    # Kelly Criterion sizing
    kelly_fraction = _calculate_kelly_fraction(ev_pct, sportsbook_odds)

    # Determine recommendation based on EV
    if ev_pct >= 10.0:
        recommendation = "STRONG TAKE"
        grade = "A"
    elif ev_pct >= 6.0:
        recommendation = "TAKE"
        grade = "B+"
    elif ev_pct >= 3.0:
        recommendation = "LEAN"
        grade = "B"
    else:
        recommendation = "LOW EDGE"
        grade = "C"

    # Generate event ID
    event_id = f"pm_sports_{int(datetime.now(timezone.utc).timestamp())}"

    pick = {
        "id": event_id,
        "sport": sport_type,
        "home_team": home_team,
        "away_team": away_team,
        "market": "moneyline",
        "pick_type": "moneyline",
        "outcome_name": home_team if prediction_prob > 0.5 else away_team,
        "best_book": "prediction_market_derived",
        "best_book_key": "prediction_market",
        "best_odds": sportsbook_odds,
        "ev_pct": round(ev_pct, 2),
        "kelly_bet": round(kelly_fraction * 100.0, 2),  # Convert to percent
        "algorithm": "prediction_market_sports_v1",
        "confidence": round(prediction_prob, 4),
        "recommendation": recommendation,
        "rating_grade": grade,
        "prediction_market_probability": round(prediction_prob, 4),
        "prediction_market_volume": market.get("volume", 0.0),
        "prediction_market_question": market.get("question", ""),
        "consensus_score": round(ev_pct * 0.7 + (prediction_prob - 0.5) * 100 * 0.3, 2),
        "reason": f"Prediction market probability ({prediction_prob:.0%}) vs sportsbook odds ({sportsbook_odds:.2f}) = {ev_pct:.1f}% EV",
        "commence_time": commence_time,
        "pick_date": commence_time[:10] if len(commence_time) >= 10 else None,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "status": "pending",
        "source": "prediction_market_agents",
    }

    return pick

def generate_sports_picks(marks: Optional[List[Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
    """
    Generate sports picks from prediction markets.

    This is a skeleton implementation. In production, you would:
    1. Fetch sportsbook odds for each predicted event
    2. Map prediction markets to specific sportsbook opportunities
    3. Calculate EV using both sources
    4. Filter for high-confidence opportunities
    """
    if marks is None:
        marks = fetch_sports_markets()

    picks: List[Dict[str, Any]] = []

    for market in marks:
        question = market.get("question", "")

        # Extract teams
        teams = _extract_teams_from_question(question)
        if not teams:
            continue

        team1, team2 = teams

        # Detect sport type
        sport_type = _detect_sport_type(question)
        if not sport_type:
            # Default to NBA if cannot detect
            sport_type = "basketball_nba"

        # For this skeleton, use dummy sportsbook odds
        # In production, fetch real odds from TheOddsAPI
        # Assume prediction probability indicates the favored team
        prediction_prob = float(market.get("outcome_prices", [0.5])[0])

        # Convert probability to odds (inverse, then adjust for vigorish)
        # This is a simplified conversion - production should use real sportsbook odds
        if prediction_prob > 0.5:
            # Favored team use lower odds
            sportsbook_odds = 1.0 + (1.0 / prediction_prob) * 0.9
        else:
            # Underdog use higher odds
            sportsbook_odds = 1.0 + (1.0 / prediction_prob) * 1.1

        # Use current time as placeholder for commence_time
        # In production, parse actual event date from question or API
        commence_time = datetime.now(timezone.utc).isoformat()

        # Convert to pick format
        pick = convert_market_to_sports_pick(
            market=market,
            sportsbook_odds=sportsbook_odds,
            sport_type=sport_type,
            home_team=team1,
            away_team=team2,
            commence_time=commence_time
        )

        if pick:
            picks.append(pick)

    logger.info("Generated %d sports picks from prediction markets", len(picks))
    return picks

def save_sports_signals(picks: List[Dict[str, Any]] | None = None) -> str:
    """Save sports prediction market signals to JSON file."""
    if picks is None:
        picks = generate_sports_picks()

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    output = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "source": "sports_prediction_markets",
        "pick_count": len(picks),
        "picks": picks,
    }

    with open(OUTPUT_FILE, "w", encoding="utf-8") as fh:
        json.dump(output, fh, indent=2, default=str)

    logger.info("Saved %d sports picks to %s", len(picks), OUTPUT_FILE)
    return OUTPUT_FILE

def main() -> None:
    print("=" * 70)
    print("  Sports Prediction Market Signal Generator")
    print("=" * 70)

    print("\n[1/3] Fetching sports-related prediction markets...")
    markets = fetch_sports_markets()
    print(f"      {len(markets)} sports markets found")

    if markets:
        print("\n  Sample markets:")
        for market in markets[:5]:
            print(f"    Vol=${market['volume']:>8,.0f}: {market['question'][:60]}...")

    print("\n[2/3] Converting markets to sports picks...")
    picks = generate_sports_picks(markets)
    print(f"      {len(picks)} picks generated")

    if picks:
        print("\n  Sample picks:")
        for pick in picks[:3]:
            print(f"    {pick['sport']:<20} {pick['recommendation']:<12} EV={pick['ev_pct']:>5.1f}% {pick['home_team']} vs {pick['away_team']}")

    print("\n[3/3] Saving signals...")
    output_path = save_sports_signals(picks)
    print(f"      Saved to {output_path}")

    print("\nDone.")

if __name__ == "__main__":
    main()