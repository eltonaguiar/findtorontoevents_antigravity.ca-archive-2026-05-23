"""Twitter/X scraper for crypto analyst predictions.

Uses Nitter (Twitter frontend) + Crawl4AI/Scrapling to avoid API costs.
Falls back to RSS feeds if available.
"""
import asyncio
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from crawl4ai import AsyncWebCrawler
    HAS_CRAWL4AI = True
except ImportError:
    HAS_CRAWL4AI = False

try:
    from scrapling import Fetcher
    HAS_SCRAPLING = True
except ImportError:
    HAS_SCRAPLING = False

import requests

from db import get_db

# Top crypto analysts to track
ANALYST_HANDLES = [
    "CryptoMichNL",      # Michael van de Poppe
    "CryptoDonAlt",      # DonAlt
    "CredibleCrypto",    # Credible Crypto
    "davthewave",        # Dave the Wave
    "scottmelker",       # Scott Melker
    "intocryptoverse",   # Benjamin Cowen
    "woonomic",          # Willy Woo
    "RaoulGMI",          # Raoul Pal
    "CryptoHayes",       # Arthur Hayes
    "100trillionUSD",    # Plan B
]

# Regex patterns for extracting predictions
ENTRY_RE = re.compile(r'(?:entry|buy|short|long)\s*[:@=]?\s*\$?([\d,]+\.?\d*)', re.I)
TP_RE = re.compile(r'(?:tp|target|take.?profit)\s*[:@=]?\s*\$?([\d,]+\.?\d*)', re.I)
SL_RE = re.compile(r'(?:sl|stop)\s*[:@=]?\s*\$?([\d,]+\.?\d*)', re.I)
DIRECTION_RE = re.compile(r'\b(long|short|bullish|bearish)\b', re.I)
SYMBOL_RE = re.compile(r'\$?(BTC|ETH|SOL|BNB|DOGE|LINK|AVAX|XRP|ADA|DOT|SUI)\b', re.I)

# Nitter instances to try (public Twitter frontends)
NITTER_INSTANCES = [
    "https://nitter.net",
    "https://nitter.it",
    "https://nitter.cz",
]


async def _fetch_nitter_crawl4ai(handle: str, instance: str) -> str | None:
    """Fetch tweets using Crawl4AI."""
    if not HAS_CRAWL4AI:
        return None
    try:
        url = f"{instance}/{handle}"
        async with AsyncWebCrawler(verbose=False) as crawler:
            result = await crawler.arun(url=url)
            if result and result.html and len(result.html) > 1000:
                return result.html
    except Exception as e:
        print(f"    Crawl4AI error: {e}")
    return None


def _fetch_nitter_scrapling(handle: str, instance: str) -> str | None:
    """Fetch tweets using Scrapling."""
    if not HAS_SCRAPLING:
        return None
    try:
        url = f"{instance}/{handle}"
        fetcher = Fetcher(auto_match=False)
        resp = fetcher.get(url, timeout=15)
        if resp.status == 200 and len(resp.text) > 1000:
            return resp.text
    except Exception as e:
        print(f"    Scrapling error: {e}")
    return None


def _fetch_nitter_requests(handle: str, instance: str) -> str | None:
    """Fetch tweets using requests."""
    try:
        url = f"{instance}/{handle}"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.0.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }
        resp = requests.get(url, headers=headers, timeout=15)
        if resp.status_code == 200 and len(resp.text) > 1000:
            return resp.text
    except Exception as e:
        print(f"    Requests error: {e}")
    return None


async def _fetch_tweets(handle: str) -> str | None:
    """Try multiple methods to fetch tweets."""
    # Try each Nitter instance
    for instance in NITTER_INSTANCES:
        print(f"  Trying {instance}/{handle}...")
        
        # Try Crawl4AI first
        if HAS_CRAWL4AI:
            html = await _fetch_nitter_crawl4ai(handle, instance)
            if html:
                print(f"    ✓ Got data via Crawl4AI")
                return html
        
        # Try Scrapling
        if HAS_SCRAPLING:
            html = _fetch_nitter_scrapling(handle, instance)
            if html:
                print(f"    ✓ Got data via Scrapling")
                return html
        
        # Fallback to requests
        html = _fetch_nitter_requests(handle, instance)
        if html:
            print(f"    ✓ Got data via Requests")
            return html
    
    return None


def _parse_tweets(html: str, handle: str) -> list[dict]:
    """Parse tweets from Nitter HTML."""
    tweets = []
    
    # Nitter uses timeline-item divs
    tweet_blocks = re.split(r'(?=<div class="timeline-item")', html)
    
    for block in tweet_blocks:
        if len(block) < 200:
            continue
        
        # Extract tweet text
        text_match = re.search(r'<div class="tweet-content[^"]*">(.*?)</div>', block, re.S)
        if not text_match:
            continue
        
        # Strip HTML tags
        text = re.sub(r'<[^>]+>', ' ', text_match.group(1))
        text = re.sub(r'\s+', ' ', text).strip()
        
        if len(text) < 20:
            continue
        
        # Look for trading signals
        dir_match = DIRECTION_RE.search(text)
        if not dir_match:
            continue
        
        direction = "LONG" if dir_match.group(1).lower() in ("long", "bullish") else "SHORT"
        
        # Extract symbol
        sym_match = SYMBOL_RE.search(text)
        if not sym_match:
            continue
        symbol = sym_match.group(1) + "USDT"
        
        # Extract price levels
        entry_m = ENTRY_RE.search(text)
        tp_m = TP_RE.search(text)
        sl_m = SL_RE.search(text)
        
        entry = float(entry_m.group(1).replace(",", "")) if entry_m else None
        tp = float(tp_m.group(1).replace(",", "")) if tp_m else None
        sl = float(sl_m.group(1).replace(",", "")) if sl_m else None
        
        # Skip if no price levels
        if not (entry or tp or sl):
            continue
        
        # Extract timestamp
        time_match = re.search(r'title="([^"]+)"', block)
        timestamp = time_match.group(1) if time_match else datetime.now(timezone.utc).isoformat()
        
        # Extract tweet link
        link_match = re.search(r'href="(/[^/]+/status/\d+)"', block)
        tweet_url = f"https://twitter.com{link_match.group(1)}" if link_match else f"https://twitter.com/{handle}"
        
        tweets.append({
            "predictor_id": f"analyst:{handle}",
            "platform": "twitter",
            "display_name": handle,
            "symbol": symbol,
            "direction": direction,
            "entry_price": entry,
            "take_profit": tp,
            "stop_loss": sl,
            "source_url": tweet_url,
            "source_text": text[:500],
            "scraped_at": datetime.now(timezone.utc).isoformat(),
            "is_known_analyst": 1,
            "analyst_category": "ta_daily",
        })
    
    return tweets


async def scrape_twitter() -> int:
    """Scrape Twitter for analyst predictions."""
    print("=" * 60)
    print("Twitter Analyst Scraper")
    print("=" * 60)
    
    conn = get_db()
    total = 0
    
    for handle in ANALYST_HANDLES[:5]:  # Limit to top 5 to avoid rate limits
        print(f"\nScraping @{handle}...")
        
        try:
            html = await _fetch_tweets(handle)
            if not html:
                print(f"  ✗ Failed to fetch tweets")
                continue
            
            tweets = _parse_tweets(html, handle)
            print(f"  Found {len(tweets)} potential predictions")
            
            for tweet in tweets:
                # Insert into DB
                try:
                    existing = conn.execute(
                        "SELECT id FROM predictions WHERE source_url = ?",
                        (tweet["source_url"],)
                    ).fetchone()
                    if not existing:
                        conn.execute("""
                            INSERT INTO predictions 
                            (predictor_id, platform, symbol, direction, entry_price, take_profit, stop_loss,
                             source_url, source_text, scraped_at, status, is_known_analyst, analyst_category)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE', ?, ?)
                        """, (
                            tweet["predictor_id"], tweet["platform"], tweet["symbol"],
                            tweet["direction"], tweet["entry_price"], tweet["take_profit"], tweet["stop_loss"],
                            tweet["source_url"], tweet["source_text"], tweet["scraped_at"],
                            tweet["is_known_analyst"], tweet["analyst_category"]
                        ))
                        conn.commit()
                        total += 1
                        print(f"    + {tweet['symbol']} {tweet['direction']}")
                except Exception as e:
                    print(f"    Insert error: {e}")
            
            await asyncio.sleep(2)  # Rate limit
            
        except Exception as e:
            print(f"  Error: {e}")
    
    conn.execute("""
        INSERT INTO scrape_log (platform, scraped_at, posts_found, predictions_extracted, errors)
        VALUES ('twitter', ?, ?, ?, ?)
    """, (datetime.now(timezone.utc).isoformat(), total, total, None))
    conn.commit()
    conn.close()
    
    print(f"\n{'=' * 60}")
    print(f"Twitter total: {total} predictions")
    print(f"{'=' * 60}")
    return total


def run() -> int:
    """Synchronous wrapper."""
    return asyncio.run(scrape_twitter())


def scrape_all_analysts() -> int:
    """Entry point for analyst scraper integration."""
    return run()


if __name__ == "__main__":
    run()
