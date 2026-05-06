#!/usr/bin/env python3
# coinglass_data.py — Coinglass free derivatives data for alpha_engine
# Created 2026-05-07 per GitHub Copilot Cloud integration plan
# Free tier: funding rates, liquidation heatmaps, open interest (no key required for basic)
# https://www.coinglass.com/

from __future__ import annotations

import os
import time
import logging
from datetime import datetime, timezone
from typing import Optional

# ── Module-level cache ───────────────────────────────────────────────────────
_CACHE: dict[str, tuple[float, dict]] = {}
_CACHE_TTL_SECONDS = 180          # 3-minute cache (funding rates update every 8h)

_log = logging.getLogger(__name__)

# ── Coinglass public API (no key required for basic endpoints) ───────────────
COINGLASS_BASE = os.environ.get(
    'COINGLASS_BASE_URL',
    'https://open-api.coinglass.com/public/api/v1'
)
COINGLASS_API_KEY = os.environ.get('COINGLASS_API_KEY', '')


def _get(url: str, params: Optional[dict] = None) -> Optional[dict]:
    import urllib.request
    import json
    headers = {'User-Agent': 'AlphaEngine/1.0'}
    if COINGLASS_API_KEY:
        headers['coinglass公主'] = COINGLASS_API_KEY
    query = ''
    if params:
        query = '&'.join(f'{k}={v}' for k, v in params.items())
        if query:
            query = '?' + query
    try:
        req = urllib.request.Request(f'{url}{query}', headers=headers)
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read())
    except Exception as e:
        _log.debug('Coinglass request failed for %s: %s', url, e)
        return None


# ── Public API ───────────────────────────────────────────────────────────────

def get_funding_rates(symbol: Optional[str] = None) -> dict:
    '''
    Get current funding rates for crypto perpetual futures.

    Args:
        symbol: Optional Binance-style symbol (e.g. 'BTCUSDT').
                If None, returns all top symbols.

    Returns:
        Dict keyed by symbol (e.g. 'BTCUSDT') with:
        {
            'symbol': str,
            'funding_rate': float (e.g. 0.0001 = 0.01% per 8h),
            'mark_price': float,
            'next_funding_time': str (ISO),
            'predicted_rate': float (next funding rate estimate),
            'rate_8h_ago': float,
            'rate_direction': str ('positive'/'negative'/'neutral'),
            'regime': str ('extreme_long'/'extreme_short'/'normal'),
            'source': 'coinglass',
        }
        Returns empty dict if API unavailable.
    '''
    cache_key = 'funding_rate:' + (symbol if symbol else 'all')
    now = time.time()
    if cache_key in _CACHE:
        cached_at, data = _CACHE[cache_key]
        if now - cached_at < _CACHE_TTL_SECONDS:
            return data

    result = {}
    url = f'{COINGLASS_BASE}/fundingRate'
    params = {}
    data = _get(url, params)
    if data and isinstance(data, dict):
        items = data.get('data', []) or data
        if isinstance(items, dict):
            items = [items]
        for item in items:
            sym = item.get('symbol', '')
            if not sym:
                continue
            # Normalize symbol (Coinglass sometimes uses different format)
            # Keep as-is for now
            rate = item.get('fundingRateRate', 0)
            if rate is None:
                rate = 0
            try:
                rate = float(rate)
            except (ValueError, TypeError):
                rate = 0

            # Regime classification based on funding rate magnitude
            if rate > 0.01:        # > 1% per 8h = extreme long
                regime = 'extreme_long'
            elif rate < -0.01:     # < -1% = extreme short
                regime = 'extreme_short'
            else:
                regime = 'normal'

            direction = ('positive' if rate > 0.0005 else
                         'negative' if rate < -0.0005 else 'neutral')

            result[sym] = {
                'symbol': sym,
                'funding_rate': round(rate, 6),
                'mark_price': item.get('markPrice', item.get('mark_price', 0)),
                'next_funding_time': item.get('nextFundingTime', ''),
                'predicted_rate': item.get('predictedFundingRateRate', 0),
                'rate_8h_ago': item.get('fundingRateBasic', rate),
                'rate_direction': direction,
                'regime': regime,
                'source': 'coinglass',
                'last_updated': datetime.now(timezone.utc).isoformat(),
            }

    # Filter by symbol if specified
    if symbol:
        result = {k: v for k, v in result.items()
                  if symbol.upper() in k.upper() or
                     k.upper().replace('USDT', '') == symbol.upper().replace('USDT', '')}
        if not result:
            # Try direct Binance API fallback
            result = _get_funding_from_binance(symbol)

    _CACHE[cache_key] = (now, result)
    return result


def _get_funding_from_binance(symbol: str) -> dict:
    '''Direct Binance API fallback for funding rates.'''
    import urllib.request
    import json

    try:
        url = f'https://fapi.binance.com/fapi/v1/fundingRate?symbol={symbol.upper()}&limit=1'
        req = urllib.request.Request(url, headers={'User-Agent': 'AlphaEngine/1.0'})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read())
        if data:
            item = data[0]
            rate = float(item.get('fundingRate', 0))
            direction = ('positive' if rate > 0.0005 else
                         'negative' if rate < -0.0005 else 'neutral')
            regime = ('extreme_long' if rate > 0.01 else
                      'extreme_short' if rate < -0.01 else 'normal')
            return {symbol.upper(): {
                'symbol': symbol.upper(),
                'funding_rate': rate,
                'next_funding_time': datetime.fromtimestamp(
                    int(item.get('fundingTime', 0)) / 1000,
                    tz=timezone.utc).isoformat() if item.get('fundingTime') else '',
                'rate_direction': direction,
                'regime': regime,
                'source': 'binance_fallback',
                'last_updated': datetime.now(timezone.utc).isoformat(),
            }}
    except Exception:
        pass
    return {}


def get_top_liquidations(limit: int = 50, timeframe: str = '1h') -> dict:
    '''
    Get top liquidations (long/short squeeze events) across exchanges.

    Args:
        limit: Maximum number of liquidation events to return.
        timeframe: '1h', '4h', '12h', '24h' — liquidation window.

    Returns:
        {
            'total_liquidations': int,
            'long_liquidations': int, 'short_liquidations': int,
            'total_volume_usd': float,
            'top_coins': [{symbol, side, volume_usd, price, time}, ...],
            'liquidation_heat': float (0-1 scale, 1=extreme),
            'source': 'coinglass',
        }
    '''
    cache_key = f'liquidations:{timeframe}'
    now = time.time()
    if cache_key in _CACHE:
        cached_at, data = _CACHE[cache_key]
        if now - cached_at < _CACHE_TTL_SECONDS:
            return data

    result = {
        'total_liquidations': 0, 'long_liquidations': 0,
        'short_liquidations': 0, 'total_volume_usd': 0.0,
        'top_coins': [], 'liquidation_heat': 0.0,
        'source': 'coinglass',
        'last_updated': datetime.now(timezone.utc).isoformat(),
    }

    # Try Coinglass liquidation API
    url = f'{COINGLASS_BASE}/liquidations'
    params = {'type': timeframe}
    data = _get(url, params)
    if data and isinstance(data, dict):
        items = data.get('data', []) or data
        if isinstance(items, dict):
            items = [items]

        total_vol = 0.0
        long_cnt = 0
        short_cnt = 0
        top_coins = []

        for item in items[:limit]:
            vol = item.get('volume', item.get('volumeUsd', 0))
            try:
                vol = float(vol)
            except (ValueError, TypeError):
                vol = 0
            side = item.get('side', item.get('type', 'unknown')).lower()
            if 'long' in side or 'buy' in side:
                long_cnt += 1
            elif 'short' in side or 'sell' in side:
                short_cnt += 1

            total_vol += vol
            top_coins.append({
                'symbol': item.get('symbol', item.get('coin', '')),
                'side': side,
                'volume_usd': round(vol, 2),
                'price': item.get('price', 0),
                'time': item.get('time', item.get('timestamp', '')),
            })

        result['total_liquidations'] = len(items)
        result['long_liquidations'] = long_cnt
        result['short_liquidations'] = short_cnt
        result['total_volume_usd'] = round(total_vol, 2)
        result['top_coins'] = top_coins

        # Liquidation heat: fraction of liquidations that are extreme (>100k USD)
        extreme_count = sum(1 for c in top_coins if c['volume_usd'] > 100_000)
        result['liquidation_heat'] = round(
            min(extreme_count / max(len(top_coins), 1), 1.0), 3)

    _CACHE[cache_key] = (now, result)
    return result


def get_open_interest(symbol: Optional[str] = None) -> dict:
    '''
    Get open interest data for crypto perpetual futures.

    Args:
        symbol: Optional Binance-style symbol (e.g. 'BTCUSDT').
                If None, returns all top symbols.

    Returns:
        Dict keyed by symbol with:
        {
            'symbol': str,
            'open_interest_usd': float,
            'oi_change_24h_pct': float,
            'oi_direction': str ('increasing'/'decreasing'/'stable'),
            'source': 'coinglass',
        }
    '''
    cache_key = 'open_interest:' + (symbol if symbol else 'all')
    now = time.time()
    if cache_key in _CACHE:
        cached_at, data = _CACHE[cache_key]
        if now - cached_at < _CACHE_TTL_SECONDS:
            return data

    result = {}
    url = f'{COINGLASS_BASE}/openInterest'
    params = {}
    data = _get(url, params)
    if data and isinstance(data, dict):
        items = data.get('data', []) or data
        if isinstance(items, dict):
            items = [items]
        for item in items:
            sym = item.get('symbol', '')
            if not sym:
                continue
            oi = item.get('openInterest', item.get('oi', 0))
            try:
                oi = float(oi)
            except (ValueError, TypeError):
                oi = 0
            change_24h = item.get('oiChange24h', item.get('oiChange', 0))
            try:
                change_24h = float(change_24h)
            except (ValueError, TypeError):
                change_24h = 0

            direction = ('increasing' if change_24h > 5 else
                         'decreasing' if change_24h < -5 else 'stable')

            result[sym] = {
                'symbol': sym,
                'open_interest_usd': round(oi, 2),
                'oi_change_24h_pct': round(change_24h, 3),
                'oi_direction': direction,
                'source': 'coinglass',
                'last_updated': datetime.now(timezone.utc).isoformat(),
            }

    # Filter by symbol
    if symbol:
        result = {k: v for k, v in result.items()
                  if symbol.upper() in k.upper() or
                     k.upper().replace('USDT', '') == symbol.upper().replace('USDT', '')}

    _CACHE[cache_key] = (now, result)
    return result


def get_funding_extreme_signals(symbols: list[str]) -> dict[str, dict]:
    '''
    Get funding rate regime signals for multiple symbols.
    Used by the production scanner to gate extreme funding rate strategies.

    Returns:
        {symbol: {
            'funding_rate': float,
            'regime': str,
            'signal': str ('long_squeeze'/'short_squeeze'/'normal'),
            'edge_score': float (-1 to 1),
            'rationale': str,
        }}
    '''
    results = {}
    all_funding = get_funding_rates()

    for sym in symbols:
        sym_upper = sym.upper()
        # Match symbol
        match = None
        for key, data in all_funding.items():
            if sym_upper in key.upper() or key.upper().replace('USDT', '') == sym_upper.replace('USDT', ''):
                match = data
                break
        if not match:
            match = _get_funding_from_binance(sym_upper).get(sym_upper, {})

        if not match:
            continue

        rate = match.get('funding_rate', 0)
        regime = match.get('regime', 'normal')

        # Generate regime signal
        if rate > 0.015:       # > 1.5% per 8h: extreme long squeeze
            edge_score = -0.8  # Short squeeze likely (contrarian)
            signal = 'long_squeeze'
            rationale = f'Funding rate {rate*100:.2f}%/8h > 1.5%: likely long squeeze'
        elif rate > 0.005:     # > 0.5%: elevated long funding
            edge_score = -0.3
            signal = 'elevated_long'
            rationale = f'Funding rate {rate*100:.2f}%/8h elevated: long crowding risk'
        elif rate < -0.015:    # < -1.5%: extreme short squeeze
            edge_score = 0.8   # Long squeeze likely (contrarian)
            signal = 'short_squeeze'
            rationale = f'Funding rate {rate*100:.2f}%/8h < -1.5%: likely short squeeze'
        elif rate < -0.005:    # < -0.5%: elevated short funding
            edge_score = 0.3
            signal = 'elevated_short'
            rationale = f'Funding rate {rate*100:.2f}%/8h elevated: short crowding risk'
        else:
            edge_score = 0.0
            signal = 'normal'
            rationale = f'Funding rate {rate*100:.3f}%/8h: normal range'

        results[sym_upper] = {
            'symbol': sym_upper,
            'funding_rate': rate,
            'regime': regime,
            'signal': signal,
            'edge_score': round(edge_score, 4),
            'rationale': rationale,
            'next_funding_time': match.get('next_funding_time', ''),
            'source': match.get('source', 'coinglass'),
        }

    return results


# ── Batch wrapper for scanner integration ────────────────────────────────────

def enrich_signals_with_coinglass(signals: list[dict]) -> list[dict]:
    '''
    Enrich all crypto signals with Coinglass funding rates + liquidation data.

    Args:
        signals: list of signal dicts from run_strategies()

    Returns:
        Same signals list with coinglass_* fields added where applicable.
    '''
    # Get funding rates and liquidations once for the whole batch
    all_funding = get_funding_rates()
    liquidations = get_top_liquidations(limit=50, timeframe='1h')

    # Build top liquidation symbols set for quick lookup
    liq_symbols = {c['symbol'].upper() for c in liquidations.get('top_coins', [])}
    liq_heat = liquidations.get('liquidation_heat', 0)

    for sig in signals:
        try:
            sym = sig.get('symbol', '')
            cat = sig.get('category', '').lower()

            # Only apply to crypto symbols
            if cat not in ('crypto', 'meme', 'defi', 'l1', 'l2'):
                continue

            if not sym:
                continue

            sym_upper = sym.upper().replace('-', '').replace('=', '')

            # Attach funding rate data
            funding_match = None
            for key, data in all_funding.items():
                if sym_upper in key.upper() or key.upper().replace('USDT', '') == sym_upper:
                    funding_match = data
                    break

            if funding_match:
                sig['funding_rate'] = funding_match.get('funding_rate', 0)
                sig['funding_regime'] = funding_match.get('regime', 'normal')
                sig['funding_signal'] = _get_funding_signal_label(
                    funding_match.get('funding_rate', 0))
                sig['funding_edge_score'] = _get_funding_edge_score(
                    funding_match.get('funding_rate', 0))
                sig['next_funding_time'] = funding_match.get('next_funding_time', '')

            # Attach liquidation data
            is_top_liq = sym_upper in liq_symbols or any(
                sym_upper in k.upper() for k in liq_symbols)
            sig['liquidation_candidate'] = is_top_liq
            sig['market_liquidation_heat'] = liq_heat
            if is_top_liq:
                liq_info = next(
                    (c for c in liquidations.get('top_coins', [])
                     if sym_upper in c['symbol'].upper()), {})
                sig['liquidation_volume_usd'] = liq_info.get('volume_usd', 0)
                sig['liquidation_side'] = liq_info.get('side', 'unknown')

            # Adjust confidence based on funding regime alignment
            direction = sig.get('signal_type', 'BUY').upper()
            regime = sig.get('funding_regime', 'normal')
            edge = sig.get('funding_edge_score', 0)

            if regime == 'extreme_long' and direction in ('BUY', 'LONG'):
                sig['confidence'] = sig.get('confidence', 0.5) * 0.85
                sig['funding_contrarian'] = True
            elif regime == 'extreme_short' and direction in ('SELL', 'SHORT'):
                sig['confidence'] = sig.get('confidence', 0.5) * 0.85
                sig['funding_contrarian'] = True
            elif edge > 0.3:
                sig['confidence'] = sig.get('confidence', 0.5) * 1.1

            sig['coinglass_last_updated'] = datetime.now(timezone.utc).isoformat()

        except Exception as e:
            _log.debug('Coinglass enrichment failed for %s: %s',
                       sig.get('symbol', '?'), e)

    return signals


def _get_funding_signal_label(rate: float) -> str:
    if rate > 0.015:
        return 'extreme_long'
    elif rate > 0.005:
        return 'elevated_long'
    elif rate < -0.015:
        return 'extreme_short'
    elif rate < -0.005:
        return 'elevated_short'
    return 'normal'


def _get_funding_edge_score(rate: float) -> float:
    if rate > 0.015:
        return -0.8
    elif rate > 0.005:
        return -0.3
    elif rate < -0.015:
        return 0.8
    elif rate < -0.005:
        return 0.3
    return 0.0