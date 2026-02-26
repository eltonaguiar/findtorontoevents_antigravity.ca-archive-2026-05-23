"""TradingView Ideas scraper using Scrapling for JS-rendered pages.

Falls back to requests + BeautifulSoup if Scrapling unavailable.
"""
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from scrapling import Fetcher
    HAS_SCRAPLING = True
except ImportError:
    HAS_SCRAPLING = False

import requests

from db import get_db, insert_prediction

TV_SYMBOLS = [
    "BTCUSD", "ETHUSD", "SOLUSD", "BNBUSD",
    "DOGEUSD", "LINKUSD", "AVAXUSD", "XRPUSD",
    "ADAUSD", "DOTUSD", "SUIUSD",
]
TV_TO_BINANCE = {s: s.replace("USD", "USDT") for s in TV_SYMBOLS}

ENTRY_RE = re.compile(r'(?:entry|buy|sell|open|position)\s*[:@=]?\s*\$?([\d,]+\.?\d*)', re.I)
TP_RE = re.compile(r'(?:tp\d?|take.?profit|target\d?)\s*[:@=]?\s*\$?([\d,]+\.?\d*)', re.I)
SL_RE = re.compile(r'(?:sl|stop.?loss|stop|invalidation)\s*[:@=]?\s*\$?([\d,]+\.?\d*)', re.I)
DIRECTION_RE = re.compile(r'\b(long|short|buy|sell|bullish|bearish)\b', re.I)

# Rate limit between requests
DELAY = 1.5


def _parse_ideas(html: str, tv_sym: str, binance_sym: str) -> list[dict]:
    """Parse HTML content for trading ideas with price levels."""
    ideas = []
    # Split by idea containers or headings
    sections = re.split(r'(?=<(?:div|article|section)[^>]*class="[^"]*idea)', html, flags=re.I)
    if len(sections) < 2:
        # Fallback: split by headings
        sections = re.split(r'(?=<h[1-4])', html)

    for section in sections:
        if len(section) < 100:
            continue

        # Strip HTML tags for text analysis
        text = re.sub(r'<[^>]+>', ' ', section)
        text = re.sub(r'\s+', ' ', text).strip()

        if len(text) < 50:
            continue

        author_match = re.search(r'by\s+(\w+)', text, re.I)
        author = author_match.group(1) if author_match else "unknown"

        dir_match = DIRECTION_RE.search(text)
        if not dir_match:
            continue
        dir_word = dir_match.group(1).lower()
        direction = "LONG" if dir_word in ("long", "buy", "bullish") else "SHORT"

        entry_m = ENTRY_RE.search(text)
        tp_m = TP_RE.search(text)
        sl_m = SL_RE.search(text)
        entry = float(entry_m.group(1).replace(",", "")) if entry_m else None
        tp = float(tp_m.group(1).replace(",", "")) if tp_m else None
        sl = float(sl_m.group(1).replace(",", "")) if sl_m else None

        if not (entry or tp or sl):
            continue

        ideas.append({
            "predictor_id": f"tv:{author}",
            "platform": "tradingview",
            "display_name": author,
            "symbol": binance_sym,
            "direction": direction,
            "entry_price": entry,
            "take_profit": tp,
            "stop_loss": sl,
            "source_url": f"https://www.tradingview.com/symbols/{tv_sym}/ideas/",
            "source_text": text[:500],
            "scraped_at": datetime.now(timezone.utc).isoformat(),
        })
    return ideas


def _fetch_page(url: str) -> str | None:
    """Fetch a page using Scrapling (with TLS fingerprinting) or fallback to requests."""
    if HAS_SCRAPLING:
        try:
            fetcher = Fetcher(auto_match=False)
            resp = fetcher.get(url, timeout=20)
            if resp.status == 200:
                return resp.text
            print(f"  Scrapling status {resp.status} for {url}")
        except Exception as e:
            print(f"  Scrapling error: {e}, falling back to requests")

    # Fallback to requests
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
        }
        resp = requests.get(url, headers=headers, timeout=20)
        if resp.status_code == 200:
            return resp.text
        print(f"  requests status {resp.status_code} for {url}")
    except Exception as e:
        print(f"  requests error: {e}")

    return None


def scrape_tradingview() -> int:
    """Scrape TradingView ideas pages for crypto predictions."""
    conn = get_db()
    total = 0
    errors = []

    for tv_sym in TV_SYMBOLS:
        url = f"https://www.tradingview.com/symbols/{tv_sym}/ideas/"
        binance_sym = TV_TO_BINANCE[tv_sym]

        try:
            html = _fetch_page(url)
            if not html:
                errors.append(f"{tv_sym}: fetch failed")
                continue

            ideas = _parse_ideas(html, tv_sym, binance_sym)
            for idea in ideas:
                insert_prediction(conn, idea)
                total += 1
            print(f"  {tv_sym}: {len(ideas)} predictions")

        except Exception as e:
            errors.append(f"{tv_sym}: {e}")
            print(f"  ERROR {tv_sym}: {e}")

        time.sleep(DELAY)

    conn.execute("""
        INSERT INTO scrape_log (platform, scraped_at, posts_found, predictions_extracted, errors)
        VALUES ('tradingview', ?, ?, ?, ?)
    """, (datetime.now(timezone.utc).isoformat(), total, total,
          "; ".join(errors) if errors else None))
    conn.commit()
    conn.close()
    print(f"\nTradingView total: {total} predictions")
    return total


if __name__ == "__main__":
    scrape_tradingview()
