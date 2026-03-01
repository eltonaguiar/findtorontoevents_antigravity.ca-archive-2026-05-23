"""StockTwits scraper - extracts crypto predictions and sentiment.

Uses cloudscraper to bypass Cloudflare protection.
"""
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    import cloudscraper
    HAS_CLOUDSCRAPER = True
except ImportError:
    HAS_CLOUDSCRAPER = False

from db import get_db

# StockTwits API
STOCKTWITS_API = "https://api.stocktwits.com/api/2"

# StockTwits uses .X suffix for many crypto symbols
STOCKTWITS_SYMBOLS = {
    "BTC": "BTC.X",
    "ETH": "ETH.X", 
    "SOL": "SOL",
    "BNB": "BNB.X",
    "DOGE": "DOGE.X",
    "LINK": "LINK",
    "AVAX": "AVAX.X",
    "XRP": "XRP",
    "ADA": "ADA.X",
    "DOT": "DOT.X",
    "SUI": "SUI",
    "MATIC": "MATIC.X",
    "ARB": "ARB",
    "OP": "OP.X",
    "SHIB": "SHIB.X",
    "PEPE": "PEPE.X",
    "UNI": "UNI",
    "AAVE": "AAVE",
    "COMP": "COMP",
    "MKR": "MKR",
}

# Map to our internal symbol format
SYMBOL_MAP = {
    "BTC": "BTCUSDT", "ETH": "ETHUSDT", "SOL": "SOLUSDT",
    "BNB": "BNBUSDT", "DOGE": "DOGEUSDT", "LINK": "LINKUSDT",
    "AVAX": "AVAXUSDT", "XRP": "XRPUSDT", "ADA": "ADAUSDT",
    "DOT": "DOTUSDT", "SUI": "SUIUSDT", "MATIC": "MATICUSDT",
    "ARB": "ARBUSDT", "OP": "OPUSDT", "SHIB": "SHIBUSDT",
    "PEPE": "PEPEUSDT", "UNI": "UNIUSDT", "AAVE": "AAVEUSDT",
    "COMP": "COMPUSDT", "MKR": "MKRUSDT",
}

# Regex patterns for extracting trading signals
ENTRY_RE = re.compile(r'(?:entry|buy|long)\s*[:@=\s]+\$?([\d,]+\.?\d*)', re.I)
TP_RE = re.compile(r'(?:tp|target|take.?profit)\s*[:@=\s]+\$?([\d,]+\.?\d*)', re.I)
SL_RE = re.compile(r'(?:sl|stop.?loss)\s*[:@=\s]+\$?([\d,]+\.?\d*)', re.I)

# Sentiment keywords
BULLISH_WORDS = ['long', 'buy', 'bullish', 'pump', 'moon', 'accumulate', 'hodl', 'hold']
BEARISH_WORDS = ['short', 'sell', 'bearish', 'dump', 'crash', 'panic', 'exit']


def fetch_stocktwits_data(st_symbol: str) -> tuple[list[dict], str]:
    """Fetch StockTwits messages using cloudscraper."""
    if not HAS_CLOUDSCRAPER:
        print("  Error: cloudscraper not installed. Run: pip install cloudscraper")
        return [], "cloudscraper_not_available"
    
    url = f"{STOCKTWITS_API}/streams/symbol/{st_symbol}.json"
    
    try:
        scraper = cloudscraper.create_scraper()
        resp = scraper.get(url, timeout=20)
        
        if resp.status_code == 200:
            data = resp.json()
            messages = data.get("messages", [])
            return messages, "cloudscraper"
        else:
            return [], f"http_{resp.status_code}"
            
    except Exception as e:
        return [], f"error: {e}"


def extract_sentiment(message: dict, symbol: str) -> dict | None:
    """Extract prediction from a StockTwits message."""
    body = message.get("body", "")
    if not body or len(body) < 10:
        return None
    
    text_lower = body.lower()
    
    # Get sentiment from entities
    direction = None
    entities = message.get("entities") or {}
    sentiment = entities.get("sentiment") or {}
    basic_sentiment = sentiment.get("basic")
    
    if basic_sentiment == "Bullish":
        direction = "LONG"
    elif basic_sentiment == "Bearish":
        direction = "SHORT"
    
    # Fallback to keyword analysis
    if not direction:
        has_bullish = any(word in text_lower for word in BULLISH_WORDS)
        has_bearish = any(word in text_lower for word in BEARISH_WORDS)
        
        if has_bullish and not has_bearish:
            direction = "LONG"
        elif has_bearish and not has_bullish:
            direction = "SHORT"
    
    if not direction:
        return None
    
    # Extract price levels
    entry_m = ENTRY_RE.search(body)
    tp_m = TP_RE.search(body)
    sl_m = SL_RE.search(body)
    
    entry = float(entry_m.group(1).replace(",", "")) if entry_m else None
    tp = float(tp_m.group(1).replace(",", "")) if tp_m else None
    sl = float(sl_m.group(1).replace(",", "")) if sl_m else None
    
    # Calculate sentiment score
    sentiment_score = 0.6 if direction == "LONG" else -0.6
    if basic_sentiment:
        sentiment_score = 0.8 if direction == "LONG" else -0.8
    
    # Get user info
    user = message.get("user") or {}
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
        "sentiment_score": sentiment_score,
        "source_url": f"https://stocktwits.com/message/{message_id}",
        "source_text": body[:500],
        "scraped_at": datetime.now(timezone.utc).isoformat(),
        "is_known_analyst": 0,
        "analyst_category": "stocktwits_community",
    }


def scrape_stocktwits() -> int:
    """Scrape StockTwits for crypto predictions."""
    print("=" * 60)
    print("StockTwits Scraper (cloudscraper)")
    print("=" * 60)
    
    if not HAS_CLOUDSCRAPER:
        print("\nERROR: cloudscraper is not installed.")
        print("Install it with: pip install cloudscraper")
        return 0
    
    conn = get_db()
    total = 0
    total_messages = 0
    errors = []
    
    # Scrape top symbols
    symbols_to_scrape = list(STOCKTWITS_SYMBOLS.keys())[:10]
    
    for symbol in symbols_to_scrape:
        st_symbol = STOCKTWITS_SYMBOLS.get(symbol, symbol)
        print(f"\nScraping ${symbol} (StockTwits: ${st_symbol})...")
        
        messages, method = fetch_stocktwits_data(st_symbol)
        total_messages += len(messages)
        
        if not messages and not method.startswith("cloudscraper"):
            errors.append(f"{symbol}: {method}")
            print(f"  Failed: {method}")
            continue
            
        print(f"  Got {len(messages)} messages via {method}")
        
        extracted = 0
        for msg in messages[:30]:  # Process last 30 messages
            try:
                pred = extract_sentiment(msg, symbol)
                if pred:
                    # Check for duplicates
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
        
        # Rate limiting
        import time
        time.sleep(1)
    
    # Log scrape
    conn.execute("""
        INSERT INTO scrape_log (platform, scraped_at, posts_found, predictions_extracted, errors)
        VALUES ('stocktwits', ?, ?, ?, ?)
    """, (
        datetime.now(timezone.utc).isoformat(),
        total_messages,
        total,
        "; ".join(errors) if errors else None
    ))
    conn.commit()
    conn.close()
    
    print(f"\n{'=' * 60}")
    print(f"StockTwits total: {total} predictions from {total_messages} messages")
    print(f"{'=' * 60}")
    return total


if __name__ == "__main__":
    scrape_stocktwits()
