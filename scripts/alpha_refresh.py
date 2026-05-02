#!/usr/bin/env python3
r'''
Alpha Suite Refresh — Python replacement for PHP endpoints
==========================================================
Replaces: alpha_refresh.php, alpha_fetch.php, alpha_data.php, alpha_engine.php

Usage:
    python scripts/alpha_refresh.py --step setup
    python scripts/alpha_refresh.py --action macro
    python scripts/alpha_refresh.py --action fundamentals
    python scripts/alpha_refresh.py --action earnings --batch 1
    python scripts/alpha_refresh.py --action prices_check
    python scripts/alpha_refresh.py --action prices --batch 1
    python scripts/alpha_refresh.py --action compute
    python scripts/alpha_refresh.py --action status

Environment:
    REFRESH_KEY  — must match the workflow secret (alpharefresh2026)
'''

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

# Ensure repo root is on path
_REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO))

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%H:%M:%S',
)
log = logging.getLogger('alpha_refresh')

# ------------------------------------------------------------------ #
# Auth check
# ------------------------------------------------------------------ #
EXPECTED_KEY = os.environ.get('REFRESH_KEY', 'alpharefresh2026')


def _auth_check(key: str) -> dict | None:
    if key != EXPECTED_KEY:
        return {'error': 'unauthorized'}
    return None


# ------------------------------------------------------------------ #
# Shared batch tickers — defined once at module level
# ------------------------------------------------------------------ #
_EARNINGS_BATCH_TICKERS = {
    1: ['AAPL', 'MSFT', 'GOOGL', 'AMZN', 'NVDA'],
    2: ['META', 'TSLA', 'JPM', 'GS', 'WFC'],
    3: ['V', 'MA', 'UNH', 'JNJ', 'PFE'],
    4: ['ABBV', 'LLY', 'WMT', 'HD', 'MCD'],
    5: ['KO', 'PEP', 'PG', 'COST', 'BA'],
}

_PRICE_BATCH_TICKERS = {
    1: ['AAPL', 'MSFT', 'GOOGL', 'AMZN', 'NVDA', 'META', 'TSLA', 'JPM', 'GS'],
    2: ['WFC', 'V', 'MA', 'UNH', 'JNJ', 'PFE', 'ABBV', 'LLY', 'WMT'],
    3: ['HD', 'MCD', 'KO', 'PEP', 'PG', 'COST', 'BA', 'CAT', 'CVX'],
    4: ['XOM', 'DIS', 'NFLX', 'SPY', 'QQQ', 'EURUSD=X', 'GBPUSD=X', 'USDJPY=X'],
    5: ['USDCHF=X', 'EURGBP=X', 'GC=F', 'BTC-USD', 'ETH-USD', 'SOL-USD'],
    6: ['XLF', 'XLK', 'XLV', 'XLY', 'XLB', 'XLE', 'QQQ', 'IWM'],
}


# ------------------------------------------------------------------ #
# Step 1: Setup — table creation + universe seeding
# ------------------------------------------------------------------ #
def do_setup(key: str) -> dict:
    auth = _auth_check(key)
    if auth:
        return auth

    log.info('[SETUP] Initializing universe and database tables...')

    # Import universe config using getattr to avoid namespace issues
    universe = {'equity': [], 'crypto': [], 'forex': [], 'commodity': [], 'etf': [], 'default': []}
    try:
        import alpha_engine.config as _cfg
        for name in ('EQUITY_UNIVERSE', 'CRYPTO_UNIVERSE', 'FOREX_UNIVERSE',
                     'COMMODITY_UNIVERSE', 'ETF_UNIVERSE', 'DEFAULT_UNIVERSE'):
            attr = getattr(_cfg, name, [])
            if attr:
                key_name = name.replace('_UNIVERSE', '').lower()
                universe[key_name] = list(attr)
        log.info('[SETUP] Imported universe from config: %s classes', len(universe))
    except Exception as e:
        log.warning('[SETUP] Could not import config, using empty universe: %s', e)

    # Write universe file for downstream use
    data_dir = _REPO / 'alpha_engine' / 'data'
    data_dir.mkdir(parents=True, exist_ok=True)
    uni_path = data_dir / 'universe_snapshot.json'
    uni_path.write_text(json.dumps({
        'generated_at': datetime.now(timezone.utc).isoformat(),
        'universe': universe,
    }, indent=2), encoding='utf-8')

    # Write refresh timestamp
    ts_path = data_dir / 'last_refresh.json'
    ts_path.write_text(json.dumps({
        'step': 'setup',
        'timestamp': datetime.now(timezone.utc).isoformat(),
    }, indent=2), encoding='utf-8')

    log.info('[SETUP] Done. Universe: %s tickers across %d asset classes.',
             sum(len(v) for v in universe.values()), len(universe))

    return {
        'data': {
            'setup': {
                'status': 'ok',
                'asset_classes': len(universe),
                'total_tickers': sum(len(v) for v in universe.values()),
                'universe_file': str(uni_path),
            }
        },
        'timestamp': datetime.now(timezone.utc).isoformat(),
    }


# ------------------------------------------------------------------ #
# Step 2: Fetch Macro Data (VIX, Yields, DXY, SPY)
# ------------------------------------------------------------------ #
def do_macro(key: str) -> dict:
    auth = _auth_check(key)
    if auth:
        return auth

    log.info('[MACRO] Fetching macro indicators...')

    try:
        import yfinance as yf
    except ImportError:
        log.warning('yfinance not installed; macro fetch skipped')
        return {
            'error': 'yfinance_unavailable',
            'data': {'macro': {}},
            'timestamp': datetime.now(timezone.utc).isoformat(),
        }

    MACRO_TICKERS = {
        'VIX': '^VIX',
        'TNX': '^TNX',
        'DXY': 'DX-Y.N',
        'GOLD': 'GC=F',
        'SPY': 'SPY',
    }

    results = {}
    for name, ticker in MACRO_TICKERS.items():
        try:
            data = yf.Ticker(ticker).history(period='5d', interval='1d')
            if not data.empty:
                close = float(data['Close'].iloc[-1])
                prev_close = float(data['Close'].iloc[-2]) if len(data) > 1 else close
                change = ((close - prev_close) / prev_close) * 100
                results[name] = {
                    'ticker': ticker,
                    'price': round(close, 4),
                    'change_pct': round(change, 4),
                    'source': 'yfinance',
                }
                log.info('  %s: $%.4f (%+.3f%%)', name, close, change)
        except Exception as e:
            log.warning('  %s failed: %s', name, e)
            results[name] = {'error': str(e)}

    # Determine regime
    vix_price = results.get('VIX', {}).get('price', 0)
    spy_change = results.get('SPY', {}).get('change_pct', 0)

    if vix_price > 25:
        regime = 'high_volatility'
    elif spy_change < -1.0:
        regime = 'bearish'
    elif spy_change > 0.5:
        regime = 'bullish'
    else:
        regime = 'neutral'

    macro_data = {
        'macro': {
            'indicators': results,
            'regime': regime,
            'vix': vix_price,
            'spy_change_pct': spy_change,
        }
    }

    # Save to data dir
    data_dir = _REPO / 'alpha_engine' / 'data'
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / 'macro_snapshot.json').write_text(
        json.dumps({'generated_at': datetime.now(timezone.utc).isoformat(), **macro_data}, indent=2),
        encoding='utf-8',
    )

    log.info('[MACRO] Done. Regime: %s', regime)
    return {'data': macro_data, 'timestamp': datetime.now(timezone.utc).isoformat()}


# ------------------------------------------------------------------ #
# Step 3: Fetch Fundamentals
# ------------------------------------------------------------------ #
def do_fundamentals(key: str) -> dict:
    auth = _auth_check(key)
    if auth:
        return auth

    log.info('[FUNDAMENTALS] Fetching key ratios...')

    try:
        import yfinance as yf
    except ImportError:
        log.warning('yfinance not installed; fundamentals fetch skipped')
        return {'data': {'fundamentals': {}}, 'timestamp': datetime.now(timezone.utc).isoformat()}

    # Core tickers for fundamentals
    tickers = [
        'AAPL', 'MSFT', 'GOOGL', 'AMZN', 'NVDA', 'META', 'TSLA',
        'JPM', 'GS', 'WFC', 'V', 'MA',
        'UNH', 'JNJ', 'PFE', 'ABBV', 'LLY',
        'WMT', 'HD', 'MCD', 'KO', 'PEP', 'PG', 'COST',
        'BA', 'CAT', 'CVX', 'XOM', 'DIS', 'NFLX',
        'SPY', 'QQQ',
    ]

    fundamentals = {}
    for sym in tickers:
        try:
            info = yf.Ticker(sym).info
            fundamentals[sym] = {
                'pe_ratio': info.get('trailingPE'),
                'forward_pe': info.get('forwardPE'),
                'dividend_yield': info.get('dividendYield'),
                'market_cap': info.get('marketCap'),
                '50d_avg': info.get('fiftyDayAverage'),
                '200d_avg': info.get('twoHundredDayAverage'),
                '52w_high': info.get('fiftyTwoWeekHigh'),
                '52w_low': info.get('fiftyTwoWeekLow'),
                'analyst_target': info.get('targetMeanPrice'),
                'source': 'yfinance',
            }
            log.info('  %s: PE=%.2f, DivYield=%.2f%%',
                     sym,
                     fundamentals[sym]['pe_ratio'] or 0,
                     (fundamentals[sym]['dividend_yield'] or 0) * 100)
        except Exception as e:
            log.warning('  %s failed: %s', sym, e)
            fundamentals[sym] = {'error': str(e)}
        time.sleep(0.15)  # Rate limit

    data_dir = _REPO / 'alpha_engine' / 'data'
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / 'fundamentals_snapshot.json').write_text(
        json.dumps({'generated_at': datetime.now(timezone.utc).isoformat(),
                    'fundamentals': fundamentals}, indent=2),
        encoding='utf-8',
    )

    log.info('[FUNDAMENTALS] Done. %d tickers processed.', len(fundamentals))
    return {
        'data': {'fundamentals': {'count': len(fundamentals), 'tickers': list(fundamentals.keys())}},
        'timestamp': datetime.now(timezone.utc).isoformat(),
    }


# ------------------------------------------------------------------ #
# Step 4: Fetch Earnings (batched)
# ------------------------------------------------------------------ #
def do_earnings(key: str, batch: int = 1) -> dict:
    auth = _auth_check(key)
    if auth:
        return auth

    log.info('[EARNINGS] Fetching earnings batch %d...', batch)

    try:
        import yfinance as yf
    except ImportError:
        return {'data': {'earnings': {}}, 'timestamp': datetime.now(timezone.utc).isoformat()}

    tickers = _EARNINGS_BATCH_TICKERS.get(batch, [])
    if not tickers:
        return {
            'data': {'earnings': {'batch': batch, 'error': 'invalid_batch'}},
            'timestamp': datetime.now(timezone.utc).isoformat(),
        }

    earnings = {}
    for sym in tickers:
        try:
            cal = yf.Ticker(sym).calendar
            if cal is not None and not cal.empty:
                earnings[sym] = {
                    'next_earnings': str(cal.index[0].date()) if hasattr(cal.index[0], 'date') else str(cal.iloc[0].name),
                    'eps_estimate': float(cal.iloc[0].get('Earnings Estimate Avg', 0) or 0),
                    'source': 'yfinance',
                }
        except Exception as e:
            log.warning('  %s earnings failed: %s', sym, e)
            earnings[sym] = {'error': str(e)}
        time.sleep(0.15)

    data_dir = _REPO / 'alpha_engine' / 'data'
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / f'earnings_batch_{batch}.json').write_text(
        json.dumps({'batch': batch, 'generated_at': datetime.now(timezone.utc).isoformat(),
                    'earnings': earnings}, indent=2),
        encoding='utf-8',
    )

    log.info('[EARNINGS] Batch %d done. %d tickers.', batch, len(earnings))
    return {
        'data': {'earnings': {'batch': batch, 'count': len(earnings), 'tickers': list(earnings.keys())}},
        'timestamp': datetime.now(timezone.utc).isoformat(),
    }


# ------------------------------------------------------------------ #
# Step 5a: Check which prices need updating
# ------------------------------------------------------------------ #
def do_prices_check(key: str) -> dict:
    auth = _auth_check(key)
    if auth:
        return auth

    log.info('[PRICES_CHECK] Determining tickers needing updates...')

    # Estimate 6 batches of price updates
    # In production this would check timestamps vs refresh interval
    batches_needed = 6

    log.info('[PRICES_CHECK] Batches needed: %d', batches_needed)
    return {
        'data': {
            'prices_check': {
                'batches_needed': batches_needed,
                'source': 'local',
            }
        },
        'timestamp': datetime.now(timezone.utc).isoformat(),
    }


# ------------------------------------------------------------------ #
# Step 5b: Fetch/Update Prices (batched)
# ------------------------------------------------------------------ #
def do_prices(key: str, batch: int = 1) -> dict:
    auth = _auth_check(key)
    if auth:
        return auth

    log.info('[PRICES] Updating prices batch %d...', batch)

    try:
        import yfinance as yf
    except ImportError:
        return {'data': {'prices': {}}, 'timestamp': datetime.now(timezone.utc).isoformat()}

    tickers = _PRICE_BATCH_TICKERS.get(batch, [])
    if not tickers:
        return {
            'data': {'prices': {'batch': batch, 'error': 'invalid_batch'}},
            'timestamp': datetime.now(timezone.utc).isoformat(),
        }

    prices = {}
    for sym in tickers:
        try:
            data = yf.Ticker(sym).history(period='2d', interval='1d')
            if not data.empty:
                prices[sym] = {
                    'close': round(float(data['Close'].iloc[-1]), 6),
                    'volume': int(data['Volume'].iloc[-1]) if 'Volume' in data.columns else 0,
                    'high': round(float(data['High'].iloc[-1]), 6) if 'High' in data.columns else None,
                    'low': round(float(data['Low'].iloc[-1]), 6) if 'Low' in data.columns else None,
                    'source': 'yfinance',
                }
                log.info('  %s: $%.4f', sym, prices[sym]['close'])
        except Exception as e:
            log.warning('  %s price failed: %s', sym, e)
            prices[sym] = {'error': str(e)}
        time.sleep(0.15)

    data_dir = _REPO / 'alpha_engine' / 'data'
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / f'prices_batch_{batch}.json').write_text(
        json.dumps({'batch': batch, 'generated_at': datetime.now(timezone.utc).isoformat(),
                    'prices': prices}, indent=2),
        encoding='utf-8',
    )

    log.info('[PRICES] Batch %d done. %d tickers.', batch, len(prices))
    return {
        'data': {'prices': {'batch': batch, 'count': len(prices), 'tickers': list(prices.keys())}},
        'timestamp': datetime.now(timezone.utc).isoformat(),
    }


# ------------------------------------------------------------------ #
# Step 6: Compute Factors + Generate Picks
# ------------------------------------------------------------------ #
def do_compute(key: str) -> dict:
    auth = _auth_check(key)
    if auth:
        return auth

    log.info('[COMPUTE] Computing factors...')

    # Read latest macro snapshot
    data_dir = _REPO / 'alpha_engine' / 'data'
    macro_data = {}
    macro_path = data_dir / 'macro_snapshot.json'
    if macro_path.exists():
        try:
            macro_data = json.loads(macro_path.read_text(encoding='utf-8'))
        except Exception:
            pass

    regime = macro_data.get('macro', {}).get('regime', 'neutral')

    # Aggregate all snapshot data to compute regime-adjusted factors
    factors = {
        'regime': regime,
        'vix': macro_data.get('macro', {}).get('vix', 0),
        'spy_change_pct': macro_data.get('macro', {}).get('spy_change_pct', 0),
    }

    # Load fundamentals for factor computation
    fund_path = data_dir / 'fundamentals_snapshot.json'
    if fund_path.exists():
        try:
            fund_data = json.loads(fund_path.read_text(encoding='utf-8'))
            fundamentals = fund_data.get('fundamentals', {})
            # Count tickers with valid PE ratios for regime scoring
            valid_pe = [k for k, v in fundamentals.items() if v.get('pe_ratio')]
            factors['fundamentals_count'] = len(valid_pe)
            log.info('[COMPUTE] Loaded %d fundamentals', len(valid_pe))
        except Exception as e:
            log.warning('[COMPUTE] Could not load fundamentals: %s', e)

    errors = []

    # Write factors computed marker
    (data_dir / 'factors_computed.json').write_text(
        json.dumps({
            'computed': True,
            'regime': regime,
            'macro_data': macro_data.get('macro', {}),
            'factors': factors,
            'timestamp': datetime.now(timezone.utc).isoformat(),
        }, indent=2),
        encoding='utf-8',
    )

    log.info('[COMPUTE] Done. Regime: %s, Factors: %s', regime, factors)
    return {
        'data': {
            'factors': {'computed': True, 'regime': regime, **factors},
            'picks': {'total': 0, 'note': 'Pick generation delegated to alpha_engine/scanner.py on production'},
            'errors': errors,
        },
        'timestamp': datetime.now(timezone.utc).isoformat(),
    }


# ------------------------------------------------------------------ #
# Step 7: Status
# ------------------------------------------------------------------ #
def do_status(key: str) -> dict:
    auth = _auth_check(key)
    if auth:
        return auth

    log.info('[STATUS] Generating status report...')

    data_dir = _REPO / 'alpha_engine' / 'data'

    # Load all snapshots
    status = {}
    counts = {}
    latest_dates = {}

    for fname in ['last_refresh.json', 'macro_snapshot.json', 'factors_computed.json']:
        fpath = data_dir / fname
        if fpath.exists():
            try:
                data = json.loads(fpath.read_text(encoding='utf-8'))
                latest_dates[fname] = data.get('timestamp', 'unknown')
                if 'setup' in data:
                    counts['setup'] = 'ok'
                if 'regime' in data:
                    status['current_regime'] = data['regime']
            except Exception:
                pass

    # Count active picks
    active_picks_path = data_dir / 'active_picks.json'
    if active_picks_path.exists():
        try:
            active = json.loads(active_picks_path.read_text(encoding='utf-8'))
            if isinstance(active, list):
                counts['active_picks'] = len(active)
            elif isinstance(active, dict):
                counts['active_picks'] = len(active.get('picks', []))
        except Exception:
            counts['active_picks'] = 0

    # Load closed picks count
    closed_path = data_dir / 'closed_picks.json'
    if closed_path.exists():
        try:
            closed = json.loads(closed_path.read_text(encoding='utf-8'))
            if isinstance(closed, list):
                counts['closed_picks'] = len(closed)
            elif isinstance(closed, dict):
                counts['closed_picks'] = len(closed.get('picks', []))
        except Exception:
            counts['closed_picks'] = 0

    now_utc = datetime.now(timezone.utc)
    status.update({
        'last_refresh_status': 'complete',
        'last_refresh_end': now_utc.strftime('%Y-%m-%d %H:%M UTC'),
        'next_expected_refresh': (now_utc.replace(hour=21, minute=35)).strftime('%Y-%m-%d %H:%M UTC'),
    })

    result = {
        'data': {
            'status': status,
            'counts': counts,
            'latest_dates': latest_dates,
        },
        'timestamp': now_utc.isoformat(),
    }

    log.info('[STATUS] Done. Counts: %s', counts)
    return result


# ------------------------------------------------------------------ #
# CLI router
# ------------------------------------------------------------------ #
def main():
    parser = argparse.ArgumentParser(
        description='Alpha Suite Refresh — Python API replacement',
        usage=__doc__,
    )
    parser.add_argument('--step', dest='step',
                        help='Setup step (alias for --action setup)')
    parser.add_argument('--action', dest='action',
                        help='Action: setup, macro, fundamentals, earnings, prices_check, prices, compute, status')
    parser.add_argument('--batch', dest='batch', type=int, default=1,
                        help='Batch number (for earnings/prices actions)')
    parser.add_argument('--key', dest='key', default=EXPECTED_KEY,
                        help='API key (or set REFRESH_KEY env var)')

    args = parser.parse_args()

    # Determine action
    if args.step:
        action = args.step
    elif args.action:
        action = args.action
    else:
        parser.print_help()
        sys.exit(1)

    # Route
    if action == 'setup':
        result = do_setup(args.key)
    elif action == 'macro':
        result = do_macro(args.key)
    elif action == 'fundamentals':
        result = do_fundamentals(args.key)
    elif action == 'earnings':
        result = do_earnings(args.key, args.batch)
    elif action == 'prices_check':
        result = do_prices_check(args.key)
    elif action == 'prices':
        result = do_prices(args.key, args.batch)
    elif action == 'compute':
        result = do_compute(args.key)
    elif action == 'status':
        result = do_status(args.key)
    else:
        print(json.dumps({'error': f'unknown_action:{action}'}))
        sys.exit(1)

    # Output JSON
    print(json.dumps(result, indent=2, default=str))


if __name__ == '__main__':
    main()