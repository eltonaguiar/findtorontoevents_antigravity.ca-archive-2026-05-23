"""Reddit scraper using multiple fallback methods (no API required).

Methods tried in order:
1. Reddit JSON API (unofficial, no auth needed) - e.g., reddit.com/r/Bitcoin/.json
2. Pushshift API (archived Reddit data)
3. RSS feeds (if available)
4. Scrapling/Crawl4AI for direct scraping
"""
import json
import re
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import quote

import requests

sys.path.insert(0, str(Path(__file__).parent.parent))

from db import get_db, insert_prediction

SYMBOLS = {
    "BTC": "BTCUSDT", "ETH": "ETHUSDT", "SOL": "SOLUSDT",
    "BNB": "BNBUSDT", "DOGE": "DOGEUSDT", "SHIB": "SHIBUSDT",
    "LINK": "LINKUSDT", "SUI": "SUIUSDT", "DOT": "DOTUSDT",
    "ADA": "ADAUSDT", "AVAX": "AVAXUSDT", "XRP": "XRPUSDT",
}

SUBREDDITS = [
    "BitcoinMarkets",
    "CryptoMarkets", 
    "CryptoCurrency",
    "ethtrader",
    "binance",
    "CryptoTrading",
    "altcoin",
]

ENTRY_RE = re.compile(r'(?:entry|buy|sell|short|long)\s*[:@=]?\s*\$?([\d,]+\.?\d*)', re.I)
TP_RE = re.compile(r'(?:tp|take.?profit|target)\s*[:@=]?\s*\$?([\d,]+\.?\d*)', re.I)
SL_RE = re.compile(r'(?:sl|stop.?loss|stop)\s*[:@=]?\s*\$?([\d,]+\.?\d*)', re.I)
DIRECTION_RE = re.compile(r'\b(long|short|buy|sell|bullish|bearish)\b', re.I)

# Pushshift API base URLs (try multiple)
PUSHSHIFT_URLS = [
    "https://api.pullpush.io/reddit/search/submission",
    "https://api.pullpush.io/reddit/search/comment",
]

REDDIT_JSON_URL = "https://www.reddit.com/r/{subreddit}/new/.json?limit=50"


def _extract_predictions(text: str, author: str, url: str, subreddit: str) -> list[dict]:
    """Extract trading predictions from Reddit post/comment text."""
    preds = []
    
    # Find mentioned symbols
    mentioned = [(t, p) for t, p in SYMBOLS.items() if re.search(rf'\b{t}\b', text, re.I)]
    if not mentioned:
        return []
    
    # Find direction
    dir_match = DIRECTION_RE.search(text)
    if not dir_match:
        return []
    
    dir_word = dir_match.group(1).lower()
    direction = "LONG" if dir_word in ("long", "buy", "bullish") else "SHORT"
    
    # Extract price levels
    entry_m = ENTRY_RE.search(text)
    tp_m = TP_RE.search(text)
    sl_m = SL_RE.search(text)
    
    entry = float(entry_m.group(1).replace(",", "")) if entry_m else None
    tp = float(tp_m.group(1).replace(",", "")) if tp_m else None
    sl = float(sl_m.group(1).replace(",", "")) if sl_m else None
    
    # Skip if no actionable levels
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


def _fetch_reddit_json(subreddit: str) -> list[dict]:
    """Fetch posts using Reddit's unofficial JSON API (no auth needed)."""
    posts = []
    try:
        url = REDDIT_JSON_URL.format(subreddit=subreddit)
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        resp = requests.get(url, headers=headers, timeout=15)
        resp.raise_for_status()
        
        data = resp.json()
        for child in data.get("data", {}).get("children", []):
            post = child.get("data", {})
            
            # Skip stickied/deleted posts
            if post.get("stickied") or post.get("removed_by_category"):
                continue
            
            title = post.get("title", "")
            selftext = post.get("selftext", "")
            full_text = f"{title} {selftext}".strip()
            
            if len(full_text) < 30:
                continue
            
            author = post.get("author", "deleted")
            permalink = f"https://reddit.com{post.get('permalink', '')}"
            created_utc = post.get("created_utc", 0)
            
            posts.append({
                "text": full_text,
                "author": author,
                "url": permalink,
                "created": datetime.fromtimestamp(created_utc, tz=timezone.utc).isoformat(),
            })
            
    except Exception as e:
        print(f"  Reddit JSON API error for r/{subreddit}: {e}")
    
    return posts


def _fetch_pushshift(subreddit: str, hours_back: int = 24) -> list[dict]:
    """Fetch posts using Pushshift API (archived Reddit data)."""
    posts = []
    
    since = int((datetime.now(timezone.utc) - timedelta(hours=hours_back)).timestamp())
    
    for base_url in PUSHSHIFT_URLS:
        try:
            params = {
                "subreddit": subreddit,
                "since": since,
                "size": 50,
                "sort": "desc",
                "sort_type": "created_utc",
            }
            
            resp = requests.get(base_url, params=params, timeout=20)
            resp.raise_for_status()
            
            data = resp.json()
            for post in data.get("data", []):
                title = post.get("title", "")
                selftext = post.get("selftext", "") or post.get("body", "")
                full_text = f"{title} {selftext}".strip()
                
                if len(full_text) < 30:
                    continue
                
                author = post.get("author", "deleted")
                permalink = f"https://reddit.com{post.get('permalink', '')}"
                created_utc = post.get("created_utc", 0)
                
                posts.append({
                    "text": full_text,
                    "author": author,
                    "url": permalink,
                    "created": datetime.fromtimestamp(created_utc, tz=timezone.utc).isoformat(),
                })
                
        except Exception as e:
            print(f"  Pushshift error for r/{subreddit}: {e}")
            continue
    
    return posts


def _fetch_scrapling(subreddit: str) -> list[dict]:
    """Direct scraping with Scrapling as last resort."""
    posts = []
    
    try:
        from scrapling import Fetcher
        
        url = f"https://old.reddit.com/r/{subreddit}/new/"
        fetcher = Fetcher(auto_match=False)
        resp = fetcher.get(url, timeout=20, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        })
        
        if resp.status != 200:
            return posts
        
        html = resp.text
        
        # Parse old Reddit HTML structure
        entries = re.findall(r'<div class="entry unvoted"[^>]*>(.*?)</div>\s*</div>\s*</div>', html, re.S)
        
        for entry in entries:
            # Extract title
            title_match = re.search(r'<a class="title"[^>]*>(.*?)</a>', entry, re.S)
            if not title_match:
                continue
            
            title = re.sub(r'<[^>]+>', '', title_match.group(1))
            
            # Extract author
            author_match = re.search(r'class="author"[^>]*>([^<]+)</a>', entry)
            author = author_match.group(1) if author_match else "deleted"
            
            # Extract permalink
            link_match = re.search(r'href="(/r/{}/comments/[^"]+)"'.format(subreddit), entry)
            permalink = f"https://reddit.com{link_match.group(1)}" if link_match else ""
            
            # Get selftext if available (would need another request for full post)
            full_text = title
            
            if len(full_text) < 20:
                continue
            
            posts.append({
                "text": full_text,
                "author": author,
                "url": permalink,
                "created": datetime.now(timezone.utc).isoformat(),
            })
            
    except ImportError:
        print(f"  Scrapling not available for r/{subreddit}")
    except Exception as e:
        print(f"  Scrapling error for r/{subreddit}: {e}")
    
    return posts


def scrape_reddit() -> int:
    """Scrape Reddit using multiple fallback methods."""
    print("=" * 60)
    print("Reddit Scraper (Multi-Method Fallback)")
    print("=" * 60)
    
    conn = get_db()
    total = 0
    errors = []
    
    for subreddit in SUBREDDITS:
        print(f"\nScraping r/{subreddit}...")
        
        posts = []
        method_used = ""
        
        # Method 1: Reddit JSON API (no auth)
        try:
            posts = _fetch_reddit_json(subreddit)
            if posts:
                method_used = "Reddit JSON API"
                print(f"  ✓ Got {len(posts)} posts via Reddit JSON")
        except Exception as e:
            print(f"  Reddit JSON failed: {e}")
        
        # Method 2: Pushshift API
        if not posts:
            try:
                posts = _fetch_pushshift(subreddit)
                if posts:
                    method_used = "Pushshift API"
                    print(f"  ✓ Got {len(posts)} posts via Pushshift")
            except Exception as e:
                print(f"  Pushshift failed: {e}")
        
        # Method 3: Direct Scrapling
        if not posts:
            try:
                posts = _fetch_scrapling(subreddit)
                if posts:
                    method_used = "Scrapling"
                    print(f"  ✓ Got {len(posts)} posts via Scrapling")
            except Exception as e:
                print(f"  Scrapling failed: {e}")
        
        if not posts:
            errors.append(f"r/{subreddit}: all methods failed")
            print(f"  ✗ All methods failed")
            continue
        
        # Extract predictions from posts
        extracted = 0
        for post in posts[:30]:  # Check last 30 posts
            try:
                preds = _extract_predictions(
                    post["text"], 
                    post["author"], 
                    post["url"],
                    subreddit
                )
                
                for pred in preds:
                    try:
                        existing = conn.execute(
                            "SELECT id FROM predictions WHERE source_url = ?",
                            (pred["source_url"],)
                        ).fetchone()
                        
                        if not existing:
                            conn.execute("""
                                INSERT INTO predictions 
                                (predictor_id, platform, symbol, direction, entry_price, 
                                 take_profit, stop_loss, source_url, source_text, 
                                 scraped_at, status)
                                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE')
                            """, (
                                pred["predictor_id"], pred["platform"], pred["symbol"],
                                pred["direction"], pred["entry_price"], pred["take_profit"],
                                pred["stop_loss"], pred["source_url"], pred["source_text"],
                                pred["scraped_at"]
                            ))
                            conn.commit()
                            total += 1
                            extracted += 1
                            print(f"    + {pred['symbol']} {pred['direction']}")
                    except Exception as e:
                        print(f"    DB error: {e}")
                        
            except Exception as e:
                print(f"  Extract error: {e}")
        
        print(f"  Method: {method_used} | Extracted: {extracted} predictions")
        
        # Rate limit between subreddits
        time.sleep(2)
    
    # Log scrape
    conn.execute("""
        INSERT INTO scrape_log (platform, scraped_at, posts_found, predictions_extracted, errors)
        VALUES ('reddit', ?, ?, ?, ?)
    """, (
        datetime.now(timezone.utc).isoformat(),
        total,
        total,
        "; ".join(errors) if errors else None
    ))
    conn.commit()
    conn.close()
    
    print(f"\n{'=' * 60}")
    print(f"Reddit total: {total} predictions")
    print(f"{'=' * 60}")
    return total


def scrape_reddit_crypto() -> int:
    """Entry point for analyst scraper integration."""
    return scrape_reddit()


if __name__ == "__main__":
    scrape_reddit()
