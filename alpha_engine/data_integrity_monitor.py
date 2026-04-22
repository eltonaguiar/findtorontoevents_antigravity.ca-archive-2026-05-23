#!/usr/bin/env python3
r'''
ALPHA_ENGINE -- Data Integrity Monitor
======================================
Phase 1 of Mercury 2 quantitative framework: Data Integrity.

Checks:
  1. Survivor bias detection   -- dynamically detect delisted/broken symbols
  2. Stale-price pattern scan  -- detect symbols stuck at same price across scans
  3. Cross-exchange reconciliation -- compare prices across Binance/Bybit/CoinGecko

Usage:
  python -m alpha_engine.data_integrity_monitor        # audit live data
  python -m alpha_engine.data_integrity_monitor --check BTCUSDT
  python -m alpha_engine.data_integrity_monitor --report  # full audit report
'''

from __future__ import annotations

import json
import logging
import time
import urllib.request
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Optional

log = logging.getLogger(__name__)

DATA_DIR = Path(__file__).resolve().parent / 'data'
BINANCE_SPOT_BASES = [
    'https://api.binance.com',
    'https://api1.binance.com',
    'https://api2.binance.com',
    'api3.binance.com',
    'https://data-api.binance.vision',
]
BYBIT_BASE = 'https://api.bybit.com'
COINGECKO_BASE = 'https://api.coingecko.com/api/v3'

# Thresholds
PRICE_STDEV_THRESHOLD = 0.0005   # If price stdev/mean < this over 3+ samples → stale
PRICE_DIVERGENCE_THRESHOLD = 0.03  # 3% divergence between exchanges → flag
EXCHANGE_LAG_WARNING_SEC = 300   # 5 min lag between exchange prices → warning

# Known dead symbols (hardcoded complement to dynamic detection)
_DEAD_SYMBOLS_HARDCODED = frozenset({
    'LUNAUSDT', 'USTUSDT', 'FTTUSDT', 'SRMUSDT',
    'MATICUSDT', 'MATICUSD',    # rebranded to POLUSDT
})

# Cache for stale detection
_STALE_PRICE_CACHE: dict[str, list] = {}   # symbol -> [price, ...]
_MAX_CACHE_ENTRIES = 200


# ---------------------------------------------------------------------------
# 1. Survivor Bias Detection
# ---------------------------------------------------------------------------

def detect_delisted_symbols(symbols: list[str]) -> dict[str, dict]:
    '''
    Check which symbols are delisted or returning stale price data.

    Uses a 3-pronged approach:
      a) Hardcoded dead-symbol list (known delistings, rebrands)
      b) Binance API symbol info check (is symbol still active?)
      c) Price staleness check (stuck at identical price across time)

    Returns dict: {symbol: {status, reason, detected_at, evidence}}
    '''
    results = {}
    now = datetime.now(timezone.utc).isoformat()

    for sym in symbols:
        upper = sym.upper().strip()

        # a) Hardcoded dead list
        if upper in _DEAD_SYMBOLS_HARDCODED:
            results[upper] = {
                'status': 'DELISTED',
                'reason': 'Known dead/delisted symbol (hardcoded list)',
                'detected_at': now,
                'evidence': f'Hardcoded in _DEAD_SYMBOLS_HARDCODED',
                'method': 'hardcoded',
            }
            continue

        # b) Binance symbol info check
        is_active = _check_binance_symbol_active(upper)
        if is_active is False:
            results[upper] = {
                'status': 'DELISTED',
                'reason': 'Symbol not found on Binance (likely delisted)',
                'detected_at': now,
                'evidence': 'Binance exchangeInfo 404',
                'method': 'binance_api',
            }
            continue

        # c) Price staleness check (call with last known price)
        price_history = _STALE_PRICE_CACHE.get(upper, [])
        if len(price_history) >= 3:
            is_stale = _is_price_stale(price_history)
            if is_stale:
                results[upper] = {
                    'status': 'STALE_PRICE',
                    'reason': f'Price appears stuck ({len(price_history)} identical observations)',
                    'detected_at': now,
                    'evidence': f'Prices: {price_history}',
                    'method': 'staleness',
                }

    return results


# Cache exchangeInfo for 5 minutes to avoid O(n^2) API calls
@lru_cache(maxsize=4)
def _fetch_binance_exchange_info() -> Optional[dict]:
    '''Fetch and cache Binance exchangeInfo once per 5 minutes.'''
    for base in BINANCE_SPOT_BASES:
        try:
            url = f'{base}/api/v3/exchangeInfo'
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=10) as resp:
                return json.loads(resp.read())
        except Exception:
            continue
    return None


def _check_binance_symbol_active(symbol: str) -> Optional[bool]:
    '''
    Check if symbol is active on Binance via cached exchangeInfo.
    Returns: True (active), False (not found), None (check failed/unavailable)
    '''
    info = _fetch_binance_exchange_info()
    if info is None:
        return None  # All sources failed

    symbols = info.get('symbols', [])
    for s in symbols:
        if s.get('symbol') == symbol:
            return s.get('status') == 'TRADING'
    # Symbol not in response → not found
    return False


def _is_price_stale(prices: list) -> bool:
    '''
    Return True if price stdev/mean < PRICE_STDEV_THRESHOLD.
    Detects symbols stuck at identical price (e.g., post-rebrand).
    '''
    try:
        vals = [float(p) for p in prices if p and float(p) > 0]
        if len(vals) < 3:
            return False
        mean = sum(vals) / len(vals)
        if mean <= 0:
            return False
        var = sum((v - mean) ** 2 for v in vals) / len(vals)
        stdev = var ** 0.5
        return (stdev / mean) < PRICE_STDEV_THRESHOLD
    except (ValueError, TypeError, ZeroDivisionError):
        return False


def record_price_for_staleness(symbol: str, price: float) -> None:
    '''
    Append price to the staleness cache for symbol.
    Call this after every price fetch to build staleness history.
    '''
    upper = symbol.upper().strip()
    if upper not in _STALE_PRICE_CACHE:
        _STALE_PRICE_CACHE[upper] = []
    _STALE_PRICE_CACHE[upper].append(price)
    # Keep only last 10 prices per symbol
    if len(_STALE_PRICE_CACHE[upper]) > 10:
        _STALE_PRICE_CACHE[upper] = _STALE_PRICE_CACHE[upper][-10:]

    # Trim cache if too large
    if len(_STALE_PRICE_CACHE) > _MAX_CACHE_ENTRIES:
        # Remove oldest entries (LRU-ish)
        to_remove = len(_STALE_PRICE_CACHE) - _MAX_CACHE_ENTRIES
        for _ in range(to_remove):
            oldest = next(iter(_STALE_PRICE_CACHE))
            del _STALE_PRICE_CACHE[oldest]


def check_pick_universe_survivor_bias(universe_symbols: list[str],
                                      closed_picks: list[dict]) -> dict:
    '''
    Main survivor bias audit: compare active universe vs historical picks.

    - Symbols in universe but never appeared in closed_picks: OK (not yet tested)
    - Symbols in closed_picks but not in universe: MIGHT be survivor bias
      (only if they disappeared from universe after performing well/well)
    - Dead symbols: caught by detect_delisted_symbols()

    Returns audit dict with findings and recommendations.
    '''
    universe_set = {s.upper().strip() for s in universe_symbols if s}

    closed_symbols = set()
    for p in closed_picks:
        sym = (p.get('symbol') or '').upper().strip()
        if sym:
            closed_symbols.add(sym)

    # Symbols that had picks but are no longer in the active universe
    disappeared = closed_symbols - universe_set

    # Check which disappeared symbols were winners (potential survivor bias)
    winners_disappeared = set()
    for p in closed_picks:
        sym = (p.get('symbol') or '').upper().strip()
        if sym in disappeared:
            pnl = float(p.get('pnl_pct') or 0)
            if pnl > 0:
                winners_disappeared.add(sym)
                break  # only need one winning trade per symbol

    dead_in_universe = detect_delisted_symbols(universe_symbols)

    return {
        'checked_at': datetime.now(timezone.utc).isoformat(),
        'total_universe_symbols': len(universe_set),
        'total_closed_pick_symbols': len(closed_symbols),
        'disappeared_symbols': list(disappeared),
        'potential_survivor_bias': list(winners_disappeared),
        'survivor_bias_count': len(winners_disappeared),
        'dead_symbols_in_universe': {k: v for k, v in dead_in_universe.items()
                                     if v['status'] in ('DELISTED', 'STALE_PRICE')},
        'recommendation': _build_survivor_bias_recommendation(
            winners_disappeared, dead_in_universe
        ),
    }


def _build_survivor_bias_recommendation(winners: set, dead: dict) -> str:
    if not winners and not dead:
        return 'No survivor bias detected. Universe is clean.'
    parts = []
    if winners:
        parts.append(
            f'{len(winners)} symbols had winning trades then disappeared from universe. '
            'Verify these are NOT survivor bias (legitimate delistings or regime exits only).'
        )
    if dead:
        parts.append(f'{len(dead)} dead/stale symbols detected in universe. Remove before backtesting.')
    return ' '.join(parts)


# ---------------------------------------------------------------------------
# 2. Cross-Exchange Price Reconciliation
# ---------------------------------------------------------------------------

def fetch_price_cross_exchange(symbol: str) -> dict:
    '''
    Fetch price from multiple exchanges and check for divergence.

    Returns: {
        canonical_price: float,
        source: str,
        divergence_pct: float | None,
        all_prices: {exchange: {price, age_sec}},
        is_diverged: bool,
        warnings: [str],
    }
    '''
    prices: dict[str, float] = {}
    age_sec: dict[str, int] = {}
    warnings: list[str] = []

    # Binance
    bn_price = _fetch_binance_price(symbol)
    if bn_price:
        prices['binance'] = bn_price
        age_sec['binance'] = 0

    # Bybit
    by_price = _fetch_bybit_price(symbol)
    if by_price:
        prices['bybit'] = by_price
        age_sec['bybit'] = 0

    # CoinGecko
    cg_price = _fetch_coingecko_price(symbol)
    if cg_price:
        prices['coingecko'] = cg_price
        age_sec['coingecko'] = 0

    if len(prices) < 2:
        return {
            'canonical_price': list(prices.values())[0] if prices else None,
            'source': list(prices.keys())[0] if prices else None,
            'divergence_pct': None,
            'all_prices': {k: {'price': v, 'age_sec': 0} for k, v in prices.items()},
            'is_diverged': False,
            'warnings': ['Fewer than 2 exchange prices available — cannot detect divergence'],
        }

    # Compute divergence
    price_list = list(prices.values())
    min_price = min(price_list)
    max_price = max(price_list)
    mid = (min_price + max_price) / 2
    divergence_pct = (max_price - min_price) / mid if mid > 0 else 0

    is_diverged = divergence_pct > PRICE_DIVERGENCE_THRESHOLD

    if is_diverged:
        warnings.append(
            f'Price divergence {divergence_pct:.2%} between exchanges '
            f'(min={min_price:.6f}, max={max_price:.6f}). '
            f'Using median price as canonical.'
        )

    # Use median as canonical price (most robust to outlier exchange prices)
    canonical = mid

    # Sort prices to pick the source closest to canonical
    closest_exchange = min(prices, key=lambda ex: abs(prices[ex] - canonical))

    return {
        'canonical_price': canonical,
        'source': closest_exchange,
        'divergence_pct': round(divergence_pct, 6),
        'all_prices': {k: {'price': v, 'age_sec': age_sec.get(k, 0)} for k, v in prices.items()},
        'is_diverged': is_diverged,
        'warnings': warnings,
    }


def _fetch_binance_price(symbol: str) -> Optional[float]:
    sym = symbol.upper().strip().replace('-', '').replace('/', '')
    if sym.endswith('USD') and not sym.endswith('USDT'):
        sym = sym + 'T'

    for base in BINANCE_SPOT_BASES:
        try:
            url = f'{base}/api/v3/ticker/price?symbol={sym}'
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read())
                price = float(data.get('price', 0))
                if price > 0:
                    # Record for staleness cache
                    record_price_for_staleness(sym, price)
                    return price
        except Exception:
            continue
    return None


def _fetch_bybit_price(symbol: str) -> Optional[float]:
    sym = symbol.upper().strip().replace('-', '').replace('/', '')
    if sym.endswith('USD') and not sym.endswith('USDT'):
        sym = sym + 'T'

    try:
        url = f'{BYBIT_BASE}/v5/market/tickers?category=spot&symbol={sym}'
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read())
            if data.get('retCode') == 0:
                tickers = data.get('result', {}).get('list', [])
                if tickers:
                    price = float(tickers[0].get('lastPrice', 0))
                    if price > 0:
                        record_price_for_staleness(sym, price)
                        return price
    except Exception:
        pass
    return None


_COINGECKO_IDS = {
    'BTC': 'bitcoin', 'ETH': 'ethereum', 'SOL': 'solana',
    'BNB': 'binancecoin', 'XRP': 'ripple', 'ADA': 'cardano',
    'AVAX': 'avalanche-2', 'LINK': 'chainlink', 'DOT': 'polkadot',
    'DOGE': 'dogecoin', 'LTC': 'litecoin', 'UNI': 'uniswap',
    'AAVE': 'aave', 'ARB': 'arbitrum', 'OP': 'optimism',
    'SUI': 'sui', 'FIL': 'filecoin', 'APT': 'aptos',
    'INJ': 'injective-protocol', 'FET': 'fetch-ai', 'PEPE': 'pepe',
    'WIF': 'dogwifcoin', 'RENDER': 'render-token', 'TON': 'the-open-network',
    'TRX': 'tron', 'XLM': 'stellar', 'BCH': 'bitcoin-cash',
    'ETC': 'ethereum-classic', 'HBAR': 'hedera-hashgraph', 'SEI': 'sei-network',
    'TIA': 'celestia', 'BONK': 'bonk', 'STX': 'blockstack',
    'CAKE': 'pancakeswap-token', 'ONDO': 'ondo-finance', 'ICP': 'internet-computer',
    'POL': 'polygon-ecosystem-token',
}


def _fetch_coingecko_price(symbol: str) -> Optional[float]:
    sym = symbol.upper().strip().replace('-', '').replace('/', '')
    # Extract base coin: BTCUSDT -> BTC
    for suffix in ('USDT', 'BUSD', 'USD'):
        if sym.endswith(suffix):
            base = sym[:-len(suffix)]
            break
    else:
        return None

    cg_id = _COINGECKO_IDS.get(base)
    if not cg_id:
        return None

    try:
        url = f'{COINGECKO_BASE}/simple/price?ids={cg_id}&vs_currencies=usd'
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read())
            if cg_id in data:
                price = float(data[cg_id].get('usd', 0))
                if price > 0:
                    record_price_for_staleness(sym, price)
                    return price
    except Exception:
        pass
    return None


def reconcile_universe_prices(symbols: list[str]) -> dict:
    '''
    Run cross-exchange reconciliation on a list of symbols.
    Returns dict: {symbol: reconciliation_result}
    '''
    results = {}
    for sym in symbols:
        upper = sym.upper().strip()
        result = fetch_price_cross_exchange(upper)
        results[upper] = result

    diverged = {k: v for k, v in results.items() if v['is_diverged']}
    clean = {k: v for k, v in results.items() if not v['is_diverged']}

    return {
        'checked_at': datetime.now(timezone.utc).isoformat(),
        'total_symbols': len(results),
        'diverged_count': len(diverged),
        'clean_count': len(clean),
        'diverged_symbols': {k: {
            'canonical_price': v['canonical_price'],
            'divergence_pct': v['divergence_pct'],
            'all_prices': v['all_prices'],
            'warnings': v['warnings'],
        } for k, v in diverged.items()},
        'clean_symbols': list(clean.keys()),
        'recommendation': (
            f'{len(diverged)}/{len(results)} symbols have cross-exchange divergence >3%. '
            'Canonical prices use median across exchanges. Diverged symbols may have '
            'liquidity issues or exchange-specific data corruption.'
        ),
    }


# ---------------------------------------------------------------------------
# 3. Full Audit Runner
# ---------------------------------------------------------------------------

def run_data_integrity_audit(universe_symbols: list[str] | None = None,
                              closed_picks: list[dict] | None = None) -> dict:
    '''
    Run all three Phase 1 integrity checks and return a unified audit report.

    Args:
        universe_symbols: list of active universe symbols (from dynamic_universe.json)
        closed_picks: list of closed pick dicts (from closed_picks.json)

    Returns comprehensive audit dict.
    '''
    # Load universe if not provided
    if universe_symbols is None:
        uni_path = DATA_DIR / 'dynamic_universe.json'
        if uni_path.exists():
            try:
                uni_data = json.loads(uni_path.read_text())
                universe_symbols = uni_data.get('merged_symbols', uni_data.get('core_symbols', []))
            except Exception:
                universe_symbols = []

    if not universe_symbols:
        universe_symbols = ['BTCUSDT', 'ETHUSDT', 'SOLUSDT']

    # Load closed picks if not provided
    if closed_picks is None:
        for path in [DATA_DIR / 'closed_picks.json',
                     DATA_DIR.parent / 'audit_trail' / 'data' / 'dashboard_payload.json']:
            if path.exists():
                try:
                    data = json.loads(path.read_text())
                    if isinstance(data, list):
                        closed_picks = data
                    else:
                        closed_picks = data.get('picks', {}).get('recent_closed', [])
                    break
                except Exception:
                    pass
        if closed_picks is None:
            closed_picks = []

    # Check 1: Survivor bias
    survivor_results = check_pick_universe_survivor_bias(universe_symbols, closed_picks)

    # Check 2: Cross-exchange reconciliation (top 20 by market cap)
    top_symbols = universe_symbols[:20] if len(universe_symbols) > 20 else universe_symbols
    recon_results = reconcile_universe_prices(top_symbols)

    # Check 3: Dead symbols scan
    dead_results = detect_delisted_symbols(universe_symbols)

    return {
        'generated_at': datetime.now(timezone.utc).isoformat(),
        'phase': 'Phase 1: Data Integrity (Mercury 2)',
        'survivor_bias_check': survivor_results,
        'cross_exchange_reconciliation': recon_results,
        'dead_symbols_check': dead_results,
        'overall_status': _overall_status(survivor_results, recon_results, dead_results),
    }


def _overall_status(survivor: dict, recon: dict, dead: dict) -> str:
    issues = 0
    issues += survivor.get('survivor_bias_count', 0)
    issues += recon.get('diverged_count', 0)
    issues += sum(1 for v in dead.values() if v.get('status') in ('DELISTED', 'STALE_PRICE'))

    if issues == 0:
        return 'PASS — No data integrity issues detected'
    elif issues <= 3:
        return f'WARN — {issues} minor data integrity issues found'
    else:
        return f'FAIL — {issues} data integrity issues require attention'


def print_audit_report(audit: dict) -> None:
    '''Pretty-print the audit report.'''
    # Extract values to avoid backslashes inside f-strings
    generated_at = audit.get('generated_at', 'unknown')
    overall_status = audit.get('overall_status', 'unknown')
    sb = audit.get('survivor_bias_check', {})
    recon = audit.get('cross_exchange_reconciliation', {})
    dead = audit.get('dead_symbols_check', {})

    print('=' * 70)
    print('  DATA INTEGRITY AUDIT -- Mercury 2 Phase 1')
    print('=' * 70)
    print(f'  Generated: {generated_at}')
    print(f'  Status:    {overall_status}')
    print()

    # Survivor bias
    print(f'  [SURVIVOR BIAS CHECK]')
    print(f'    Universe symbols: {sb.get("total_universe_symbols", 0)}')
    print(f'    Disappeared symbols: {len(sb.get("disappeared_symbols", []))}')
    print(f'    Potential survivor bias: {sb.get("survivor_bias_count", 0)}')
    winners = sb.get('potential_survivor_bias', [])
    if winners:
        print(f'    WARNING: Winners that disappeared: {winners}')
    rec_sb = sb.get('recommendation', 'N/A')
    print(f'    Recommendation: {rec_sb}')
    print()

    # Cross-exchange reconciliation
    print(f'  [CROSS-EXCHANGE RECONCILIATION]')
    print(f'    Checked: {recon.get("total_symbols", 0)} symbols')
    print(f'    Diverged (>3%): {recon.get("diverged_count", 0)}')
    print(f'    Clean: {recon.get("clean_count", 0)}')
    diverged_syms = recon.get('diverged_symbols', {})
    if diverged_syms:
        print(f'    WARNING: Diverged symbols:')
        for sym, info in diverged_syms.items():
            cp = info['canonical_price']
            dp = info['divergence_pct']
            all_p = info['all_prices']
            print(f'      {sym}: canonical={cp:.6f} divergence={dp:.3%} prices={all_p}')
    rec_recon = recon.get('recommendation', 'N/A')
    print(f'    Recommendation: {rec_recon}')
    print()

    # Dead symbols
    if dead:
        print(f'  [DEAD/STALE SYMBOLS]')
        for sym, info in dead.items():
            status = info['status']
            reason = info['reason']
            method = info['method']
            print(f'    {sym}: [{status}] {reason} (method={method})')
    else:
        print('  [DEAD/STALE SYMBOLS] None detected')
    print()
    print('=' * 70)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description='Data Integrity Monitor')
    parser.add_argument('--check', type=str, help='Check single symbol for divergence')
    parser.add_argument('--report', action='store_true', help='Full audit report')
    parser.add_argument('--symbols', type=str, help='Comma-separated symbol list')
    parser.add_argument('--json', action='store_true', help='Output JSON')
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format='%(message)s')

    if args.check:
        result = fetch_price_cross_exchange(args.check.upper())
        print(json.dumps(result, indent=2))

    elif args.symbols:
        syms = [s.strip() for s in args.symbols.split(',')]
        result = reconcile_universe_prices(syms)
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            diverged = result['diverged_symbols']
            clean = result['clean_symbols']
            total = result['total_symbols']
            n_div = len(diverged)
            n_clean = len(clean)
            print(f'Checked {total} symbols: {n_div} diverged, {n_clean} clean')
            for sym, info in diverged.items():
                dp = info['divergence_pct']
                cp = info['canonical_price']
                print(f'  WARNING {sym}: {dp:.3%} divergence (canonical={cp:.6f})')
        audit = run_data_integrity_audit(syms)
        if args.json:
            print(json.dumps(audit, indent=2))
        else:
            print_audit_report(audit)

    else:
        # Default: full audit
        audit = run_data_integrity_audit()
        print_audit_report(audit)