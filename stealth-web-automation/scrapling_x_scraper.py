#!/usr/bin/env python3
r'''
scrapling_x_scraper.py — Free-Route Twitter/X Signal Crawler
=============================================================
Replaced dead Nitter/xcancel approach with multi-source free signal feeds:
1. CryptoCompare news API (free tier, no auth) — BTC/ETH/ALT sentiment
2. CoinGecko trending coins (free, no auth) — community momentum
3. Binance recent listed pairs via public API — new coin launches

Outputs picks to alpha_engine/data/x_twitter_picks.json + tradingagents_picks.json

Usage:
  python stealth-web-automation/scrapling_x_scraper.py
  python stealth-web-automation/scrapling_x_scraper.py --source cryptocompare
  python stealth-web-automation/scrapling_x_scraper.py --dry
'''

import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

# ------------------------------------------------------------------
# Config
# ------------------------------------------------------------------
REPO = Path(__file__).resolve().parent.parent
OUTPUT_X       = REPO / 'alpha_engine' / 'data' / 'x_twitter_picks.json'
OUTPUT_EMITTER = REPO / 'alpha_engine' / 'data' / 'tradingagents_picks.json'

# Known high-signal crypto tickers to watch for in news
CRYPTO_SIGNAL_TICKERS = frozenset({
    'BTC', 'ETH', 'SOL', 'DOGE', 'XRP', 'ADA', 'AVAX', 'DOT', 'LINK',
    'MATIC', 'UNI', 'AAVE', 'MKR', 'CRV', 'LDO', 'ARB', 'OP', 'INJ',
    'TIA', 'SEI', 'NEAR', 'FIL', 'APT', 'SUI', 'STX', 'ZEC', 'XMR',
    'XLM', 'ALGO', 'HBAR', 'ICP', 'KAS', 'PEPE', 'SHIB', 'WIF', 'BONK',
    'FLOKI', 'RENDER', 'TAO', 'POL', 'EIGEN', 'JUP', 'W', 'V', 'VIRTUAL',
})

# Directional keywords in news headlines
BULLISH_RE = re.compile(
    r'\b(breakout|surge|spike|moon|rocket|pump|soar|rally|jump|climb|'
    r'high|record|ATH|green|bull|cross|broke|gain|beat|dividend|'
    r'upgrade|acquire|launch|partnership|approval|ETF|list|buy)\b',
    re.IGNORECASE
)
BEARISH_RE = re.compile(
    r'\b(crash|dump|plunge|tumble|slump|drop|purge|red|bear|breakdown|'
    r'ban|probe|investigation|hack|exploit|rug|fraud|warning|downgrade|'
    r'sell|overweight|miss|loss|layoff|cut)\b',
    re.IGNORECASE
)

SIGNAL_MIN_SCORE = 0.65  # confidence floor


def fetch_cryptopanic_news(limit=20) -> list:
    '''Fetch crypto news from CryptoPanic (free, no auth required).'''
    picks = []
    # CryptoPanic public news feed — sorted by hot/all
    url = 'https://cryptopanic.com/api/v1/posts/?auth_token=&kind=news&filter=hot'
    try:
        r = requests.get(url, timeout=15)
        if r.status_code != 200:
            print(f'  [cryptopanic] HTTP {r.status_code}')
            return picks
        data = r.json()
        results = data.get('results', [])[:limit]
        for item in results:
            title = item.get('title', '')
            curencies = item.get('currencies', []) or []
            vote_score = item.get('votes', {}).get('positive', 0)
            source_domain = item.get('source', {}).get('domain', '')

            # Extract ticker symbols from currencies
            found_tickers = set()
            for c in curencies:
                code = (c.get('code', '') or '').upper()
                if code in CRYPTO_SIGNAL_TICKERS:
                    found_tickers.add(code)

            if not found_tickers:
                continue

            # Classify sentiment from title keywords
            bull = len(BULLISH_RE.findall(title))
            bear = len(BEARISH_RE.findall(title))
            sentiment = 'BULLISH' if bull > bear else ('BEARISH' if bear > bull else 'NEUTRAL')
            confidence = min(0.95, 0.55 + 0.04 * max(bull, bear))

            if confidence < SIGNAL_MIN_SCORE:
                continue

            picks.append({
                'title':     title,
                'url':       item.get('url', ''),
                'source':    f'CryptoPanic ({source_domain})',
                'vote_score': vote_score,
                'sentiment': sentiment,
                'confidence': round(confidence, 3),
                'tickers':   sorted(found_tickers),
                'created_utc': int(time.time()),
            })
        print(f'  [cryptopanic] {len(picks)} signal picks from {len(results)} articles')
    except Exception as e:
        print(f'  [cryptopanic] Error: {e}')
    return picks


def fetch_coingecko_trending(limit=10) -> list:
    '''Fetch trending coins from CoinGecko (free, no auth).'''
    picks = []
    url = 'https://api.coingecko.com/api/v3/search/trending'
    try:
        r = requests.get(url, timeout=15)
        if r.status_code != 200:
            print(f'  [coingecko] HTTP {r.status_code}')
            return picks
        data = r.json()
        coins = data.get('coins', [])[:limit]
        for item in coins:
            coin   = item.get('item', {})
            symbol = (coin.get('symbol', '') or '').upper()
            name   = coin.get('name', '')
            thumb  = coin.get('thumb', '')
            mkcap  = coin.get('market_cap_rank', 0)
            score  = coin.get('score', 0)

            # Only include if it's a recognizable signal coin
            if symbol not in CRYPTO_SIGNAL_TICKERS:
                continue

            # Market cap rank 1-50 = high signal, 51-100 = medium
            if mkcap and mkcap > 100:
                continue

            picks.append({
                'title':     f'Trending: {name} ({symbol}) — Coingecko rank #{mkcap}',
                'url':       f'https://www.coingecko.com/en/coins/{coin.get("id", symbol)}',
                'source':    'CoinGecko Trending',
                'tickers':   [symbol],
                'rank':      mkcap,
                'score':     score,
                'thumb':     thumb,
                'sentiment': 'BULLISH',
                'confidence': round(0.65 + 0.05 * max(0, 30 - (mkcap or 200)) / 30, 3),
                'created_utc': int(time.time()),
            })
        print(f'  [coingecko] {len(picks)} trending picks')
    except Exception as e:
        print(f'  [coingecko] Error: {e}')
    return picks


def fetch_binance_momentum(limit=12) -> list:
    '''Fetch top-momentum pairs from Binance public API (any USDT pair >= 2% change, volume floor).'''
    picks = []
    try:
        r = requests.get('https://api.binance.com/api/v3/ticker/24hr', timeout=15)
        if r.status_code != 200:
            print(f'  [binance24h] HTTP {r.status_code}')
            return picks
        tickers_data = r.json()

        # Filter: USDT, >=2% abs change, >=$500k 24h volume
        MIN_CHANGE = 2.0   # percent
        MIN_VOLUME = 500_000  # USD

        usdt_pairs = [
            t for t in tickers_data
            if t.get('quoteAsset') == 'USDT'
            and abs(float(t.get('priceChangePercent') or 0)) >= MIN_CHANGE
            and float(t.get('quoteVolume') or 0) >= MIN_VOLUME
        ]
        usdt_pairs.sort(
            key=lambda t: abs(float(t.get('priceChangePercent') or 0)),
            reverse=True
        )

        skip = {'BUSD', 'USDC', 'TUSD', 'DAI', 'USD', 'BTC', 'ETH', 'BNB'}
        seen = set()
        for t in usdt_pairs:
            if len(picks) >= limit:
                break
            base   = t.get('symbol', '').replace('USDT', '')
            if len(base) < 3 or len(base) > 10:
                continue
            if base in skip or base in seen:
                continue
            seen.add(base)

            change = float(t.get('priceChangePercent') or 0)
            vol    = float(t.get('quoteVolume') or 0)

            sentiment  = 'BULLISH' if change > 0 else 'BEARISH'
            confidence = min(0.88, 0.60 + 0.012 * abs(change))

            picks.append({
                'title':     f'Binance: {base}USDT {change:+.1f}% 24h (vol ${vol/1e6:.1f}M)',
                'url':       f'https://www.binance.com/en/price/{base.lower()}',
                'source':    'Binance 24h',
                'tickers':   [base],
                'change_pct': round(change, 2),
                'volume_24h': round(vol, 0),
                'sentiment': sentiment,
                'confidence': round(confidence, 3),
                'created_utc': int(time.time()),
            })
        print(f'  [binance24h] {len(picks)} picks from {len(usdt_pairs)} qualifying USDT pairs (>{MIN_CHANGE}% change, >${MIN_VOLUME/1e6:.1f}M vol)')
    except Exception as e:
        print(f'  [binance24h] Error: {e}')
    return picks


def write_json(path: Path, data: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', encoding='utf-8', errors='replace') as f:
        json.dump(data, f, indent=2, default=str)


def main(source: str = None, dry: bool = False):
    sources = {
        'cryptopanic': fetch_cryptopanic_news,
        'coingecko':   fetch_coingecko_trending,
        'binance':     fetch_binance_momentum,
    }

    target = {source: sources[source]} if source and source in sources else sources
    all_picks = []
    now = datetime.now(timezone.utc).isoformat()

    print(f'[x-crawl] Starting free-route crawl ({len(target)} source(s)) ...')
    for name, fn in target.items():
        picks = fn()
        all_picks.extend(picks)

    # Deduplicate by ticker + sentiment
    seen = set()
    deduped = []
    for p in all_picks:
        key = (tuple(p.get('tickers', [])), p.get('sentiment', 'NEUTRAL'))
        if key not in seen:
            seen.add(key)
            deduped.append(p)
    all_picks = deduped

    payload = {
        'generated_at': now,
        'source':  'x_twitter_free_route',
        'sources': list(target.keys()),
        'total_picks': len(all_picks),
        'picks':  all_picks,
    }

    # Deduplicate by ticker + sentiment (before any writes)
    seen = set()
    deduped = []
    for p in all_picks:
        key = (tuple(p.get('tickers', [])), p.get('sentiment', 'NEUTRAL'))
        if key not in seen:
            seen.add(key)
            deduped.append(p)
    all_picks = deduped

    payload = {
        'generated_at': now,
        'source':  'x_twitter_free_route',
        'sources': list(target.keys()),
        'total_picks': len(all_picks),
        'picks':  all_picks,
    }

    if dry:
        print(f'[x-crawl] DRY RUN — would write {len(all_picks)} picks')
        for p in all_picks[:8]:
            print(f'  [{p.get("sentiment","?")}] tickers={p.get("tickers")} conf={p.get("confidence")} — {p.get("title",p.get("url",""))[:60]}')
        return

    write_json(OUTPUT_X, payload)
    print(f'[x-crawl] Wrote {len(all_picks)} picks → {OUTPUT_X.name}')

    # Emit to tradingagents input — single combined write, not per-source
    emitter_payload = {
        'generated_at': now,
        'source': 'x_twitter_free_route',
        'picks': all_picks,
    }
    write_json(OUTPUT_EMITTER, emitter_payload)
    print(f'[x-crawl] Emitter updated ({len(all_picks)} picks)')


if __name__ == '__main__':
    import sys
    dry    = '--dry' in sys.argv
    source = next((a for a in sys.argv[1:] if not a.startswith('--')), None)
    main(source=source, dry=dry)