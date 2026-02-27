"""TradingView Ideas scraper using Playwright for JS-rendered pages.

Falls back to requests + regex if Playwright unavailable.
"""
import asyncio
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).parent.parent))

from db import get_db, insert_prediction

try:
    from playwright.async_api import async_playwright
    HAS_PLAYWRIGHT = True
except ImportError:
    HAS_PLAYWRIGHT = False

try:
    from scrapling import Fetcher
    HAS_SCRAPLING = True
except ImportError:
    HAS_SCRAPLING = False

TV_SYMBOLS = [
    ("BTCUSD", "BTCUSDT"),
    ("ETHUSD", "ETHUSDT"),
    ("SOLUSD", "SOLUSDT"),
    ("BNBUSD", "BNBUSDT"),
    ("DOGEUSD", "DOGEUSDT"),
    ("LINKUSD", "LINKUSDT"),
    ("AVAXUSD", "AVAXUSDT"),
    ("XRPUSD", "XRPUSDT"),
    ("ADAUSD", "ADAUSDT"),
    ("DOTUSD", "DOTUSDT"),
    ("SUIUSD", "SUIUSDT"),
]

# Regex patterns for extracting trade ideas
ENTRY_RE = re.compile(r'(?:entry|buy|sell|open|position)\s*[:@=]?\s*\$?([\d,]+\.?\d*)', re.I)
TP_RE = re.compile(r'(?:tp\d?|target|take\.?profit)\s*[:@=]?\s*\$?([\d,]+\.?\d*)', re.I)
SL_RE = re.compile(r'(?:sl|stop\.?loss|stop|invalidation)\s*[:@=]?\s*\$?([\d,]+\.?\d*)', re.I)
DIRECTION_RE = re.compile(r'\b(long|short|buy|sell|bullish|bearish)\b', re.I)

DELAY = 2.0  # Rate limit between requests


async def _fetch_playwright(tv_sym: str) -> str | None:
    """Fetch TradingView ideas page using Playwright (full JS rendering)."""
    if not HAS_PLAYWRIGHT:
        return None
    
    url = f"https://www.tradingview.com/symbols/{tv_sym}/ideas/"
    
    try:
        async with async_playwright() as p:
            # Launch browser
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            )
            page = await context.new_page()
            
            # Navigate and wait for content
            await page.goto(url, wait_until="networkidle", timeout=30000)
            
            # Wait for idea cards to load
            await page.wait_for_selector('[data-widget-name="idea"] article, .tv-widget-idea', timeout=15000)
            
            # Scroll to load more ideas
            for _ in range(3):
                await page.evaluate("window.scrollBy(0, 800)")
                await asyncio.sleep(0.5)
            
            # Get rendered HTML
            html = await page.content()
            
            await browser.close()
            return html
            
    except Exception as e:
        print(f"  Playwright error: {e}")
        return None


def _fetch_scrapling(tv_sym: str) -> str | None:
    """Fetch with Scrapling (TLS fingerprint evasion)."""
    if not HAS_SCRAPLING:
        return None
    
    url = f"https://www.tradingview.com/symbols/{tv_sym}/ideas/"
    
    try:
        fetcher = Fetcher(auto_match=False)
        resp = fetcher.get(url, timeout=20)
        if resp.status == 200 and len(resp.text) > 5000:
            return resp.text
    except Exception as e:
        print(f"  Scrapling error: {e}")
    
    return None


def _fetch_requests(tv_sym: str) -> str | None:
    """Basic requests fetch as final fallback."""
    url = f"https://www.tradingview.com/symbols/{tv_sym}/ideas/"
    
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
        }
        resp = requests.get(url, headers=headers, timeout=20)
        if resp.status_code == 200:
            return resp.text
    except Exception as e:
        print(f"  Requests error: {e}")
    
    return None


def _parse_ideas(html: str, tv_sym: str, binance_sym: str) -> list[dict]:
    """Parse TradingView ideas from rendered HTML."""
    ideas = []
    
    if not html or len(html) < 1000:
        return ideas
    
    # Try to find idea cards in rendered HTML
    # Multiple patterns for different TradingView layouts
    
    # Pattern 1: Data widget idea articles (new layout)
    idea_blocks = re.findall(
        r'<article[^>]*class="[^"]*tv-widget-idea[^"]*"[^>]*>(.*?)</article>',
        html, re.S
    )
    
    # Pattern 2: Legacy widget layout
    if not idea_blocks:
        idea_blocks = re.findall(
            r'<div[^>]*class="[^"]*tv-widget-idea__description[^"]*"[^>]*>(.*?)</div>',
            html, re.S
        )
    
    # Pattern 3: Generic content blocks with author info
    if not idea_blocks:
        idea_blocks = re.findall(
            r'<div[^>]*data-widget-name="idea"[^>]*>(.*?)</div>(?=</div>\s*</div>)',
            html, re.S
        )
    
    # Pattern 4: Any div with idea-related classes
    if not idea_blocks:
        idea_blocks = re.split(
            r'(?=<div[^>]*class="[^"]*(?:tv-widget-idea|idea-card|tv-idea)[^"]*")',
            html
        )
        idea_blocks = idea_blocks[1:]  # Skip first split
    
    for block in idea_blocks:
        if len(block) < 200:
            continue
        
        # Strip HTML tags for text analysis
        text = re.sub(r'<[^>]+>', ' ', block)
        text = re.sub(r'\s+', ' ', text).strip()
        
        if len(text) < 50:
            continue
        
        # Extract author
        author_match = re.search(r'by\s+(\w+)', text, re.I) or \
                       re.search(r'@(\w+)', text) or \
                       re.search(r'class="[^"]*author[^"]*"[^>]*>(\w+)', block, re.I)
        author = author_match.group(1) if author_match else "traders"
        
        # Extract direction
        dir_match = DIRECTION_RE.search(text)
        if not dir_match:
            continue
        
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
            continue
        
        # Extract idea URL
        url_match = re.search(r'href="(/chart/[^"]+)"', block) or \
                    re.search(r'href="(/u/[^"]+/ideas/[^"]+)"', block)
        idea_url = f"https://www.tradingview.com{url_match.group(1)}" if url_match else \
                   f"https://www.tradingview.com/symbols/{tv_sym}/ideas/"
        
        ideas.append({
            "predictor_id": f"tv:{author}",
            "platform": "tradingview",
            "display_name": author,
            "symbol": binance_sym,
            "direction": direction,
            "entry_price": entry,
            "take_profit": tp,
            "stop_loss": sl,
            "source_url": idea_url,
            "source_text": text[:500],
            "scraped_at": datetime.now(timezone.utc).isoformat(),
        })
    
    return ideas


async def scrape_tradingview_async() -> int:
    """Async version of TradingView scraper."""
    print("=" * 60)
    print("TradingView Scraper")
    print("=" * 60)
    
    conn = get_db()
    total = 0
    errors = []
    
    for tv_sym, binance_sym in TV_SYMBOLS:
        print(f"\nScraping {tv_sym}...")
        
        html = None
        method_used = ""
        
        # Method 1: Playwright (JS rendering)
        if HAS_PLAYWRIGHT:
            try:
                html = await _fetch_playwright(tv_sym)
                if html and len(html) > 10000:
                    method_used = "Playwright"
                    print(f"  ✓ Got page via Playwright")
            except Exception as e:
                print(f"  Playwright failed: {e}")
        
        # Method 2: Scrapling
        if not html:
            try:
                html = _fetch_scrapling(tv_sym)
                if html:
                    method_used = "Scrapling"
                    print(f"  ✓ Got page via Scrapling")
            except Exception as e:
                print(f"  Scrapling failed: {e}")
        
        # Method 3: Requests
        if not html:
            try:
                html = _fetch_requests(tv_sym)
                if html:
                    method_used = "Requests"
                    print(f"  ✓ Got page via Requests")
            except Exception as e:
                print(f"  Requests failed: {e}")
        
        if not html:
            errors.append(f"{tv_sym}: all fetch methods failed")
            print(f"  ✗ All methods failed")
            continue
        
        # Parse ideas
        try:
            ideas = _parse_ideas(html, tv_sym, binance_sym)
            
            for idea in ideas:
                try:
                    insert_prediction(conn, idea)
                    total += 1
                    print(f"    + {idea['direction']} {idea['symbol']} by {idea['display_name']}")
                except Exception as e:
                    print(f"    DB error: {e}")
            
            print(f"  Method: {method_used} | Found: {len(ideas)} ideas")
            
        except Exception as e:
            errors.append(f"{tv_sym}: parse error - {e}")
            print(f"  Parse error: {e}")
        
        await asyncio.sleep(DELAY)
    
    # Log scrape
    conn.execute("""
        INSERT INTO scrape_log (platform, scraped_at, posts_found, predictions_extracted, errors)
        VALUES ('tradingview', ?, ?, ?, ?)
    """, (
        datetime.now(timezone.utc).isoformat(),
        total,
        total,
        "; ".join(errors) if errors else None
    ))
    conn.commit()
    conn.close()
    
    print(f"\n{'=' * 60}")
    print(f"TradingView total: {total} predictions")
    print(f"{'=' * 60}")
    return total


def scrape_tradingview() -> int:
    """Synchronous wrapper for TradingView scraper."""
    return asyncio.run(scrape_tradingview_async())


if __name__ == "__main__":
    scrape_tradingview()
