with open('alpha_engine/data_integrity_monitor.py', 'rb') as f:
    content = f.read()

# Fix 1: Lines 624-625 - escaped quotes in f-strings
old = b'''            print(f'Checked {result[\\\"total_symbols\\\"]} symbols: '
                  f'{len(diverged)} diverged, {len(clean)} clean')
            for sym, info in diverged.items():
                print(f'  WARNING {sym}: {info[\\\"divergence_pct\\\"]:.3%} divergence '
                      f'(canonical={info[\\\"canonical_price\\\"]:.6f})')'''

new = b'''            total = result['total_symbols']
            n_div = len(diverged)
            n_clean = len(clean)
            print(f'Checked {total} symbols: {n_div} diverged, {n_clean} clean')
            for sym, info in diverged.items():
                dp = info['divergence_pct']
                cp = info['canonical_price']
                print(f'  WARNING {sym}: {dp:.3%} divergence (canonical={cp:.6f})')'''

if old in content:
    content = content.replace(old, new)
    print('Fixed escaped-quote f-string in CLI --symbols branch')
else:
    print('ERROR: pattern not found for CLI fix!')
    import sys; sys.exit(1)

# Fix 2: Add warning when _check_binance_symbol_active returns None
# Find the detect_delisted_symbols function and add logging for None return
old_none_check = b'''        is_active = _check_binance_symbol_active(upper)
        if is_active is False:
            results[upper] = {
                'status': 'DELISTED',
                'reason': 'Symbol not found on Binance (likely delisted)',
                'detected_at': now,
                'evidence': 'Binance exchangeInfo 404',
                'method': 'binance_api',
            }
            continue'''

new_none_check = b'''        is_active = _check_binance_symbol_active(upper)
        if is_active is False:
            results[upper] = {
                'status': 'DELISTED',
                'reason': 'Symbol not found on Binance (likely delisted)',
                'detected_at': now,
                'evidence': 'Binance exchangeInfo 404',
                'method': 'binance_api',
            }
            continue
        elif is_active is None:
            # All exchanges blocked — flag as unverified rather than silently skipping
            results[upper] = {
                'status': 'UNVERIFIED',
                'reason': 'Could not verify symbol — all exchanges geo-blocked or unreachable',
                'detected_at': now,
                'evidence': 'All Binance mirror fetch attempts failed',
                'method': 'none',
            }
            log.warning(
                'data_integrity_monitor: symbol %s unverified (all exchanges blocked)',
                upper
            )
            continue'''

if old_none_check in content:
    content = content.replace(old_none_check, new_none_check)
    print('Added warning for unverified symbols (exchange blocked)')
else:
    print('Note: None-check pattern not found (may already be integrated)')

# Fix 3: Make lru_cache time-based with explicit expiration
# Replace @lru_cache with manual time-based cache
old_cache = b'''# Cache exchangeInfo for 5 minutes to avoid O(n^2) API calls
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
    return None'''

new_cache = b'''# Manual time-based cache (lru_cache doesn't support TTL)
_EXCHANGE_INFO_CACHE: tuple[float, Optional[dict]] | None = None
_EXCHANGE_INFO_TTL = 300  # 5 minutes


def _fetch_binance_exchange_info() -> Optional[dict]:
    '''Fetch and cache Binance exchangeInfo for 5 minutes to avoid O(n^2) API calls.'''
    global _EXCHANGE_INFO_CACHE
    now = time.time()

    if _EXCHANGE_INFO_CACHE is not None:
        cached_time, cached_data = _EXCHANGE_INFO_CACHE
        if now - cached_time < _EXCHANGE_INFO_TTL:
            return cached_data

    for base in BINANCE_SPOT_BASES:
        try:
            url = f'{base}/api/v3/exchangeInfo'
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read())
                _EXCHANGE_INFO_CACHE = (now, data)
                return data
        except Exception:
            continue
    return None'''

if old_cache in content:
    content = content.replace(old_cache, new_cache)
    print('Replaced lru_cache with time-based cache (5-min TTL)')
else:
    print('Note: lru_cache pattern not found')

# Remove unused lru_cache import
content = content.replace(b'from functools import lru_cache\n', b'')

with open('alpha_engine/data_integrity_monitor.py', 'wb') as f:
    f.write(content)
print('All fixes applied')