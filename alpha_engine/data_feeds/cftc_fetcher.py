# noqa: D104  # alpha_engine/data_feeds/ module comment
# Copyright © 2026 Elton Aguiar / findtorontoevents_antigravity.ca
# Licensed under CLAUDE.md terms.

# This module lives in alpha_engine/data_feeds/ so its sibling strategy files
# can `from alpha_engine.data_feeds.cftc_fetcher import fetch_cftc_signal`.
# The cache lives at alpha_engine/data/cftc_cot/ (alongside alpha_engine/data/strategies/).

from __future__ import annotations

import json
import logging
import os
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# CFTC Socrata legacy-futures-only endpoint (no API key required)
# ---------------------------------------------------------------------------
CFTC_LEGACY_FUTURES_ONLY_URL = (
    # Socrata SODA 2.0 API — returns JSON array of weekly COT rows.
    # market_and_exchange_names uses URL-encoded LIKE for prefix match.
    # report_date_as_yyyy_mm_dd is the primary sort column.
    # Ref: https://publicreporting.cftc.gov/resource/6dca-aqww.json
    # Docs: https://www.cftc.gov/dea/futures/dea_cot_reports.htm
    # Data fields: comm_positions_long_all, comm_positions_short_all,
    #             report_date_as_yyyy_mm_dd, market_and_exchange_names, etc.
    lambda name_like, limit=60: (
        f'https://publicreporting.cftc.gov/resource/6dca-aqww.json'
        f'?$where=market_and_exchange_names%20like%20%27{name_like}%25%27'
        f'&$order=report_date_as_yyyy_mm_dd%20DESC'
        f'&$limit={limit}'
    )
)

# Map yfinance ticker -> CFTC market_and_exchange_names prefix for the Socrata LIKE query.
DEFAULT_CONTRACTS: dict[str, str] = {
    # Interest rates
    'ZN=F': '10-YEAR U.S. TREASURY NOTES',
    'ZB=F': 'U.S. TREASURY BONDS',
    'ZT=F': '2-YEAR U.S. TREASURY NOTES',
    # Equity indices
    'ES=F': 'E-MINI S&P 500',
    'NQ=F': 'NASDAQ-100',
    'YM=F': 'DJIA',
    # Metals
    'GC=F': 'GOLD',
    'SI=F': 'SILVER',
    'HG=F': 'COPPER',
    # Energy
    'CL=F': 'CRUDE OIL',
    'NG=F': 'NATURAL GAS',
    # Softs
    'CT=F': 'COTTON',
    'KC=F': 'COFFEE',
    'SB=F': 'SUGAR',
}

ROLLING_WINDOW_WEEKS = 52
DEFAULT_FETCH_LIMIT = 60
EXTREME_Z_THRESHOLD = 2.0

# ---------------------------------------------------------------------------
# Output paths — relative to alpha_engine/ (resolved via __file__)
# ---------------------------------------------------------------------------
_DATA_DIR = Path(__file__).resolve().parent.parent / 'data'
_CACHE_DIR = _DATA_DIR / 'cftc_cot'
CALENDAR_INDEX_FILENAME = 'calendar.json'


def _ensure_cache_dir() -> None:
    _CACHE_DIR.mkdir(parents=True, exist_ok=True)
    keep = _CACHE_DIR / '.gitkeep'
    if not keep.exists():
        keep.write_text('', encoding='utf-8')


def _is_enabled() -> bool:
    return os.environ.get('CFTC_COT_FETCHER_ENABLED', '0').strip().lower() in (
        '1', 'true', 'yes', 'on',
    )


def _stdlib_http_get(url: str, *, user_agent: str = 'alpha_engine-data-feeds-cftc/1.0') -> str:
    from urllib.request import Request, urlopen
    req = Request(url, headers={'User-Agent': user_agent, 'Accept': 'application/json'})
    with urlopen(req, timeout=30) as resp:
        return resp.read().decode('utf-8', errors='replace')


def _coerce_int(val: Any) -> int | None:
    if val is None:
        return None
    try:
        return int(float(str(val).replace(',', '').strip()))
    except (TypeError, ValueError):
        return None


def compute_commercial_net_extreme(rows: list[dict[str, Any]]) -> dict[str, Any]:
    r'''Compute commercial_net + 52-week z-score from raw CFTC rows.

    ``rows`` must be sorted DESCENDING by report_date (most recent first).
    ``commercial_net = commercial_long - commercial_short``.
    ``z = (net - 52w_mean) / 52w_std``.
    Extreme signal: abs(z) >= 2.0.

    Returns a signal dict. Safe on short series: returns ``z=None``,
    ``extreme=False`` when n < 10.
    '''
    nets: list[int] = []
    dates: list[str] = []
    for row in rows[:ROLLING_WINDOW_WEEKS]:
        long_v = _coerce_int(row.get('comm_positions_long_all'))
        short_v = _coerce_int(row.get('comm_positions_short_all'))
        if long_v is None or short_v is None:
            continue
        nets.append(long_v - short_v)
        dates.append(str(row.get('report_date_as_yyyy_mm_dd') or ''))

    if not nets:
        return {
            'commercial_net': None,
            'commercial_net_z': None,
            'commercial_net_extreme': False,
            'window_n': 0,
            'report_date': None,
        }

    latest_net = nets[0]
    latest_date = dates[0] if dates else None

    if len(nets) < 10:
        return {
            'commercial_net': latest_net,
            'commercial_net_z': None,
            'commercial_net_extreme': False,
            'window_n': len(nets),
            'report_date': latest_date,
        }

    mean = statistics.fmean(nets)
    std = statistics.pstdev(nets)  # population std (fixed rolling window)
    z: float | None = None if std <= 0 else (latest_net - mean) / std
    extreme = bool(z is not None and abs(z) >= EXTREME_Z_THRESHOLD)
    return {
        'commercial_net': latest_net,
        'commercial_net_z': z,
        'commercial_net_extreme': extreme,
        'window_n': len(nets),
        'report_date': latest_date,
        'window_mean': mean,
        'window_std': std,
    }


def fetch_cftc_contract(
    yf_ticker: str,
    market_name_prefix: str,
    *,
    http_get: Callable[[str], str] | None = None,
    limit: int = DEFAULT_FETCH_LIMIT,
) -> dict[str, Any]:
    r'''Fetch one contract's COT history + compute commercial_net_extreme.

    Writes output to ``alpha_engine/data/cftc_cot/<ticker>_latest.json``.
    Network failures return ``source='missing'`` + ``error`` field instead of raising.

    Returns dict:
        {
          'yf_ticker': str,
          'market_name_prefix': str,
          'fetched_at': ISO str,
          'source': 'cftc_socrata_legacy_futures_only' | 'missing',
          'rows': list[dict],
          'signal': {...} from compute_commercial_net_extreme(...),
          'error'?: str,
        }
    '''
    http_get = http_get or _stdlib_http_get
    name_like = market_name_prefix.replace(' ', '%20')
    url = CFTC_LEGACY_FUTURES_ONLY_URL(name_like, limit=int(limit))

    record: dict[str, Any] = {
        'yf_ticker': yf_ticker,
        'market_name_prefix': market_name_prefix,
        'fetched_at': datetime.now(timezone.utc).isoformat(),
        'source': 'missing',
        'rows': [],
        'signal': {
            'commercial_net': None,
            'commercial_net_z': None,
            'commercial_net_extreme': False,
            'window_n': 0,
            'report_date': None,
        },
    }
    try:
        body = http_get(url)
    except Exception as exc:  # noqa: BLE001
        record['error'] = f'{type(exc).__name__}: {exc}'
        return record

    try:
        rows = json.loads(body)
    except (TypeError, ValueError) as exc:
        record['error'] = f'json decode failed: {exc}'
        return record

    if not isinstance(rows, list):
        record['error'] = 'CFTC response was not a list'
        return record

    record['source'] = 'cftc_socrata_legacy_futures_only'
    record['rows'] = rows
    record['signal'] = compute_commercial_net_extreme(rows)

    # Persist to cache dir
    safe = yf_ticker.replace('=F', '').replace('=', '_').replace('/', '_')
    out_path = _CACHE_DIR / f'{safe}_latest.json'
    try:
        _CACHE_DIR.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(record, indent=2, default=str), encoding='utf-8')
        logger.info('Wrote %s', out_path)
    except OSError as exc:
        record['cache_write_error'] = f'{type(exc).__name__}: {exc}'

    return record


def fetch_cftc_signal(yf_ticker: str) -> dict[str, Any]:
    r'''Public API: fetch one contract's COT signal.

    Callers in strategy files can use:
        from alpha_engine.data_feeds.cftc_fetcher import fetch_cftc_signal
        sig = fetch_cftc_signal('NQ=F')
        if sig['signal']['commercial_net_extreme']:
            # commercial positioning is historically extreme
            ...
    '''
    if yf_ticker not in DEFAULT_CONTRACTS:
        logger.warning('No CFTC mapping for %s; add to DEFAULT_CONTRACTS', yf_ticker)
        return {'yf_ticker': yf_ticker, 'error': 'unmapped ticker'}
    if not _is_enabled():
        logger.debug('CFTC_COT_FETCHER_ENABLED != 1 — skipping network fetch')
        # Return stub from disk if available
        safe = yf_ticker.replace('=F', '').replace('=', '_').replace('/', '_')
        cached = _CACHE_DIR / f'{safe}_latest.json'
        if cached.exists():
            try:
                return json.loads(cached.read_text(encoding='utf-8'))
            except (OSError, json.JSONDecodeError):
                pass
        return {
            'yf_ticker': yf_ticker,
            'source': 'disabled',
            'signal': {'commercial_net': None, 'commercial_net_z': None,
                       'commercial_net_extreme': False, 'window_n': 0, 'report_date': None},
        }
    return fetch_cftc_contract(yf_ticker, DEFAULT_CONTRACTS[yf_ticker])


def write_calendar_index(records: dict[str, dict[str, Any]]) -> Path:
    _ensure_cache_dir()
    summary: dict[str, Any] = {
        'generated_at': datetime.now(timezone.utc).isoformat(),
        'tickers': list(records.keys()),
        'ticker_count': len(records),
        'extreme_count': sum(
            1 for r in records.values()
            if (r.get('signal') or {}).get('commercial_net_extreme')
        ),
    }
    index_path = _CACHE_DIR / CALENDAR_INDEX_FILENAME
    index_path.write_text(json.dumps(summary, indent=2, default=str), encoding='utf-8')
    return index_path


# ---------------------------------------------------------------------------
# CLI bootstrap (mirrors tools/cftc_cot_fetcher.py pattern)
# ---------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    import argparse
    parser = argparse.ArgumentParser(
        prog='alpha_engine/data_feeds/cftc_fetcher.py',
        description='Alpha-engine CFTC COT fetcher. Writes to alpha_engine/data/cftc_cot/.',
    )
    parser.add_argument('--tickers', help='Comma-separated yfinance tickers (default: all DEFAULT_CONTRACTS)')
    parser.add_argument('--limit', type=int, default=DEFAULT_FETCH_LIMIT)
    parser.add_argument('-v', '--verbose', action='store_true')
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format='%(asctime)s %(levelname)s %(name)s: %(message)s',
    )

    _ensure_cache_dir()
    if not _is_enabled():
        logger.warning('CFTC_COT_FETCHER_ENABLED != 1 — skipping fetch. Set it to 1 to enable.')
        return 0

    tickers = DEFAULT_CONTRACTS
    if args.tickers:
        tickers = {t: DEFAULT_CONTRACTS[t] for t in args.tickers.split(',') if t in DEFAULT_CONTRACTS}

    records: dict[str, dict[str, Any]] = {}
    for ticker, market_name in tickers.items():
        logger.info('Fetching CFTC COT for %s (%s)...', ticker, market_name)
        records[ticker] = fetch_cftc_contract(ticker, market_name, limit=args.limit)

    index_path = write_calendar_index(records)
    logger.info('Wrote calendar index: %s', index_path)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())