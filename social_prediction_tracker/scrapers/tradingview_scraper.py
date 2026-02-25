"""TradingView Ideas scraper using Crawl4AI for JS rendering."""
import asyncio
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from crawl4ai import AsyncWebCrawler, CrawlerRunConfig
    HAS_CRAWL4AI = True
except ImportError:
    HAS_CRAWL4AI = False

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


def _parse_ideas(markdown: str, tv_sym: str, binance_sym: str) -> list[dict]:
    ideas = []
    sections = re.split(r'(?=#{1,3}\s)', markdown)
    for section in sections:
        if len(section) < 50:
            continue
        author_match = re.search(r'by\s+(\w+)', section, re.I)
        author = author_match.group(1) if author_match else "unknown"
        dir_match = DIRECTION_RE.search(section)
        if not dir_match:
            continue
        dir_word = dir_match.group(1).lower()
        direction = "LONG" if dir_word in ("long", "buy", "bullish") else "SHORT"
        entry_m = ENTRY_RE.search(section)
        tp_m = TP_RE.search(section)
        sl_m = SL_RE.search(section)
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
            "source_text": section[:500],
            "scraped_at": datetime.now(timezone.utc).isoformat(),
        })
    return ideas


async def scrape_tradingview() -> int:
    if not HAS_CRAWL4AI:
        print("crawl4ai not installed. Run: pip install crawl4ai")
        return 0
    conn = get_db()
    total = 0
    errors = []
    async with AsyncWebCrawler() as crawler:
        for tv_sym in TV_SYMBOLS:
            url = f"https://www.tradingview.com/symbols/{tv_sym}/ideas/"
            binance_sym = TV_TO_BINANCE[tv_sym]
            try:
                config = CrawlerRunConfig(
                    js_code="window.scrollTo(0, document.body.scrollHeight);",
                    wait_for="css:.tv-widget-idea",
                    page_timeout=30000,
                )
                result = await crawler.arun(url=url, config=config)
                if not result.success:
                    errors.append(f"{tv_sym}: crawl failed")
                    continue
                content = result.markdown or ""
                ideas = _parse_ideas(content, tv_sym, binance_sym)
                for idea in ideas:
                    insert_prediction(conn, idea)
                    total += 1
                print(f"  {tv_sym}: {len(ideas)} predictions")
            except Exception as e:
                errors.append(f"{tv_sym}: {e}")
                print(f"  ERROR {tv_sym}: {e}")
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
    asyncio.run(scrape_tradingview())
