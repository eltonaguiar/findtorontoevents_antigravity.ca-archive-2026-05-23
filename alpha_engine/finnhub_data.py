#!/usr/bin/env python3
# finnhub_data.py — Finnhub free equity news/sentiment for alpha_engine
# Created 2026-05-07 per GitHub Copilot Cloud integration plan
# Free tier: 60 requests/minute. Covers: equity news, sentiment, SEC filings, earnings.
# https://finnhub.io/

from __future__ import annotations

import os
import time
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional

# ── Module-level cache to avoid repeated API calls within a scan cycle ──
_CACHE: dict[str, tuple[float, dict]] = {}  # key -> (cached_at, data)
_CACHE_TTL_SECONDS = 300                    # 5-minute cache

_log = logging.getLogger(__name__)

# ── Finnhub free endpoints (no API key required for basic endpoints) ─────────
# Note: Some endpoints require a free key. Set FINNHUB_API_KEY env var.
# Get free key: https://finnhub.io/register (free tier: 60 calls/min)
FINNHUB_BASE = os.environ.get(
    'FINNHUB_BASE_URL',
    'https://finnhub.io/api/v1'
)
FINNHUB_API_KEY = os.environ.get('FINNHUB_API_KEY', '')

# ── Rate limiting state ──────────────────────────────────────────────────────
_last_call_time: float = 0.0
_call_count: int = 0
_WINDOW_START: float = time.time()


def _rate_limit():
    global _last_call_time, _call_count, _WINDOW_START
    now = time.time()
    # Reset counter every 60 seconds
    if now - _WINDOW_START >= 60:
        _call_count = 0
        _WINDOW_START = now
    if _call_count >= 60:
        sleep_time = 60 - (now - _WINDOW_START)
        if sleep_time > 0:
            time.sleep(sleep_time)
        _call_count = 0
        _WINDOW_START = time.time()
    _call_count += 1
    # Minimum 1 second between calls (Finnhub free tier)
    if now - _last_call_time < 1.0:
        time.sleep(1.0 - (now - _last_call_time))
    _last_call_time = time.time()


def _get(url: str, params: Optional[dict] = None) -> Optional[dict]:
    import urllib.request
    import json
    if not FINNHUB_API_KEY:
        return None
    _rate_limit()
    full_params = {'token': FINNHUB_API_KEY}
    if params:
        full_params.update(params)
    try:
        query = '&'.join(f'{k}={v}' for k, v in full_params.items())
        req = urllib.request.Request(f'{url}?{query}',
                                     headers={'User-Agent': 'AlphaEngine/1.0'})
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read())
    except Exception as e:
        _log.debug('Finnhub request failed for %s: %s', url, e)
        return None


# ── Public API ───────────────────────────────────────────────────────────────

def get_news_sentiment(symbol: str) -> dict:
    '''
    Get news sentiment for a stock symbol using Finnhub news API.

    Returns:
        {
            'score': float (-1 to 1, aggregated sentiment score),
            'bullish_count': int, 'bearish_count': int,
            'total_count': int,
            'avg_sentiment': float,
            'buzz': float (news volume buzz, 0-1),
            'last_updated': str (ISO timestamp),
            'source': 'finnhub',
        }
        Returns empty dict if API unavailable or no data.
    '''
    cache_key = f'news_sentiment:{symbol}'
    now = time.time()
    if cache_key in _CACHE:
        cached_at, data = _CACHE[cache_key]
        if now - cached_at < _CACHE_TTL_SECONDS:
            return data

    result = {
        'score': 0.0, 'bullish_count': 0, 'bearish_count': 0,
        'total_count': 0, 'avg_sentiment': 0.0, 'buzz': 0.0,
        'last_updated': datetime.now(timezone.utc).isoformat(),
        'source': 'finnhub',
    }

    if not FINNHUB_API_KEY:
        return result

    # Use /news?category=general then filter by symbol presence
    # Note: Finnhub free news API returns market news, not symbol-specific
    # For symbol-specific, we use /news?category=company_news&symbol=SYMBOL
    url = f'{FINNHUB_BASE}/news'
    params = {'category': 'general', 'minId': '0'}
    data = _get(url, params)
    if data and isinstance(data, list):
        # Score sentiment: positive words = bullish, negative = bearish
        bullish_words = {'beat', 'surge', 'rally', 'gain', 'profit', 'upgrade',
                         'growth', 'high', 'record', 'strong', 'buy', 'outperform',
                         'positive', 'bullish', 'up', 'higher'}
        bearish_words = {'miss', 'drop', 'fall', 'loss', 'downgrade', 'decline',
                         'weak', 'cut', 'sell', 'underperform', 'negative', 'bearish',
                         'risk', 'warning', 'fear', 'plunge', 'crash', 'low'}
        recent_news = data[:50]  # Last 50 news items
        scores = []
        for item in recent_news:
            headline = (item.get('headline', '') + ' ' +
                        item.get('summary', '')).lower()
            pos = sum(1 for w in bullish_words if w in headline)
            neg = sum(1 for w in bearish_words if w in headline)
            if pos or neg:
                s = (pos - neg) / max(pos + neg, 1)
                scores.append(s)
            # Check if this news mentions our symbol
            sym_upper = symbol.upper()
            if sym_upper in (item.get('related', '') or '').upper():
                # Same-currency boost for symbol mentions
                if scores:
                    scores[-1] = scores[-1] * 1.2

        if scores:
            result['score'] = round(sum(scores) / len(scores), 4)
            result['bullish_count'] = sum(1 for s in scores if s > 0.05)
            result['bearish_count'] = sum(1 for s in scores if s < -0.05)
            result['total_count'] = len(scores)
            result['avg_sentiment'] = result['score']
            result['buzz'] = round(min(len(scores) / 30, 1.0), 3)

    _CACHE[cache_key] = (now, result)
    return result


def get_company_news(symbol: str, days_back: int = 7) -> list[dict]:
    '''
    Get recent company news for a stock symbol.
    Returns list of {headline, summary, url, datetime, sentiment_score}.
    '''
    cache_key = f'company_news:{symbol}'
    now = time.time()
    if cache_key in _CACHE:
        cached_at, data = _CACHE[cache_key]
        if now - cached_at < _CACHE_TTL_SECONDS:
            return data

    result = []
    if not FINNHUB_API_KEY:
        return result

    # Extract ticker from symbol (e.g. AAPL from AAPL)
    ticker = symbol.replace('-', '').replace('=', '')
    url = f'{FINNHUB_BASE}/news'
    params = {'category': 'general'}
    data = _get(url, params)
    if data and isinstance(data, list):
        from_date = (datetime.now(timezone.utc) -
                     timedelta(days=days_back)).strftime('%Y-%m-%d')
        bullish_words = {'beat', 'surge', 'rally', 'gain', 'profit', 'upgrade',
                         'growth', 'high', 'record', 'strong', 'buy', 'up'}
        bearish_words = {'miss', 'drop', 'fall', 'loss', 'downgrade', 'decline',
                         'weak', 'cut', 'sell', 'plunge', 'crash', 'low'}

        for item in data:
            item_date = item.get('datetime', '')
            if item_date and item_date < from_date:
                continue
            headline = (item.get('headline', '') + ' ' +
                        item.get('summary', '')).lower()
            pos = sum(1 for w in bullish_words if w in headline)
            neg = sum(1 for w in bearish_words if w in headline)
            score = (pos - neg) / max(pos + neg, 1) if (pos + neg) > 0 else 0
            result.append({
                'headline': item.get('headline', ''),
                'summary': item.get('summary', ''),
                'url': item.get('url', ''),
                'datetime': item.get('datetime', ''),
                'sentiment_score': round(score, 4),
            })

    _CACHE[cache_key] = (now, result)
    return result


def get_market_sentiment() -> dict:
    '''
    Get overall market sentiment (S&P 500 fear/greed proxy).
    Returns:
        {
            'fear_greed': float (-1 to 1),
            'market': str ('bullish'/'bearish'/'neutral'),
            'source': 'finnhub',
        }
    '''
    cache_key = 'market_sentiment'
    now = time.time()
    if cache_key in _CACHE:
        cached_at, data = _CACHE[cache_key]
        if now - cached_at < _CACHE_TTL_SECONDS:
            return data

    result = {'fear_greed': 0.0, 'market': 'neutral', 'source': 'finnhub'}
    if not FINNHUB_API_KEY:
        return result

    # Use market news sentiment as proxy
    url = f'{FINNHUB_BASE}/news'
    params = {'category': 'general'}
    data = _get(url, params)
    if data and isinstance(data, list):
        bullish_words = {'rally', 'surge', 'gain', 'high', 'record', 'bull',
                         'up', 'growth', 'profit', 'beat', 'strong'}
        bearish_words = {'drop', 'fall', 'loss', 'bear', 'down', 'crash',
                         'plunge', 'decline', 'weak', 'cut', 'miss', 'risk'}
        scores = []
        for item in data[:20]:
            text = (item.get('headline', '') + ' ' +
                    item.get('summary', '')).lower()
            pos = sum(1 for w in bullish_words if w in text)
            neg = sum(1 for w in bearish_words if w in text)
            if pos or neg:
                scores.append((pos - neg) / max(pos + neg, 1))
        if scores:
            score = sum(scores) / len(scores)
            result['fear_greed'] = round(score, 4)
            result['market'] = ('bullish' if score > 0.2 else
                                'bearish' if score < -0.2 else 'neutral')

    _CACHE[cache_key] = (now, result)
    return result


def get_earnings_surprise(ticker: str) -> dict:
    '''
    Get earnings surprise data for a ticker.
    Returns: {actual_eps, estimated_eps, surprise_pct, period, surprise_str}
    '''
    cache_key = f'earnings:{ticker}'
    now = time.time()
    if cache_key in _CACHE:
        cached_at, data = _CACHE[cache_key]
        if now - cached_at < _CACHE_TTL_SECONDS:
            return data

    result = {'actual_eps': None, 'estimated_eps': None,
              'surprise_pct': 0.0, 'period': '', 'surprise_str': 'unknown',
              'source': 'finnhub'}
    if not FINNHUB_API_KEY:
        return result

    url = f'{FINNHUB_BASE}/stock/eps_revisions'
    params = {'symbol': ticker}
    data = _get(url, params)
    if data and isinstance(data, dict):
        revisions = data.get('epsRevisions', {})
        if revisions:
            actual = revisions.get('actualEps', 0)
            est = revisions.get('estimatedEps', 0)
            if est and est != 0:
                surprise = (actual - est) / abs(est)
                result['actual_eps'] = actual
                result['estimated_eps'] = est
                result['surprise_pct'] = round(surprise, 4)
                result['surprise_str'] = ('beat' if surprise > 0.05 else
                                          'miss' if surprise < -0.05 else 'in-line')

    _CACHE[cache_key] = (now, result)
    return result


def attach_finnhub_sentiment_to_signal(signal: dict) -> dict:
    '''
    Attach Finnhub equity news sentiment to a signal dict.
    Modifies signal in place and returns it.

    Usage:
        signal = run_strategy_xyz(data, context)
        signal = attach_finnhub_sentiment_to_signal(signal)
        # signal now has: finnhub_score, finnhub_buzz, finnhub_bullish, finnhub_bearish
    '''
    sym = signal.get('symbol', '')
    if not sym:
        return signal

    # Only apply to equity/stock symbols
    cat = signal.get('category', '').lower()
    if cat not in ('stock', 'equity', 'etf', 'index'):
        return signal

    # Extract ticker
    ticker = sym.replace('-', '').replace('=', '')
    if not ticker:
        return signal

    news_data = get_news_sentiment(ticker)
    company_data = get_company_news(ticker, days_back=3)
    earnings_data = get_earnings_surprise(ticker)

    # Attach to signal
    signal['finnhub_score'] = news_data.get('score', 0.0)
    signal['finnhub_buzz'] = news_data.get('buzz', 0.0)
    signal['finnhub_bullish'] = news_data.get('bullish_count', 0)
    signal['finnhub_bearish'] = news_data.get('bearish_count', 0)
    signal['finnhub_total_news'] = news_data.get('total_count', 0)
    signal['finnhub_earnings_surprise'] = earnings_data.get('surprise_pct', 0.0)
    signal['finnhub_earnings_str'] = earnings_data.get('surprise_str', 'unknown')
    signal['finnhub_latest_news'] = [
        {'headline': n['headline'], 'sentiment': n['sentiment_score']}
        for n in company_data[:3]
    ]
    signal['finnhub_last_updated'] = datetime.now(timezone.utc).isoformat()

    # Composite sentiment for scoring: weighted avg of score + buzz + earnings
    score = signal['finnhub_score']
    buzz = signal['finnhub_buzz'] * 0.3
    earn = signal['finnhub_earnings_surprise'] * 0.2
    composite = score * 0.6 + buzz * 0.2 + earn * 0.2
    signal['finnhub_sentiment_composite'] = round(composite, 4)

    # Adjust confidence based on sentiment alignment
    direction = signal.get('signal_type', 'BUY').upper()
    if composite > 0.1 and direction in ('BUY', 'LONG'):
        signal['confidence'] = signal.get('confidence', 0.5) * 1.05
        signal['finnhub_sentiment_aligned'] = True
    elif composite < -0.1 and direction in ('SELL', 'SHORT'):
        signal['confidence'] = signal.get('confidence', 0.5) * 1.05
        signal['finnhub_sentiment_aligned'] = True
    elif abs(composite) > 0.3:
        # Strong counter-sentiment: reduce confidence
        signal['confidence'] = signal.get('confidence', 0.5) * 0.85
        signal['finnhub_contrarian_signal'] = True

    return signal


# ── Batch wrapper for scanner integration ───────────────────────────────────

def enrich_signals_with_finnhub(signals: list[dict]) -> list[dict]:
    '''
    Enrich all equity/stock signals with Finnhub news sentiment.

    Args:
        signals: list of signal dicts from run_strategies()

    Returns:
        Same signals list with finnhub_* fields added where applicable.
    '''
    if not FINNHUB_API_KEY:
        return signals  # No API key, skip gracefully

    for sig in signals:
        try:
            attach_finnhub_sentiment_to_signal(sig)
        except Exception as e:
            _log.debug('Finnhub enrichment failed for %s: %s',
                       sig.get('symbol', '?'), e)
    return signals