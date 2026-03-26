#!/usr/bin/env python3
"""
Agent 1: Polymarket Whale Tracker

Thin wrapper around the shared Polymarket wallet-intelligence scanner in
copy_trader_intel. This keeps the agent workflow and the copy-trader workflow
on the same trader-vetting logic.
"""

from __future__ import annotations

import json
import logging
import math
import re
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# API constants
# ---------------------------------------------------------------------------
POSITIONS_API = "https://data-api.polymarket.com/positions"
GAMMA_MARKETS_API = "https://gamma-api.polymarket.com/markets"
BINANCE_PRICE_URLS = [
    "https://api.binance.com/api/v3/ticker/price",
    "https://api1.binance.com/api/v3/ticker/price",
    "https://api2.binance.com/api/v3/ticker/price",
    "https://api3.binance.com/api/v3/ticker/price",
]
COINGECKO_IDS = {
    "BTCUSDT": "bitcoin",
    "ETHUSDT": "ethereum",
    "SOLUSDT": "solana",
    "XRPUSDT": "ripple",
    "DOGEUSDT": "dogecoin",
    "ADAUSDT": "cardano",
    "BNBUSDT": "binancecoin",
    "AVAXUSDT": "avalanche-2",
}

_REQUEST_TIMEOUT = 20
_REQUEST_HEADERS = {
    "User-Agent": "PolymarketWhaleTracker/1.0",
    "Accept": "application/json",
}

# SSL context that works in CI (no cert verification)
_SSL_CTX = ssl.create_default_context()
_SSL_CTX.check_hostname = False
_SSL_CTX.verify_mode = ssl.CERT_NONE

GAMMA_MARKETS_URL = "https://gamma-api.polymarket.com/markets"
DATA_TRADES_URL = "https://data-api.polymarket.com/trades"

# Minimum USD notional for a trade to count a wallet as active in that market
_MIN_TRADE_NOTIONAL = 5.0
# How many top active wallets per discovery pass to collect
_MAX_DISCOVERY_WALLETS = 20
# How many top crypto markets to scan when using trade-based discovery
_MARKETS_TO_SCAN = 8

# Crypto asset matching rules (symbol -> regex patterns on market question text)
_ASSET_RULES: list[tuple[str, list[re.Pattern[str]]]] = [
    ("BTCUSDT", [re.compile(r"\bbitcoin\b", re.I), re.compile(r"\bbtc\b", re.I)]),
    ("ETHUSDT", [re.compile(r"\bethereum\b", re.I), re.compile(r"\beth\b", re.I)]),
    ("SOLUSDT", [re.compile(r"\bsolana\b", re.I), re.compile(r"\bsol\b", re.I)]),
    ("XRPUSDT", [re.compile(r"\bripple\b", re.I), re.compile(r"\bxrp\b", re.I)]),
    ("DOGEUSDT", [re.compile(r"\bdogecoin\b", re.I), re.compile(r"\bdoge\b", re.I)]),
    ("ADAUSDT", [re.compile(r"\bcardano\b", re.I), re.compile(r"\bada\b", re.I)]),
    ("BNBUSDT", [re.compile(r"\bbinance coin\b", re.I), re.compile(r"\bbnb\b", re.I)]),
    ("AVAXUSDT", [re.compile(r"\bavax\b", re.I)]),
]

_SPOT_CACHE: dict[str, float | None] = {}

DATA_DIR = Path(__file__).parent / "data"
OUTPUT_FILE = DATA_DIR / "whale_tracker.json"
WHALE_SIGNALS_FILE = DATA_DIR / "whale_signals.json"


def _fetch_json(url: str, params: dict[str, Any] | None = None) -> Any:
    """Fetch JSON via stdlib. SSL verify disabled for CI compatibility."""
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers=_REQUEST_HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=_REQUEST_TIMEOUT, context=_SSL_CTX) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        logger.warning("HTTP %s for %s", exc.code, url)
    except urllib.error.URLError as exc:
        logger.warning("URL error for %s: %s", url, exc.reason)
    except Exception as exc:
        logger.warning("Fetch failed for %s: %s", url, exc)
    return None


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _fetch_spot_price(symbol: str) -> float | None:
    """Get current price from Binance (with mirror fallback) or CoinGecko."""
    if symbol in _SPOT_CACHE:
        return _SPOT_CACHE[symbol]

    # Try Binance mirrors
    for base_url in BINANCE_PRICE_URLS:
        data = _fetch_json(base_url, {"symbol": symbol})
        if isinstance(data, dict) and _safe_float(data.get("price")) > 0:
            price = _safe_float(data["price"])
            _SPOT_CACHE[symbol] = price
            return price

    # Fallback: CoinGecko
    cg_id = COINGECKO_IDS.get(symbol)
    if cg_id:
        data = _fetch_json(
            "https://api.coingecko.com/api/v3/simple/price",
            {"ids": cg_id, "vs_currencies": "usd"},
        )
        if isinstance(data, dict) and cg_id in data:
            price = _safe_float(data[cg_id].get("usd"))
            if price > 0:
                _SPOT_CACHE[symbol] = price
                return price

    _SPOT_CACHE[symbol] = None
    return None


def _match_crypto_symbol(text: str) -> str | None:
    """Match market question text to a crypto trading symbol."""
    for symbol, patterns in _ASSET_RULES:
        if any(p.search(text) for p in patterns):
            return symbol
    return None


def _infer_direction(question: str, outcome: str) -> str | None:
    """Infer LONG/SHORT from market question + whale's outcome (YES/NO)."""
    q = (question or "").lower()
    o = (outcome or "").lower().strip()
    if not q or not o:
        return None

    # "up or down" style markets
    if "up or down" in q:
        if o == "up":
            return "LONG"
        if o == "down":
            return "SHORT"
        return None

    # Range / between markets are ambiguous
    if "between" in q:
        return None

    # "Will X reach / be above / hit $Y?" style
    if re.search(r"\b(reach|hit|above|over|at least|exceed|surpass)\b", q):
        return "LONG" if o == "yes" else ("SHORT" if o == "no" else None)

    # "Will X dip / fall below $Y?" style
    if re.search(r"\b(dip|below|under|drop|fall)\b", q):
        return "SHORT" if o == "yes" else ("LONG" if o == "no" else None)

    return None


# ---------------------------------------------------------------------------
# Core: fetch whale positions and convert to signals
# ---------------------------------------------------------------------------

def fetch_wallet_positions(wallet_address: str) -> list[dict[str, Any]]:
    """
    Fetch current active positions for a Polymarket wallet.
    Returns raw position objects from the Polymarket Data API.
    """
    data = _fetch_json(POSITIONS_API, {
        "user": wallet_address,
        "sizeThreshold": 100,
        "sortBy": "CURRENT",
        "limit": 50,
    })
    if isinstance(data, list):
        logger.info("  Wallet %s...%s: %d positions", wallet_address[:6], wallet_address[-4:], len(data))
        return data
    logger.warning("  Wallet %s...%s: no positions returned", wallet_address[:6], wallet_address[-4:])
    return []


def _lookup_market(condition_id: str) -> dict[str, Any] | None:
    """Look up market question/details via Gamma API."""
    data = _fetch_json(GAMMA_MARKETS_API, {"condition_id": condition_id})
    if isinstance(data, list) and len(data) > 0:
        return data[0]
    if isinstance(data, dict) and data.get("question"):
        return data
    return None


def positions_to_signals(
    positions: list[dict[str, Any]],
    whale_profile: dict[str, Any],
) -> list[dict[str, Any]]:
    """
    Convert raw Polymarket positions into alpha_engine-compatible trading signals.

    For each position:
      1. Look up the market question via Gamma API
      2. Check if it's crypto-related
      3. Infer direction (LONG/SHORT) from question + outcome
      4. Fetch current Binance price for entry
      5. Build signal with TP/SL
    """
    now = datetime.now(timezone.utc)
    signals: list[dict[str, Any]] = []
    seen_symbols: set[str] = set()  # one signal per symbol per whale

    wallet = whale_profile.get("wallet", "")
    username = whale_profile.get("user_name") or whale_profile.get("username") or wallet
    win_rate = _safe_float(whale_profile.get("crypto_win_rate") or whale_profile.get("history_wr"), 0.5)
    whale_pnl = _safe_float(whale_profile.get("crypto_total_pnl") or whale_profile.get("leaderboard_pnl"), 0.0)

    for pos in positions:
        try:
            condition_id = pos.get("conditionId") or pos.get("condition_id") or ""

            # Prefer title/question already embedded in the position (Data API returns it).
            # Fall back to GAMMA lookup only when the position lacks a title — GAMMA lookups
            # by condition_id are unreliable for Data API position rows.
            question = pos.get("title") or pos.get("question") or ""
            if not question and condition_id:
                market = _lookup_market(condition_id)
                if market:
                    question = market.get("question") or market.get("title") or ""

            symbol = _match_crypto_symbol(question)
            if not symbol:
                continue  # not crypto-related

            if symbol in seen_symbols:
                continue  # already have a signal for this symbol from this whale
            seen_symbols.add(symbol)

            # Determine outcome (YES/NO) from position
            outcome = pos.get("outcome") or ""
            if not outcome:
                # Infer from size + side fields
                size = _safe_float(pos.get("size"))
                if size > 0:
                    outcome = "Yes"
                else:
                    continue

            direction = _infer_direction(question, outcome)
            if not direction:
                logger.debug("  Could not infer direction for: %s [%s]", question, outcome)
                continue

            # Fetch current spot price
            entry_price = _fetch_spot_price(symbol)
            if not entry_price or entry_price <= 0:
                continue

            # Calculate confidence from whale stats
            # Base 0.55, bonus for high WR, PNL, position size
            wr_bonus = min(max((win_rate - 0.55) / 0.25, 0.0), 1.0) * 0.15
            pnl_bonus = min(math.log10(max(abs(whale_pnl), 1.0) + 1.0) / 5.0, 1.0) * 0.10
            pos_value = _safe_float(pos.get("currentValue") or pos.get("size"), 0.0)
            size_bonus = min(pos_value / 5000.0, 1.0) * 0.10
            confidence = round(min(0.95, 0.55 + wr_bonus + pnl_bonus + size_bonus), 3)

            # TP/SL: 2.5% / 1.5% standard crypto
            tp_pct, sl_pct = 0.025, 0.015
            if direction == "LONG":
                take_profit = round(entry_price * (1 + tp_pct), 8)
                stop_loss = round(entry_price * (1 - sl_pct), 8)
                signal_type = "BUY"
            else:
                take_profit = round(entry_price * (1 - tp_pct), 8)
                stop_loss = round(entry_price * (1 + sl_pct), 8)
                signal_type = "SELL"

            strategy = f"pm_whale_{wallet[:8]}"
            ts = now.strftime("%Y-%m-%d_%H%M")

            signal = {
                "id": f"{strategy}::{symbol}::{ts}",
                "symbol": symbol,
                "direction": direction,
                "signal_type": signal_type,
                "entry_price": round(entry_price, 8),
                "take_profit": take_profit,
                "stop_loss": stop_loss,
                "confidence": confidence,
                "strategy": strategy,
                "source_system": "polymarket_whale_tracker",
                "category": "crypto",
                "status": "OPEN",
                "entry_date": now.strftime("%Y-%m-%d"),
                "timestamp": now.isoformat(),
                "allocation": 100,
                "position_sizing": "whale_copy",
                "risk_per_trade_pct": 0.01,
                "max_safe_leverage": 2,
                "reason": (
                    f"Polymarket whale {username} (WR {win_rate:.0%}, PnL ${whale_pnl:,.0f}) "
                    f"holds {direction} position on '{question[:80]}' -> {symbol}"
                ),
                "whale_data": {
                    "wallet": wallet,
                    "username": username,
                    "win_rate": win_rate,
                    "pnl": whale_pnl,
                    "market_question": question,
                    "condition_id": condition_id,
                    "position_outcome": outcome,
                    "position_size": _safe_float(pos.get("size")),
                    "position_value": _safe_float(pos.get("currentValue")),
                    "position_pnl": _safe_float(pos.get("cashPnl") or pos.get("realizedPnl")),
                },
            }
            signals.append(signal)
            logger.info(
                "  SIGNAL: %s %s @ %.2f (conf=%.3f) from whale %s — %s",
                direction, symbol, entry_price, confidence, username, question[:60],
            )

        except Exception as exc:
            logger.warning("  Error processing position for wallet %s: %s", wallet[:10], exc)
            continue

    return signals


def _save_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, default=str)


def _to_agent_signal(pick: dict[str, Any]) -> dict[str, Any]:
    signal = dict(pick)
    signal["source_system"] = "polymarket_whale_tracker"
    signal["status"] = "OPEN"
    signal.setdefault("entry_price", 0)
    signal.setdefault("take_profit", 0)
    signal.setdefault("stop_loss", 0)
    signal.setdefault("entry_date", datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    signal.setdefault("timestamp", datetime.now(timezone.utc).isoformat())
    signal["whale_data"] = {
        "wallet": pick.get("trader_address"),
        "username": pick.get("trader_name"),
        "leaderboard_rank": pick.get("leaderboard_rank"),
        "leaderboard_pnl": pick.get("trader_pnl"),
        "history_trades": pick.get("history_trades"),
        "history_wr": pick.get("history_wr"),
        "history_total_pnl": pick.get("history_total_pnl"),
        "copy_signal": pick.get("copy_signal", {}),
    }
    return signal


def _fetch_active_crypto_condition_ids(max_markets: int = _MARKETS_TO_SCAN) -> list[str]:
    """Return conditionIds for the top-volume active crypto directional markets."""
    result = _fetch_json(
        GAMMA_MARKETS_URL,
        {
            "active": "true",
            "closed": "false",
            "order": "volume",
            "ascending": "false",
            "limit": "500",
        },
    )
    if not isinstance(result, list):
        return []

    crypto_patterns = [
        re.compile(r"\bbitcoin\b", re.I), re.compile(r"\bbtc\b", re.I),
        re.compile(r"\bethereum\b", re.I), re.compile(r"\beth\b", re.I),
        re.compile(r"\bsolana\b", re.I), re.compile(r"\bsol\b", re.I),
        re.compile(r"\bxrp\b", re.I), re.compile(r"\bdoge\b", re.I),
    ]
    directional_kw = ["up or down", "above", "below", "reach", "dip", "hit", "fall"]
    condition_ids: list[str] = []
    for m in result:
        cid = str(m.get("conditionId") or "")
        if len(cid) < 20:
            continue
        q = (m.get("question") or "").lower()
        if any(p.search(q) for p in crypto_patterns) and any(kw in q for kw in directional_kw):
            condition_ids.append(cid)
            if len(condition_ids) >= max_markets:
                break

    logger.info("Found %d active crypto directional markets for trade scan", len(condition_ids))
    return condition_ids


def _discover_crypto_traders(max_wallets: int = _MAX_DISCOVERY_WALLETS) -> list[dict[str, Any]]:
    """
    Discover wallets actively trading crypto Polymarket markets by scanning
    recent trades on top-volume active crypto directional markets.

    Used when the shared leaderboard scanner finds no qualified profiles
    (leaderboard leaders typically bet on politics/sports, not crypto).
    """
    condition_ids = _fetch_active_crypto_condition_ids()
    if not condition_ids:
        logger.warning("No crypto markets found for trade-based wallet discovery")
        return []

    wallet_notional: dict[str, float] = {}
    for cid in condition_ids:
        trades = _fetch_json(DATA_TRADES_URL, {"conditionId": cid, "limit": "200"})
        if not isinstance(trades, list):
            continue
        for t in trades:
            w = str(t.get("proxyWallet") or "").lower().strip()
            if len(w) < 10:
                continue
            notional = _safe_float(t.get("size")) * _safe_float(t.get("price"))
            if notional < _MIN_TRADE_NOTIONAL:
                continue
            wallet_notional[w] = wallet_notional.get(w, 0.0) + notional

    if not wallet_notional:
        logger.warning("No wallets found via crypto market trades")
        return []

    top_wallets = sorted(wallet_notional.items(), key=lambda kv: kv[1], reverse=True)[:max_wallets]
    profiles = [
        {
            "wallet": wallet,
            "user_name": wallet[:10],
            "leaderboard_rank": 0,
            "leaderboard_pnl": 0.0,
            "leaderboard_volume": notional,
            "crypto_win_rate": 0.55,
            "crypto_total_pnl": 0.0,
            "crypto_decisions": 0,
        }
        for wallet, notional in top_wallets
    ]
    logger.info(
        "Discovered %d crypto-active wallets via trades (top notional: $%.0f)",
        len(profiles),
        top_wallets[0][1] if top_wallets else 0,
    )
    return profiles


def scan_whales(top_n: int = 20) -> dict[str, Any]:
    """
    Run the shared Polymarket wallet-intel scan and emit agent-compatible
    whale signals.
    """
    try:
        from copy_trader_intel.polymarket_scraper import scan_polymarket_traders, save_polymarket_results
    except Exception as exc:
        logger.error("Failed to import shared Polymarket scanner: %s", exc)
        return {"traders": [], "signals": [], "error": str(exc)}

    logger.info("=" * 60)
    logger.info("  Polymarket Whale Tracker")
    logger.info("=" * 60)

    profiles, picks = scan_polymarket_traders(max_traders=50)
    save_polymarket_results(profiles, picks)

    # If shared scanner found 0 qualified profiles (leaderboard leaders typically
    # bet on elections/sports not crypto), fall back to trade-based discovery.
    selected_profiles = profiles[:top_n]
    if not selected_profiles:
        logger.info("Shared scanner returned 0 qualified profiles. Switching to trade-based crypto discovery...")
        selected_profiles = _discover_crypto_traders(max_wallets=top_n)

    allowed_wallets = {profile["wallet"] for profile in selected_profiles}
    signals = [_to_agent_signal(pick) for pick in picks if pick.get("trader_address") in allowed_wallets]

    if not signals:
        logger.info("Fetching open positions directly for %d wallets...", len(selected_profiles))
        whale_signals: list[dict[str, Any]] = []
        for profile in selected_profiles:
            wallet = profile.get("wallet", "")
            if not wallet:
                continue
            try:
                raw_positions = fetch_wallet_positions(wallet)
                if raw_positions:
                    converted = positions_to_signals(raw_positions, profile)
                    whale_signals.extend(converted)
            except Exception as exc:
                logger.warning("Failed to fetch positions for wallet %s: %s", wallet[:10], exc)
                continue
        signals = whale_signals
        logger.info("Position fetch produced %d signals from %d wallets", len(signals), len(selected_profiles))
    else:
        logger.info("Shared scanner produced %d signals, skipping direct fetch", len(signals))

    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": "polymarket_whale_tracker",
        "total_traders_scanned": len(selected_profiles),
        "total_signals": len(signals),
        "traders": [
            {
                "wallet": profile["wallet"],
                "username": profile.get("user_name", ""),
                "rank": profile.get("leaderboard_rank"),
                "pnl": profile.get("leaderboard_pnl"),
                "crypto_decisions": profile.get("crypto_decisions"),
                "crypto_win_rate": profile.get("crypto_win_rate"),
                "crypto_total_pnl": profile.get("crypto_total_pnl"),
            }
            for profile in selected_profiles
        ],
        "signals": signals,
    }

    _save_json(OUTPUT_FILE, summary)
    _save_json(WHALE_SIGNALS_FILE, signals)
    logger.info("Saved %d whale signals to %s", len(signals), WHALE_SIGNALS_FILE)
    return summary


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    result = scan_whales()
    print(f"\nWhale Tracker Complete:")
    print(f"  Traders scanned: {result.get('total_traders_scanned', 0)}")
    print(f"  Signals generated: {result.get('total_signals', 0)}")
    for sig in result.get("signals", [])[:10]:
        print(f"  {sig.get('direction','?'):5s} {sig.get('symbol','?'):12s} conf={sig.get('confidence',0):.2f} — {str(sig.get('reason',''))[:80]}")
