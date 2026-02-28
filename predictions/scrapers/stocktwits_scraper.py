"""StockTwits scraper - extracts crypto predictions and sentiment.

Uses CrawlerEngine for reliable fetching with anti-bot protection.
"""
import asyncio
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from db import get_db

try:
    from crawler_engine import CrawlerEngine
    HAS_CRAWLER = True
except ImportError:
    HAS_CRAWLER = False
    print("Warning: crawler_engine not available, using basic requests")

import requests

# StockTwits API
STOCKTWITS_API = "https://api.stocktwits.com/api/2"
CRYPTO_SYMBOLS = [
    "BTC", "ETH", "SOL", "BNB", "DOGE", "LINK", "AVAX",
    "XRP", "ADA", "DOT", "SUI", "MATIC", "ARB", "OP",
    "SHIB", "PEPE", "UNI", "AAVE", "COMP", "MKR"
]

SYMBOL_MAP = {
    "BTC": "BTCUSDT", "ETH": "ETHUSDT", "SOL": "SOLUSDT",
    "BNB": "BNBUSDT", "DOGE": "DOGEUSDT", "LINK": "LINKUSDT",
    "AVAX": "AVAXUSDT", "XRP": "XRPUSDT", "ADA": "ADAUSDT",
    "DOT": "DOTUSDT", "SUI": "SUIUSDT", "MATIC": "MATICUSDT",
    "ARB": "ARBUSDT", "OP": "OPUSDT", "SHIB": "SHIBUSDT",
    "PEPE": "PEPEUSDT", "UNI": "UNIUSDT", "AAVE": "AAVEUSDT",
    "COMP": "COMPUSDT", "MKR": "MKRUSDT",
}

# Regex patterns
DIRECTION_RE = re.compile(r'\b(long|short|bullish|bearish|buy|sell)\b', re.I)
ENTRY_RE = re.compile(r'(?:entry|buy)\s*[:@=]?\s*\$?([\d,]+\.?\d*)', re.I)
TP_RE = re.compile(r'(?:tp|target|take profit)\s*[:@=]?\s*\$?([\d,]+\.?\d*)', re.I)
SL_RE = re.compile(r'(?:sl|stop loss)\s*[:@=]?\s*\$?([\d,]+\.?\d*)', re.I)
PRICE_RE = re.compile(r'\$?([\d,]+\.?\d*)\s*[kK]?', re.I)


async def fetch_stocktwits_data(symbol: str) -> tuple[list[dict], str]:
    """Fetch StockTwits data using CrawlerEngine or fallback."""
    url = f"{STOCKTWITS_API}/streams/symbol/{symbol}.json"
    
    if HAS_CRAWLER:
        engine = CrawlerEngine(delay=1.0, timeout=20)
        html, method = await engine.fetch(url, use_js=False)  # API doesn't need JS
        
        if html:
            try:
                import json
                data = json.loads(html)
                return data.get("messages", []), method
            except:
                return [], method
        return [], "failed"
    else:
        # Fallback to requests
        try:
            resp = requests.get(url, timeout=20, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            })
            if resp.status_code == 200:
                return resp.json().get("messages", []), "requests"
        except Exception as e:
            print(f"  Requests error: {e}")
        return [], "failed"


def extract_sentiment(message: dict, symbol: str) -> dict | None:
    """Extract prediction from a StockTwits message."""
    body = message.get("body", "")
    if not body or len(body) < 20:
        return None
    
    text = body.lower()
    
    # Get direction from explicit mention or sentiment
    direction = None
    entities = message.get("entities", {})
    sentiment = entities.get("sentiment", {})
    
    if sentiment:
        basic = sentiment.get("basic")
        if basic == "Bullish":
            direction = "LONG"
        elif basic == "Bearish":
            direction = "SHORT"
    
    if not direction:
        if any(w in text for w in ["long", "buy", "bullish", "pump", "moon"]):
            direction = "LONG"
        elif any(w in text for w in ["short", "sell", "bearish", "dump", "crash"]):
            direction = "SHORT"
    
    if not direction:
        return None
    
    # Extract price levels
    entry_m = ENTRY_RE.search(text)
    tp_m = TP_RE.search(text)
    sl_m = SL_RE.search(text)
    
    entry = float(entry_m.group(1).replace(",", "")) if entry_m else None
    tp = float(tp_m.group(1).replace(",", "")) if tp_m else None
    sl = float(sl_m.group(1).replace(",", "")) if sl_m else None
    
    # Try to extract any price mentions as target
    if not (entry or tp or sl):
        prices = []
        for m in PRICE_RE.finditer(text):
            try:
                val = float(m.group(1).replace(",", ""))
                if "k" in text.lower() and val < 1000:
                    val *= 1000
                if val > 100:
                    prices.append(val)
            except:
                pass
        if prices:
            tp = prices[0]
    
    user = message.get("user", {})
    username = user.get("username", "unknown")
    message_id = message.get("id", 0)
    
    return {
        "predictor_id": f"stocktwits:{username}",
        "platform": "stocktwits",
        "display_name": f"@{username}",
        "symbol": SYMBOL_MAP.get(symbol, f"{symbol}USDT"),
        "direction": direction,
        "entry_price": entry,
        "take_profit": tp,
        "stop_loss": sl,
        "sentiment_score": 0.5 if direction == "LONG" else -0.5,
        "source_url": f"https://stocktwits.com/message/{message_id}",
        "source_text": body[:500],
        "scraped_at": datetime.now(timezone.utc).isoformat(),
        "is_known_analyst": 0,
        "analyst_category": "stocktwits",
    }


async def scrape_stocktwits_async() -> int:
    """Scrape StockTwits using CrawlerEngine."""
    print("=" * 60)
    print("StockTwits Scraper (with CrawlerEngine)")
    print("=" * 60)
    
    conn = get_db()
    total = 0
    
    for symbol in CRYPTO_SYMBOLS[:10]:  # Top 10 symbols
        print(f"\nScraping ${symbol} stream...")
        
        messages, method = await fetch_stocktwits_data(symbol)
        print(f"  [OK] Got {len(messages)} messages via {method}")
        
        extracted = 0
        for msg in messages[:30]:  # Process last 30
            try:
                pred = extract_sentiment(msg, symbol)
                if pred:
                    existing = conn.execute(
                        "SELECT id FROM predictions WHERE source_url = ?",
                        (pred["source_url"],)
                    ).fetchone()
                    
                    if not existing:
                        conn.execute("""
                            INSERT INTO predictions
                            (predictor_id, platform, symbol, direction, entry_price, take_profit,
                             stop_loss, sentiment_score, source_url, source_text, scraped_at,
                             status, is_known_analyst, analyst_category)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE', ?, ?)
                        """, (
                            pred["predictor_id"], pred["platform"], pred["symbol"],
                            pred["direction"], pred["entry_price"], pred["take_profit"],
                            pred["stop_loss"], pred["sentiment_score"], pred["source_url"],
                            pred["source_text"], pred["scraped_at"],
                            pred["is_known_analyst"], pred["analyst_category"]
                        ))
                        conn.commit()
                        total += 1
                        extracted += 1
                        print(f"    + {pred['symbol']} {pred['direction']} by {pred['display_name']}")
                        
            except Exception as e:
                print(f"    Error: {e}")
        
        print(f"  Extracted {extracted} predictions")
        await asyncio.sleep(1)  # Rate limit
    
    # Log scrape
    conn.execute("""
        INSERT INTO scrape_log (platform, scraped_at, posts_found, predictions_extracted, errors)
        VALUES ('stocktwits', ?, ?, ?, ?)
    """, (
        datetime.now(timezone.utc).isoformat(),
        0,
        total,
        None
    ))
    conn.commit()
    conn.close()
    
    print(f"\n{'=' * 60}")
    print(f"StockTwits total: {total} predictions")
    print(f"{'=' * 60}")
    return total


def scrape_stocktwits() -> int:
    """Synchronous wrapper."""
    return asyncio.run(scrape_stocktwits_async())


if __name__ == "__main__":
    scrape_stocktwits()
