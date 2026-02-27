"""Twitter/X scraper using RSS feeds (rss.app) as primary source.

Falls back to nitter if RSS is unavailable.
"""
import asyncio
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import requests

sys.path.insert(0, str(Path(__file__).parent.parent))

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
ENTRY_RE = re.compile(r'(?:entry|buy|short|long|target\s*1?)\s*[:@=]?\s*\$?([\d,]+\.?\d*)', re.I)
TP_RE = re.compile(r'(?:tp\d?|take\.?profit|target\d?)\s*[:@=]?\s*\$?([\d,]+\.?\d*)', re.I)
SL_RE = re.compile(r'(?:sl|stop\.?loss|stop|invalidation)\s*[:@=]?\s*\$?([\d,]+\.?\d*)', re.I)
DIRECTION_RE = re.compile(r'\b(long|short|bullish|bearish)\b', re.I)
SYMBOL_RE = re.compile(r'\$?(BTC|ETH|SOL|BNB|DOGE|LINK|AVAX|XRP|ADA|DOT|SUI)\b', re.I)


def _extract_predictions_from_text(text: str, handle: str, tweet_url: str, timestamp: str) -> list[dict]:
    """Extract trading predictions from tweet text."""
    preds = []
    
    # Look for symbols
    symbols = SYMBOL_RE.findall(text)
    if not symbols:
        return []
    
    # Look for direction
    dir_match = DIRECTION_RE.search(text)
    if not dir_match:
        return []
    
    dir_word = dir_match.group(1).lower()
    direction = "LONG" if dir_word in ("long", "bullish") else "SHORT"
    
    # Extract price levels
    entry_m = ENTRY_RE.search(text)
    tp_m = TP_RE.search(text)
    sl_m = SL_RE.search(text)
    
    entry = float(entry_m.group(1).replace(",", "")) if entry_m else None
    tp = float(tp_m.group(1).replace(",", "")) if tp_m else None
    sl = float(sl_m.group(1).replace(",", "")) if sl_m else None
    
    # Skip if no price levels found
    if not (entry or tp or sl):
        return []
    
    for sym in symbols:
        symbol = sym.upper() + "USDT"
        preds.append({
            "predictor_id": f"analyst:{handle}",
            "platform": "twitter",
            "display_name": f"@{handle}",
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
    
    return preds


def _fetch_rss_feed(rss_url: str) -> list[dict]:
    """Fetch and parse RSS feed for tweets."""
    entries = []
    try:
        import xml.etree.ElementTree as ET
        
        resp = requests.get(rss_url, timeout=30, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        })
        resp.raise_for_status()
        
        root = ET.fromstring(resp.content)
        
        # Handle RSS 2.0
        channel = root.find("channel")
        if channel is not None:
            items = channel.findall("item")
        else:
            # Handle Atom
            ns = {"atom": "http://www.w3.org/2005/Atom"}
            items = root.findall("atom:entry", ns) or root.findall("entry")
        
        for item in items:
            title = ""
            link = ""
            pub_date = ""
            description = ""
            
            # RSS 2.0
            title_el = item.find("title")
            if title_el is not None and title_el.text:
                title = title_el.text
            
            link_el = item.find("link")
            if link_el is not None:
                link = link_el.text or link_el.get("href", "")
            
            date_el = item.find("pubDate") or item.find("published")
            if date_el is not None and date_el.text:
                pub_date = date_el.text
            
            desc_el = item.find("description") or item.find("content")
            if desc_el is not None and desc_el.text:
                description = desc_el.text
            
            # Combine title and description for analysis
            full_text = f"{title} {description}".strip()
            
            entries.append({
                "text": full_text,
                "url": link,
                "timestamp": pub_date,
            })
            
    except Exception as e:
        print(f"  RSS fetch error: {e}")
    
    return entries


def _fetch_nitter_html(handle: str) -> str | None:
    """Fetch tweets from working nitter forks as fallback."""
    nitter_instances = [
        "https://xcancel.com",
        "https://nitter.poast.org",
        "https://nitter.privacydev.net",
    ]

    for instance in nitter_instances:
        try:
            url = f"{instance}/{handle}"
            resp = requests.get(url, timeout=15, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            })
            if resp.status_code == 200 and len(resp.text) > 5000:
                return resp.text
        except Exception:
            continue
    return None


def _fetch_cryptopanic_predictions() -> list[dict]:
    """Fetch crypto predictions from CryptoPanic public RSS feed."""
    entries = []
    try:
        # CryptoPanic public RSS - no auth needed
        rss_url = "https://cryptopanic.com/news/rss/"
        resp = requests.get(rss_url, timeout=20, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        })
        if resp.status_code != 200:
            print(f"  CryptoPanic RSS: HTTP {resp.status_code}")
            return entries

        import xml.etree.ElementTree as ET
        root = ET.fromstring(resp.content)
        channel = root.find("channel")
        if channel is None:
            return entries

        for item in channel.findall("item"):
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            pub_date = (item.findtext("pubDate") or "").strip()
            desc = (item.findtext("description") or "").strip()

            full_text = f"{title} {desc}".strip()
            if len(full_text) < 20:
                continue

            entries.append({
                "text": full_text,
                "url": link,
                "timestamp": pub_date,
            })

    except Exception as e:
        print(f"  CryptoPanic RSS error: {e}")

    return entries


def _parse_nitter_html(html: str, handle: str) -> list[dict]:
    """Parse tweets from nitter HTML."""
    entries = []
    
    # Split by timeline items
    import re
    items = re.split(r'(?=<div class="timeline-item")', html)
    
    for item in items:
        if len(item) < 500:
            continue
        
        # Extract tweet text
        text_match = re.search(r'<div class="tweet-content[^"]*">(.*?)</div>', item, re.S)
        if not text_match:
            continue
        
        text = re.sub(r'<[^>]+>', ' ', text_match.group(1))
        text = re.sub(r'\s+', ' ', text).strip()
        
        # Extract link
        link_match = re.search(r'href="(/[^/]+/status/\d+)"', item)
        url = f"https://twitter.com{link_match.group(1)}" if link_match else f"https://twitter.com/{handle}"
        
        # Extract timestamp
        time_match = re.search(r'title="(\d{4}-\d{2}-\d{2}[^"]*)"', item)
        timestamp = time_match.group(1) if time_match else datetime.now(timezone.utc).isoformat()
        
        entries.append({
            "text": text,
            "url": url,
            "timestamp": timestamp,
        })
    
    return entries


def scrape_twitter() -> int:
    """Scrape Twitter for analyst predictions using RSS or Nitter fallback."""
    print("=" * 60)
    print("Twitter Analyst Scraper")
    print("=" * 60)
    
    # Check for RSS.app feeds
    rss_feeds = {}
    for handle in ANALYST_HANDLES:
        env_var = f"RSS_{handle.upper().replace('-', '_')}"
        url = os.environ.get(env_var)
        if url:
            rss_feeds[handle] = url
    
    conn = get_db()
    total = 0
    errors = []
    
    for handle in ANALYST_HANDLES[:5]:  # Limit to top 5
        print(f"\nScraping @{handle}...")
        
        entries = []
        
        # Try RSS first
        if handle in rss_feeds:
            print(f"  Using RSS feed...")
            entries = _fetch_rss_feed(rss_feeds[handle])
        
        # Fallback to nitter if RSS failed
        if not entries:
            print(f"  Trying nitter fallback...")
            html = _fetch_nitter_html(handle)
            if html:
                entries = _parse_nitter_html(html, handle)
        
        if not entries:
            print(f"  ✗ No tweets fetched")
            errors.append(f"@{handle}: fetch failed")
            continue
        
        print(f"  Fetched {len(entries)} tweets")
        
        extracted = 0
        for entry in entries[:10]:  # Check last 10 tweets
            preds = _extract_predictions_from_text(
                entry["text"], handle, entry["url"], entry["timestamp"]
            )
            
            for pred in preds:
                try:
                    # Check for duplicates
                    existing = conn.execute(
                        "SELECT id FROM predictions WHERE source_url = ?",
                        (pred["source_url"],)
                    ).fetchone()
                    
                    if not existing:
                        conn.execute("""
                            INSERT INTO predictions 
                            (predictor_id, platform, symbol, direction, entry_price, take_profit, stop_loss,
                             source_url, source_text, scraped_at, status, is_known_analyst, analyst_category)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE', ?, ?)
                        """, (
                            pred["predictor_id"], pred["platform"], pred["symbol"],
                            pred["direction"], pred["entry_price"], pred["take_profit"], pred["stop_loss"],
                            pred["source_url"], pred["source_text"], pred["scraped_at"],
                            pred["is_known_analyst"], pred["analyst_category"]
                        ))
                        conn.commit()
                        total += 1
                        extracted += 1
                        print(f"    + {pred['symbol']} {pred['direction']}")
                except Exception as e:
                    print(f"    Insert error: {e}")
        
        print(f"  Extracted {extracted} predictions")
        
        # Rate limit between accounts
        import time
        time.sleep(2)
    
    # CryptoPanic as supplementary source for analyst predictions
    print(f"\nFetching CryptoPanic news feed...")
    cp_entries = _fetch_cryptopanic_predictions()
    if cp_entries:
        print(f"  Got {len(cp_entries)} CryptoPanic items")
        cp_extracted = 0
        for entry in cp_entries[:30]:
            preds = _extract_predictions_from_text(
                entry["text"], "CryptoPanic", entry["url"], entry["timestamp"]
            )
            for pred in preds:
                pred["predictor_id"] = "news:cryptopanic"
                pred["platform"] = "news"
                pred["display_name"] = "CryptoPanic News"
                pred["analyst_category"] = "news_aggregator"
                try:
                    existing = conn.execute(
                        "SELECT id FROM predictions WHERE source_url = ?",
                        (pred["source_url"],)
                    ).fetchone()
                    if not existing:
                        conn.execute("""
                            INSERT INTO predictions
                            (predictor_id, platform, symbol, direction, entry_price, take_profit, stop_loss,
                             source_url, source_text, scraped_at, status, is_known_analyst, analyst_category)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE', ?, ?)
                        """, (
                            pred["predictor_id"], pred["platform"], pred["symbol"],
                            pred["direction"], pred["entry_price"], pred["take_profit"], pred["stop_loss"],
                            pred["source_url"], pred["source_text"], pred["scraped_at"],
                            0, pred["analyst_category"]
                        ))
                        conn.commit()
                        total += 1
                        cp_extracted += 1
                        print(f"    + {pred['symbol']} {pred['direction']}")
                except Exception as e:
                    print(f"    Insert error: {e}")
        print(f"  CryptoPanic extracted: {cp_extracted}")
    else:
        print(f"  CryptoPanic: no items")

    conn.execute("""
        INSERT INTO scrape_log (platform, scraped_at, posts_found, predictions_extracted, errors)
        VALUES ('twitter', ?, ?, ?, ?)
    """, (datetime.now(timezone.utc).isoformat(), total, total,
          "; ".join(errors) if errors else None))
    conn.commit()
    conn.close()

    print(f"\n{'=' * 60}")
    print(f"Twitter + News total: {total} predictions")
    print(f"{'=' * 60}")
    return total


def run() -> int:
    """Synchronous entry point."""
    return scrape_twitter()


if __name__ == "__main__":
    scrape_twitter()
