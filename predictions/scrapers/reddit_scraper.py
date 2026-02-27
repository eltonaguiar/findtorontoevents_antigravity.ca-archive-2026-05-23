"""Reddit scraper for crypto predictions using PRAW."""
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    import praw
    HAS_PRAW = True
except ImportError:
    HAS_PRAW = False

from db import get_db, insert_prediction

SYMBOLS = {
    "BTC": "BTCUSDT", "ETH": "ETHUSDT", "SOL": "SOLUSDT",
    "BNB": "BNBUSDT", "DOGE": "DOGEUSDT", "SHIB": "SHIBUSDT",
    "LINK": "LINKUSDT", "SUI": "SUIUSDT", "DOT": "DOTUSDT",
    "ADA": "ADAUSDT", "AVAX": "AVAXUSDT", "XRP": "XRPUSDT",
}

SUBREDDITS = [
    ("BitcoinMarkets", 50),
    ("CryptoMarkets", 50),
    ("CryptoCurrency", 100),
    ("ethtrader", 30),
    ("binance", 30),
]

ENTRY_RE = re.compile(r'(?:entry|buy|sell|short|long)\s*[:@=]?\s*\$?([\d,]+\.?\d*)', re.I)
TP_RE = re.compile(r'(?:tp|take.?profit|target)\s*[:@=]?\s*\$?([\d,]+\.?\d*)', re.I)
SL_RE = re.compile(r'(?:sl|stop.?loss|stop)\s*[:@=]?\s*\$?([\d,]+\.?\d*)', re.I)
DIRECTION_RE = re.compile(r'\b(long|short|buy|sell|bullish|bearish)\b', re.I)


def _extract_predictions(text: str, author: str, url: str) -> list[dict]:
    preds = []
    mentioned = [(t, p) for t, p in SYMBOLS.items() if re.search(rf'\b{t}\b', text, re.I)]
    if not mentioned:
        return []
    dir_match = DIRECTION_RE.search(text)
    if not dir_match:
        return []
    dir_word = dir_match.group(1).lower()
    direction = "LONG" if dir_word in ("long", "buy", "bullish") else "SHORT"
    entry_m = ENTRY_RE.search(text)
    tp_m = TP_RE.search(text)
    sl_m = SL_RE.search(text)
    entry = float(entry_m.group(1).replace(",", "")) if entry_m else None
    tp = float(tp_m.group(1).replace(",", "")) if tp_m else None
    sl = float(sl_m.group(1).replace(",", "")) if sl_m else None
    if not (entry or tp or sl):
        return []
    for ticker, pair in mentioned:
        preds.append({
            "predictor_id": f"reddit:u/{author}",
            "platform": "reddit",
            "display_name": f"u/{author}",
            "symbol": pair,
            "direction": direction,
            "entry_price": entry,
            "take_profit": tp,
            "stop_loss": sl,
            "source_url": url,
            "source_text": text[:500],
            "scraped_at": datetime.now(timezone.utc).isoformat(),
        })
    return preds


def scrape_reddit() -> int:
    if not HAS_PRAW:
        print("PRAW not installed. Run: pip install praw")
        return 0
    client_id = os.environ.get("REDDIT_CLIENT_ID", "")
    client_secret = os.environ.get("REDDIT_CLIENT_SECRET", "")
    if not client_id or not client_secret:
        print("Reddit credentials not set (REDDIT_CLIENT_ID, REDDIT_CLIENT_SECRET)")
        return 0
    reddit = praw.Reddit(
        client_id=client_id,
        client_secret=client_secret,
        user_agent="FindTorontoEvents Prediction Tracker v1.0",
    )
    conn = get_db()
    total = 0
    errors = []
    for sub_name, limit in SUBREDDITS:
        try:
            subreddit = reddit.subreddit(sub_name)
            posts = list(subreddit.hot(limit=limit))
            extracted = 0
            for post in posts:
                text = f"{post.title} {post.selftext}"
                author = str(post.author) if post.author else "deleted"
                url = f"https://reddit.com{post.permalink}"
                for p in _extract_predictions(text, author, url):
                    insert_prediction(conn, p)
                    extracted += 1
            total += extracted
            print(f"  r/{sub_name}: {len(posts)} posts -> {extracted} predictions")
        except Exception as e:
            errors.append(f"r/{sub_name}: {e}")
            print(f"  ERROR r/{sub_name}: {e}")
    conn.execute("""
        INSERT INTO scrape_log (platform, scraped_at, posts_found, predictions_extracted, errors)
        VALUES ('reddit', ?, ?, ?, ?)
    """, (datetime.now(timezone.utc).isoformat(), total, total,
          "; ".join(errors) if errors else None))
    conn.commit()
    conn.close()
    print(f"\nReddit total: {total} predictions extracted")
    return total


def scrape_reddit_crypto() -> int:
    """Entry point for analyst scraper integration."""
    return scrape_reddit()


if __name__ == "__main__":
    scrape_reddit()
