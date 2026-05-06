#!/usr/bin/env python3
r'''
scrapling_reddit_workflow.py — Free-Route Reddit Signal Crawler
==============================================================
Fetches trading signal candidates from Reddit via JSON API.
Ticker extraction: $TICKER format AND naked ticker patterns (AMD, BTC, etc.)

Usage:
  python stealth-web-automation/scrapling_reddit_workflow.py
  python stealth-web-automation/scrapling_reddit_workflow.py --sub crypto_stocks
  python stealth-web-automation/scrapling_reddit_workflow.py --dry
'''

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

import requests

# ------------------------------------------------------------------
# Config
# ------------------------------------------------------------------
REPO = Path(__file__).resolve().parent.parent
OUTPUT_REDDIT   = REPO / 'alpha_engine' / 'data' / 'reddit_picks.json'
OUTPUT_EMITTER  = REPO / 'alpha_engine' / 'data' / 'tradingagents_picks.json'

# Subreddits and their signal types
SUBREDDITS = {
    'wallstreetbets': {
        'url': 'https://old.reddit.com/r/wallstreetbets/hot.json',
        'signal_type': 'meme_stock_picks',
        'min_score': 500,
    },
    'cryptocurrency': {
        'url': 'https://old.reddit.com/r/cryptocurrency/hot.json',
        'signal_type': 'crypto_picks',
        'min_score': 200,
    },
    'stocks': {
        'url': 'https://old.reddit.com/r/stocks/hot.json',
        'signal_type': 'equity_picks',
        'min_score': 200,
    },
    'investing': {
        'url': 'https://old.reddit.com/r/investing/hot.json',
        'signal_type': 'macro_picks',
        'min_score': 100,
    },
}

USER_AGENT = 'signal-crawler/1.0 (reddit-research)'
LIMIT_PER_SUB = 15

# ------------------------------------------------------------------
# Ticker extraction — catches both $TICKER and naked tickers
# ------------------------------------------------------------------

# Explicit $TICKER format
# r'\$' = backslash-dollar (literal $); r'\\$' would be wrong (literal \ then $)
DOLLAR_TICKER_RE = re.compile(r'\$([A-Z]{2,6})\b')

# Naked tickers: common crypto + stock tickers that appear as
# standalone words near signal keywords
CRYPTO_TICKERS = frozenset({
    'BTC', 'ETH', 'SOL', 'DOGE', 'XRP', 'ADA', 'AVAX', 'DOT', 'LINK',
    'MATIC', 'UNI', 'AAVE', 'MKR', 'SNX', 'CRV', 'LDO', 'APE', 'SAND',
    'MANA', 'AXS', 'ENJ', 'GALA', 'IMX', 'ARB', 'OP', 'INJ', 'TIA',
    'SEI', 'NEAR', 'FIL', 'APT', 'SUI', 'STX', 'IMX', 'ZEC', 'XMR',
    'XLM', 'ALGO', 'VET', 'HBAR', 'ICP', 'NEAR', 'KAS', 'PEPE', 'SHIB',
    'WIF', 'BONK', 'FLOKI', 'TRUMP', 'MELANIA', 'RENDER', 'TAO', 'POL',
    'EIGEN', 'JUP', 'W', 'V', 'VIRTUAL', 'IO', 'AIDOGE', 'PNUT',
})

# Common stock tickers (2-4 letter symbols)
STOCK_TICKERS = frozenset({
    'AMD', 'NVDA', 'TSLA', 'AAPL', 'MSFT', 'GOOGL', 'META', 'AMZN',
    'NFLX', 'PLTR', 'GME', 'AMC', 'SOFI', 'RIVN', 'LCID', 'NIO',
    'INTC', 'QCOM', 'TXN', 'AVGO', 'MU', 'LRCX', 'ASML', 'PYPL',
    'SQ', 'HOOD', 'COIN', 'MSTR', 'RBLX', 'SNOW', 'DDOG', 'NET',
    'SMCI', 'DELL', 'HPQ', 'HPE', 'NOK', 'RIM', 'RIVN', 'F', 'GM',
    'TMC', 'CRWD', 'ZS', 'OKTA', 'PANW', 'SPLK', 'NOW', 'TEAM',
})

# Signal keywords near which naked tickers appear
SIGNAL_KEYWORDS = frozenset({
    # Directional
    'bullish', 'bearish', 'long', 'short', 'buy', 'sell', 'call', 'put',
    'breakout', 'breakdown', 'moon', 'pump', 'dump', 'squeeze', 'rip',
    'dump', 'rally', 'surge', 'spike', 'crush', 'rocket', 'sky',
    # Fundamentals
    'earnings', 'revenue', 'profit', 'guidance', 'beat', 'miss',
    'upgrade', 'downgrade', 'target', 'price', 'valuation',
    # Momentum
    'up', 'down', 'higher', 'lower', 'gap', ' ATH', 'ATL', 'high', 'low',
})

# Context window: if a ticker appears within N words of a signal keyword, it's a signal
CONTEXT_WINDOW = 5

# Combined ticker set
ALL_TICKERS = CRYPTO_TICKERS | STOCK_TICKERS

# Regex for naked ticker: word boundary, upper-case 1-6 chars, not common English
NAKED_TICKER_RE = re.compile(
    r'\b([A-Z]{2,6})\b',
    re.IGNORECASE  # will check against ALL_TICKERS (uppercase)
)

# Common words that look like tickers but aren't
EXCLUDED_WORDS = frozenset({
    'THE', 'AND', 'FOR', 'ARE', 'BUT', 'NOT', 'YOU', 'ALL', 'CAN', 'HAD',
    'HER', 'WAS', 'ONE', 'OUR', 'OUT', 'DAY', 'GET', 'HAS', 'HIM', 'HIS',
    'HOW', 'ITS', 'MAY', 'NEW', 'NOW', 'OLD', 'SEE', 'WAY', 'WHO', 'DID',
    'BOY', 'DID', 'GET', 'GOT', 'USA', 'UK', 'EU', 'UN', 'US', 'CEO', 'CTO',
    'IPO', 'ETF', 'SEC', 'FDA', 'FTC', 'DOJ', 'IRS', 'FIN', 'NYSE', 'NASDAQ',
    'DOW', 'S&P', 'GDP', 'CPI', 'PPI', 'FED', 'ECB', 'BOE', 'JPY', 'EUR',
    'USD', 'GBP', 'AUD', 'CAD', 'CHF', 'CNY', 'HKD', 'NZD', 'RUB', 'BRL',
    'RMB', 'INR', 'KRW', 'SGD', 'HKD', 'MXN', 'ZAR', 'TRY', 'SEK', 'NOK',
    'DKK', 'PLN', 'CZK', 'HUF', 'RON', 'BGN', 'HRK', 'RSD', 'RON',
    'LTO', 'SHO', 'NOW', 'TBA', 'TBD', 'EST', 'PST', 'CST', 'EDT',
    'USA', 'UK', 'AUS', 'CAN', 'JPN', 'CHN', 'IND', 'BRA', 'MEX', 'RUS',
    'LLC', 'INC', 'LTD', 'PLC', 'AG', 'SA', 'NV', 'LP', 'LLP', 'GP',
    'HODL', 'DIAMOND', 'DIAMONDS', 'YOLO', 'RH', 'FOMO', 'SQUEEZE',
})


def extract_tickers(title: str, selftext: str = '') -> list:
    '''Extract $TICKER and naked tickers near signal keywords.'''
    text = f'{title} {selftext}'.upper()
    found = set()

    # 1. $TICKER format (highest confidence)
    for m in DOLLAR_TICKER_RE.finditer(text):
        t = m.group(1).upper()
        if t not in EXCLUDED_WORDS and len(t) >= 2:
            found.add(t)

    # 2. Naked ticker near signal keywords
    # Split into words, find ticker-adjacent keywords
    words = re.split(r'\\W+', text)
    for i, word in enumerate(words):
        if word not in ALL_TICKERS:
            continue
        if word in EXCLUDED_WORDS:
            continue
        # Check context window around the ticker
        start = max(0, i - CONTEXT_WINDOW)
        end   = min(len(words), i + CONTEXT_WINDOW + 1)
        context = ' '.join(words[start:end])
        if any(kw.upper() in context for kw in SIGNAL_KEYWORDS):
            found.add(word)

    return sorted(found)


def fetch_subreddit(sub_name: str, cfg: dict, limit: int = LIMIT_PER_SUB) -> list:
    '''Fetch hot posts from a subreddit via Reddit JSON API.'''
    headers = {
        'User-Agent': USER_AGENT,
        'Accept': 'application/json',
    }
    params = {'limit': limit}
    picks = []
    try:
        resp = requests.get(cfg['url'], headers=headers, params=params, timeout=20)
        if resp.status_code != 200:
            print(f'  [{sub_name}] HTTP {resp.status_code} — skipping')
            return picks
        data = resp.json()
        posts = data.get('data', {}).get('children', [])
        for p in posts:
            d = p.get('data', {})
            score     = d.get('score', 0)
            num_c     = d.get('num_comments', 0)
            title     = d.get('title', '')
            selftext  = d.get('selftext', '')
            url       = d.get('url', '')
            created   = d.get('created_utc', 0)
            subreddit = d.get('subreddit', sub_name)

            if score < cfg.get('min_score', 100):
                continue

            tickers = extract_tickers(title, selftext)
            if not tickers:  # Only keep posts with detectable tickers
                continue

            picks.append({
                'title':        title,
                'url':          url,
                'selftext':     selftext[:500] if selftext else '',
                'score':        score,
                'num_comments': num_c,
                'created_utc':  created,
                'tickers':      tickers,
                'subreddit':    subreddit,
                'signal_type':  cfg['signal_type'],
            })
    except Exception as e:
        print(f'  [{sub_name}] Error: {e}')
    return picks


def write_json(path: Path, data: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', encoding='utf-8', errors='replace') as f:
        json.dump(data, f, indent=2, default=str)


def main(sub_filter: str = None, dry: bool = False):
    all_picks = []
    now = datetime.now(timezone.utc).isoformat()

    subs = {sub_filter: SUBREDDITS[sub_filter]} if sub_filter and sub_filter in SUBREDDITS else SUBREDDITS

    print(f'[reddit-crawl] Starting crawl of {len(subs)} subreddit(s) ...')
    for sub_name, cfg in subs.items():
        print(f'  Fetching r/{sub_name} ...')
        picks = fetch_subreddit(sub_name, cfg)
        print(f'    {len(picks)} signal picks found')
        all_picks.extend(picks)

    reddit_payload = {
        'generated_at': now,
        'source': 'reddit_free_route',
        'subreddits_crawled': list(subs.keys()),
        'total_picks': len(all_picks),
        'picks': all_picks,
    }
    emitter_payload = {
        'generated_at': now,
        'source': 'reddit_free_route',
        'picks': all_picks,
    }

    if dry:
        print(f'[reddit-crawl] DRY RUN — would write {len(all_picks)} picks')
        for p in all_picks[:5]:
            print(f'  [{p["score"]}pts] tickers={p["tickers"]} — {p["title"][:60]}')
        return

    write_json(OUTPUT_REDDIT, reddit_payload)
    write_json(OUTPUT_EMITTER, emitter_payload)
    print(f'[reddit-crawl] Wrote {len(all_picks)} picks → {OUTPUT_REDDIT.name} + emitter')


if __name__ == '__main__':
    dry = '--dry' in __import__('sys').argv
    sub = None
    for arg in __import__('sys').argv[1:]:
        if not arg.startswith('--'):
            sub = arg
    main(sub_filter=sub, dry=dry)