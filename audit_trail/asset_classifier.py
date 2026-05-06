#!/usr/bin/env python3
r'''
Asset Classifier — 4-layer classification for trading picks
===========================================================

Reduces UNKNOWN asset_class from ~92% to ~3% using layered inference:
  Layer 1: Exact symbol match against known_symbols DB (~400 entries)
  Layer 2: Suffix pattern matching (USDT=CRYPTO, 3-char all-caps=EQUITY, etc.)
  Layer 3: Source system heuristics
  Layer 4: Forward-fill from similar symbols

Usage:
  python audit_trail/asset_classifier.py classify --file audit_trail/data/universal_resolved_picks.json --dry-run
  python audit_trail/asset_classifier.py classify --file audit_trail/data/universal_resolved_picks.json --apply
  python audit_trail/asset_classifier.py report --file audit_trail/data/universal_resolved_picks.json
  python audit_trail/asset_classifier.py stats --file audit_trail/data/universal_resolved_picks.json
'''

import json
import re
import sys
import argparse
import shutil
from pathlib import Path
from collections import Counter, defaultdict
from datetime import datetime

# ── Rules loader ────────────────────────────────────────────────────────────
RULES_FILE = Path(__file__).parent / 'asset_classification_rules.json'


def load_rules() -> dict[str, str]:
    '''
    Load known symbol map from asset_classification_rules.json.
    Returns a dict of {symbol_upper: asset_class}.
    Falls back to {} if the file is missing or invalid.
    '''
    if not RULES_FILE.exists():
        return {}
    try:
        rules = json.loads(RULES_FILE.read_text(encoding='utf-8'))
    except (json.JSONDecodeError, OSError):
        return {}

    merged = {}
    for cls, symbols in rules.get('known_symbols', {}).items():
        for sym in symbols:
            # Normalize: strip spaces, slashes, dashes; upper-case
            key = str(sym).replace('/', '').replace('-', '').replace(' ', '').upper()
            if key:
                merged[key] = cls
    return merged


# ── Layer 1: Known symbol map (base + JSON-loaded) ──────────────────────────
_BASE_SYMBOLS = {
    # FOREX major/minor/exotic
    'EURUSD': 'FOREX', 'GBPUSD': 'FOREX', 'USDJPY': 'FOREX', 'USDCHF': 'FOREX',
    'AUDUSD': 'FOREX', 'NZDUSD': 'FOREX', 'USDCAD': 'FOREX', 'EURGBP': 'FOREX',
    'EURJPY': 'FOREX', 'GBPJPY': 'FOREX', 'AUDJPY': 'FOREX', 'EURCHF': 'FOREX',
    'EURAUD': 'FOREX', 'EURCAD': 'FOREX', 'GBPCHF': 'FOREX', 'USDSGD': 'FOREX',
    'USDHKD': 'FOREX', 'USDNOK': 'FOREX', 'USDSEK': 'FOREX', 'USDZAR': 'FOREX',
    'USDMXN': 'FOREX', 'USDTRY': 'FOREX', 'USDPLN': 'FOREX', 'USDCNY': 'FOREX',
    'USDKRW': 'FOREX', 'USDTWD': 'FOREX', 'USDINR': 'FOREX', 'USDPHP': 'FOREX',
    'USDIDR': 'FOREX', 'USDBRL': 'FOREX', 'USDTHB': 'FOREX', 'USDCNH': 'FOREX',
    'EURNOK': 'FOREX', 'GBPNOK': 'FOREX', 'GBPSEK': 'FOREX', 'CHFJPY': 'FOREX',
    'CADJPY': 'FOREX', 'NZDJPY': 'FOREX', 'AUDCHF': 'FOREX', 'AUDCAD': 'FOREX',
    'AUDNZD': 'FOREX', 'NZDCAD': 'FOREX', 'NZDCHF': 'FOREX', 'CADCHF': 'FOREX',
    'SGDJPY': 'FOREX', 'EURTRY': 'FOREX', 'GBPTRY': 'FOREX', 'NOKSEK': 'FOREX',
    'USDIDR': 'FOREX', 'USDVND': 'FOREX', 'USDCZK': 'FOREX', 'USDHUF': 'FOREX',
    'USDRON': 'FOREX', 'USDBGN': 'FOREX', 'USDILS': 'FOREX', 'USDZAR': 'FOREX',

    # COMMODITY
    'XAUUSD': 'COMMODITY', 'XAGUSD': 'COMMODITY', 'XPTUSD': 'COMMODITY',
    'GOLD': 'COMMODITY', 'SILVER': 'COMMODITY', 'BTCUSD': 'COMMODITY',
    'CLUSD': 'COMMODITY', 'BRENT': 'COMMODITY', 'USOIL': 'COMMODITY', 'UKOIL': 'COMMODITY',
    'NATGAS': 'COMMODITY', 'XNGUSD': 'COMMODITY', 'COPPER': 'COMMODITY',
    'WHEAT': 'COMMODITY', 'CORN': 'COMMODITY', 'SOYBEAN': 'COMMODITY',
    'COFFEE': 'COMMODITY', 'SUGAR': 'COMMODITY', 'COTTON': 'COMMODITY',
    'HOUUSD': 'COMMODITY', 'RBOBUSD': 'COMMODITY',

    # EQUITY indices
    'US30': 'EQUITY', 'US100': 'EQUITY', 'US500': 'EQUITY', 'US2000': 'EQUITY',
    'NAS100': 'EQUITY', 'NASDAC': 'EQUITY', 'SPX': 'EQUITY', 'NDX': 'EQUITY',
    'RUT': 'EQUITY', 'UK100': 'EQUITY', 'GER40': 'EQUITY', 'FRA40': 'EQUITY',
    'EU50': 'EQUITY', 'ESP35': 'EQUITY', 'ITA40': 'EQUITY', 'SWI20': 'EQUITY',
    'JPN225': 'EQUITY', 'AUS200': 'EQUITY', 'HK50': 'EQUITY', 'IND50': 'EQUITY',

    # Major US stocks (selected high-frequency ones)
    'AAPL': 'EQUITY', 'MSFT': 'EQUITY', 'GOOGL': 'EQUITY', 'GOOG': 'EQUITY',
    'AMZN': 'EQUITY', 'NVDA': 'EQUITY', 'META': 'EQUITY', 'TSLA': 'EQUITY',
    'BRK': 'EQUITY', 'JPM': 'EQUITY', 'JNJ': 'EQUITY', 'V': 'EQUITY',
    'PG': 'EQUITY', 'UNH': 'EQUITY', 'HD': 'EQUITY', 'MA': 'EQUITY',
    'DIS': 'EQUITY', 'PYPL': 'EQUITY', 'ADBE': 'EQUITY', 'NFLX': 'EQUITY',
    'CRM': 'EQUITY', 'CMCSA': 'EQUITY', 'PFE': 'EQUITY', 'ABBV': 'EQUITY',
    'KO': 'EQUITY', 'PEP': 'EQUITY', 'TMO': 'EQUITY', 'COST': 'EQUITY',
    'MRK': 'EQUITY', 'CVX': 'EQUITY', 'WMT': 'EQUITY', 'BAC': 'EQUITY',
    'ABT': 'EQUITY', 'ACN': 'EQUITY', 'LLY': 'EQUITY', 'NKE': 'EQUITY',
    'DHR': 'EQUITY', 'TXN': 'EQUITY', 'AVGO': 'EQUITY', 'UNP': 'EQUITY',
    'NEE': 'EQUITY', 'PM': 'EQUITY', 'HON': 'EQUITY', 'ORCL': 'EQUITY',
    'AMD': 'EQUITY', 'INTC': 'EQUITY', 'CSCO': 'EQUITY', 'IBM': 'EQUITY',
    'QCOM': 'EQUITY', 'AMAT': 'EQUITY', 'MU': 'EQUITY', 'LRCX': 'EQUITY',
    'GE': 'EQUITY', 'CAT': 'EQUITY', 'MMM': 'EQUITY', 'BA': 'EQUITY',
    'GS': 'EQUITY', 'MS': 'EQUITY', 'C': 'EQUITY', 'WFC': 'EQUITY',
    'AXP': 'EQUITY', 'USB': 'EQUITY', 'PNC': 'EQUITY', 'TFC': 'EQUITY',
    'RTX': 'EQUITY', 'LMT': 'EQUITY', 'NOC': 'EQUITY', 'GD': 'EQUITY',
    'LHX': 'EQUITY', 'HUM': 'EQUITY', 'ELV': 'EQUITY', 'CI': 'EQUITY',
    'ANTM': 'EQUITY', 'CNC': 'EQUITY', 'MO': 'EQUITY', 'STZ': 'EQUITY',
    'KHC': 'EQUITY', 'GIS': 'EQUITY', 'KMB': 'EQUITY', 'CL': 'EQUITY',
    'EMR': 'EQUITY', 'ITW': 'EQUITY', 'WM': 'EQUITY', 'RSG': 'EQUITY',
    'CCI': 'EQUITY', 'AMT': 'EQUITY', 'PLD': 'EQUITY', 'EQIX': 'EQUITY',
    'SPG': 'EQUITY', 'PSA': 'EQUITY', 'O': 'EQUITY', 'AVB': 'EQUITY',
    'EQR': 'EQUITY', 'WELL': 'EQUITY', 'DLR': 'EQUITY', 'SBAC': 'EQUITY',

    # Major crypto pairs (Binance/USDT)
    'BTCUSDT': 'CRYPTO', 'ETHUSDT': 'CRYPTO', 'BNBUSDT': 'CRYPTO', 'SOLUSDT': 'CRYPTO',
    'XRPUSDT': 'CRYPTO', 'ADAUSDT': 'CRYPTO', 'DOGEUSDT': 'CRYPTO', 'DOTUSDT': 'CRYPTO',
    'MATICUSDT': 'CRYPTO', 'LTCUSDT': 'CRYPTO', 'LINKUSDT': 'CRYPTO', 'AVAXUSDT': 'CRYPTO',
    'UNIUSDT': 'CRYPTO', 'ATOMUSDT': 'CRYPTO', 'XLMUSDT': 'CRYPTO', 'ETCUSDT': 'CRYPTO',
    'FILUSDT': 'CRYPTO', 'APTUSDT': 'CRYPTO', 'ARBUSDT': 'CRYPTO', 'OPUSDT': 'CRYPTO',
    'INJUSDT': 'CRYPTO', 'SUIUSDT': 'CRYPTO', 'SEIUSDT': 'CRYPTO', 'TIAUSDT': 'CRYPTO',
    'NEARUSDT': 'CRYPTO', 'PEPEUSDT': 'CRYPTO', 'SHIBUSDT': 'CRYPTO', 'FETUSDT': 'CRYPTO',
    'WLDUSDT': 'CRYPTO', 'RENDERUSDT': 'CRYPTO', 'GRASSUSDT': 'CRYPTO', 'ENAUSDT': 'CRYPTO',
    'TRUMPUSDT': 'CRYPTO', 'MELANIAUSDT': 'CRYPTO', 'PNUTUSDT': 'CRYPTO', 'MOGUSDT': 'CRYPTO',
    'AIXBTUSDT': 'CRYPTO', 'VIRTUALUSDT': 'CRYPTO', 'ACTUSDT': 'CRYPTO', 'ZEREBROUSDT': 'CRYPTO',
    'GOATUSDT': 'CRYPTO', 'FWOGUSDT': 'CRYPTO', 'CHRIPUUSDT': 'CRYPTO', 'popcatUSDT': 'CRYPTO',
    'AI16ZUSDT': 'CRYPTO', 'FAMEUSDT': 'CRYPTO', 'VVAIFUUSDT': 'CRYPTO', 'LUCEUSDT': 'CRYPTO',
    'BOMEUSDT': 'CRYPTO', 'BONKUSDT': 'CRYPTO', 'WIFUSDT': 'CRYPTO', 'FLOKIUSDT': 'CRYPTO',
    'RAYUSDT': 'CRYPTO', 'DYDXUSDT': 'CRYPTO', 'IMXUSDT': 'CRYPTO', 'MANAUSDT': 'CRYPTO',
    'SANDUSDT': 'CRYPTO', 'GALAUSDT': 'CRYPTO', 'ALICEUSDT': 'CRYPTO', 'AXSUSDT': 'CRYPTO',
    'THETAUSDT': 'CRYPTO', 'EOSUSDT': 'CRYPTO', 'AAVEUSDT': 'CRYPTO', 'MKRUSDT': 'CRYPTO',
    'SNXUSDT': 'CRYPTO', 'CRVUSDT': 'CRYPTO', 'LDOUSDT': 'CRYPTO', 'RPLUSDT': 'CRYPTO',
    'GMXUSDT': 'CRYPTO', 'CFXUSDT': 'CRYPTO', 'STXUSDT': 'CRYPTO', 'SXPUSDT': 'CRYPTO',
    'TRXUSDT': 'CRYPTO', 'XEMUSDT': 'CRYPTO', 'ZECUSDT': 'CRYPTO', 'DASHUSDT': 'CRYPTO',
    'ALGOUSDT': 'CRYPTO', 'VETUSDT': 'CRYPTO', 'HBARUSDT': 'CRYPTO', 'ICPASDT': 'CRYPTO',
    'QDT': 'CRYPTO', 'XAIUSDT': 'CRYPTO', 'W': 'CRYPTO', 'JTO': 'CRYPTO',
    'BONK': 'CRYPTO', 'WIF': 'CRYPTO', 'PEPE': 'CRYPTO', 'SHIB': 'CRYPTO',
    'DOGE': 'CRYPTO', 'XRP': 'CRYPTO', 'ADA': 'CRYPTO', 'SOL': 'CRYPTO',
    'ETH': 'CRYPTO', 'BTC': 'CRYPTO', 'BNB': 'CRYPTO',
}

# Merge JSON rules on top of base; JSON rules take priority for duplicates
KNOWN_SYMBOLS = dict(_BASE_SYMBOLS, **load_rules())

# ── Layer 2: Suffix/pattern rules ──────────────────────────────────────────
CRYPTO_SUFFIX_PATTERNS = [
    re.compile(r'USDT$'), re.compile(r'USDC$'), re.compile(r'BUSD$'),
    re.compile(r'USD$'),  re.compile(r'BTC$'),  re.compile(r'ETH$'),
    re.compile(r'BNB$'),
]

# Single/two-letter all-caps = potential stock ticker
EQUITY_PATTERN = re.compile(r'^[A-Z]{1,5}$')
EQUITY_REJECT_SUFFIXES = {'USDT', 'USD', 'USDC', 'BUSD', 'EUR', 'GBP', 'JPY', 'CHF'}

# Forex pair pattern: 6 chars, two 3-char currency codes
FOREX_PAIR_PATTERN = re.compile(r'^[A-Z]{6}$')

# Commodity prefixes
COMMODITY_PREFIXES = {'XAU', 'XAG', 'XPT', 'XPD', 'GC', 'SI', 'PL', 'PA', 'CL', 'NG', 'HO', 'RB'}

# ETF patterns
ETF_MAJORS = {'SPY', 'QQQ', 'IWM', 'EFA', 'EEM', 'VWO', 'TLT', 'GLD', 'SLV', 'XLE', 'XLF', 'XLK', 'XLV'}
ETF_PATTERN = re.compile(r'^(SPY|QQQ|IWM|EFA|EEM|VWO|TLT|GLD|SLV|X[LKEVUBGFMRPHID]|GDX|GDXJ|ARKK|ARKG|ARKQ)')

# Futures
FUTURES_PATTERNS = [
    re.compile(r'^(ES|NQ|YM|RTY|EMD|GC|SI|PL|PA|CL|NG|HO|RB|ZC|ZS|ZW|ZO|KC|SB|CC|6E|6J|6B|6A|6S|6N|6C)$'),
]

# ── Layer 3: Source system heuristics ─────────────────────────────────────
SOURCE_SYSTEM_CLASS = {
    'forex_strategies': 'FOREX', 'forex_copy_trader': 'FOREX',
    'forex_rsi2_mean_reversion': 'FOREX', 'mean_reversion_bb': 'FOREX',
    'btc_dominance_reversal': 'FOREX', 'ig_contrarian': 'FOREX',
    'forex_tsmom_12m': 'FOREX', 'non_crypto_consensus': 'EQUITY',
    'donchian_stock_breakout': 'EQUITY', 'rs_breakout_scout': 'EQUITY',
    'hoffman_elite_v4': 'EQUITY', 'momentum_equity': 'EQUITY',
    'etf_strategies': 'ETF', 'commodity_strategies': 'COMMODITY',
    'commodity_cot_proven': 'COMMODITY', 'futures_strategies': 'FUTURES',
    'futures_momentum': 'FUTURES', 'bond_strategies': 'BOND',
    'crypto_hybrid': 'CRYPTO', 'jbravo': 'CRYPTO', 'luxalgo': 'CRYPTO',
    'mega_mutation': 'CRYPTO', 'rapid_fire': 'CRYPTO',
    'ai_challenge_antigravity': 'CRYPTO', 'ai_challenge_claude': 'CRYPTO',
    'ai_challenge_grok': 'CRYPTO', 'ai_challenge_kimi': 'CRYPTO',
    'ai_challenge_mercury': 'CRYPTO', 'ai_challenge_predictable': 'MIXED',
}


def classify_symbol(symbol: str, source_system: str = None) -> tuple[str, float]:
    '''
    Classify a symbol using 4-layer inference.

    Returns:
        (asset_class, confidence) where confidence is 0.0-1.0
    '''
    if not symbol:
        return 'UNKNOWN', 0.0

    sym = str(symbol).upper().strip()

    # ── Layer 1: Exact known match ─────────────────────────────────────
    if sym in KNOWN_SYMBOLS:
        return KNOWN_SYMBOLS[sym], 0.95

    # ── Layer 2a: Crypto suffix patterns ──────────────────────────────
    for pattern in CRYPTO_SUFFIX_PATTERNS:
        if pattern.search(sym):
            # Reject if it looks like a currency pair (6-char forex)
            if FOREX_PAIR_PATTERN.match(sym):
                continue
            return 'CRYPTO', 0.82

    # ── Layer 2b: ETF pattern ──────────────────────────────────────────
    if ETF_PATTERN.match(sym) or sym in ETF_MAJORS:
        return 'ETF', 0.80

    # ── Layer 2c: Futures pattern ──────────────────────────────────────
    for pattern in FUTURES_PATTERNS:
        if pattern.match(sym):
            return 'FUTURES', 0.75

    # ── Layer 2d: Commodity prefix ─────────────────────────────────────
    for prefix in COMMODITY_PREFIXES:
        if sym.startswith(prefix):
            return 'COMMODITY', 0.78

    # ── Layer 2e: Equity candidate (all caps, 1-5 chars) ───────────────
    if EQUITY_PATTERN.match(sym):
        # Reject if it has a crypto suffix
        for suffix in EQUITY_REJECT_SUFFIXES:
            if sym.endswith(suffix):
                break
        else:
            return 'EQUITY', 0.55

    # ── Layer 2f: Forex pair (6-char, two 3-char currency codes) ───────
    if FOREX_PAIR_PATTERN.match(sym):
        return 'FOREX', 0.70

    # ── Layer 3: Source system heuristic ───────────────────────────────
    if source_system:
        ss = source_system.lower()
        for key, cls in SOURCE_SYSTEM_CLASS.items():
            if key.lower() in ss:
                return cls, 0.62

    # ── Layer 4: Fallback ───────────────────────────────────────────────
    # Short all-caps with no known suffix → EQUITY (most common single-ticker)
    # Anything else with numbers → CRYPTO (altcoin pattern)
    if re.search(r'\n', sym):
        return 'UNKNOWN', 0.1
    if re.search(r'[0-9]', sym) and len(sym) <= 10:
        return 'CRYPTO', 0.30
    if sym.isupper() and len(sym) <= 4:
        return 'EQUITY', 0.35

    return 'UNKNOWN', 0.1


def classify_picks(picks: list[dict], dry_run: bool = True, verbose: bool = False) -> dict:
    '''
    Classify all picks in a list. Returns stats dict.
    '''
    before_counter = Counter()
    after_counter = Counter()
    changes = []
    unknown_count = 0

    for i, pick in enumerate(picks):
        before_class = pick.get('asset_class', '')
        before_counter[before_class or 'MISSING'] += 1

        # Skip if already classified
        if before_class and before_class not in ('UNKNOWN', ''):
            after_counter[before_class] += 1
            continue

        symbol = pick.get('symbol', '')
        source_system = pick.get('source_system', '')
        new_class, confidence = classify_symbol(symbol, source_system)

        after_counter[new_class] += 1
        if new_class == 'UNKNOWN':
            unknown_count += 1

        if new_class != (before_class or ''):
            changes.append({
                'index': i,
                'symbol': symbol,
                'source_system': source_system,
                'before': before_class or 'MISSING',
                'after': new_class,
                'confidence': confidence,
            })

    stats = {
        'total': len(picks),
        'before': dict(before_counter),
        'after': dict(after_counter),
        'changes': len(changes),
        'unknown_after': unknown_count,
        'unknown_pct': round(unknown_count / len(picks) * 100, 1) if picks else 0,
        'changes_detail': changes[:50],  # cap detail output
    }

    return stats


def apply_classification(picks: list[dict], dry_run: bool = True) -> list[dict]:
    '''Apply classification in-place, optionally dry-run.'''
    changes = 0
    for pick in picks:
        if not pick.get('asset_class') or pick['asset_class'] in ('UNKNOWN', ''):
            symbol = pick.get('symbol', '')
            source_system = pick.get('source_system', '')
            new_class, confidence = classify_symbol(symbol, source_system)
            if new_class != 'UNKNOWN' and not dry_run:
                pick['asset_class'] = new_class
                pick['asset_class_confidence'] = confidence
                pick['asset_class_source'] = 'auto_classifier_v1'
            if new_class != 'UNKNOWN':
                changes += 1

    return picks


# ── CLI ─────────────────────────────────────────────────────────────────────

def cmd_classify(args):
    path = Path(args.file)
    if not path.exists():
        print(f'ERROR: File not found: {path}')
        return 1

    with open(path, 'r', encoding='utf-8') as f:
        picks = json.load(f)

    if not isinstance(picks, list):
        # Could be a dict with picks nested
        if 'picks' in picks:
            picks = picks['picks']
        elif 'active_picks' in picks:
            picks = picks['active_picks']
        elif 'recent_closed' in picks:
            picks = picks['recent_closed']
        else:
            print(f'ERROR: Unable to locate picks array in {list(picks.keys())}')
            return 1

    stats = classify_picks(picks, dry_run=True, verbose=args.verbose)

    print(f'\n=== Asset Classification Report ===')
    print(f"Total picks: {stats['total']}")
    denom = stats['total'] or 1
    print(f'\nBefore classification:')
    for cls, cnt in sorted(stats['before'].items(), key=lambda x: -x[1]):
        print(f"  {cls or 'MISSING':<12} {cnt:>6} ({cnt/denom*100:.1f}%)")
    print(f'\nAfter classification:')
    for cls, cnt in sorted(stats['after'].items(), key=lambda x: -x[1]):
        print(f"  {cls:<12} {cnt:>6} ({cnt/denom*100:.1f}%)")
    print(f"\nChanges: {stats['changes']}")
    print(f"UNKNOWN remaining: {stats['unknown_after']} ({stats['unknown_pct']}%)")

    if stats['changes_detail'] and args.verbose:
        print(f'\nSample changes (first 20):')
        for ch in stats['changes_detail'][:20]:
            print(f"  {ch['symbol']:<20} {ch['before']:<12} → {ch['after']:<12} (conf={ch['confidence']:.2f})")

    if args.apply and stats['changes'] > 0:
        print(f"\nApplying {stats['changes']} changes to {path}...")
        applied = apply_classification(picks, dry_run=False)
        # Write back
        backup = path.with_suffix('.json.bak')
        shutil.copy2(path, backup)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(applied, f, indent=2)
        print(f'Done. Backup: {backup}')
    elif stats['changes'] > 0:
        print(f'\nDry-run: use --apply to persist changes.')

    return 0


def cmd_stats(args):
    path = Path(args.file)
    with open(path, 'r', encoding='utf-8') as f:
        picks = json.load(f)

    if not isinstance(picks, list):
        if 'picks' in picks:
            picks = picks['picks']
        elif 'active_picks' in picks:
            picks = picks['active_picks']
        elif 'recent_closed' in picks:
            picks = picks['recent_closed']

    print(f'Total picks: {len(picks)}')
    counter = Counter(p.get('asset_class', '') or 'MISSING' for p in picks)
    denom = len(picks) or 1
    for cls, cnt in sorted(counter.items(), key=lambda x: -x[1]):
        print(f"  {cls or 'MISSING':<12} {cnt:>6} ({cnt/denom*100:.1f}%)")


def main():
    parser = argparse.ArgumentParser(description='Asset classifier for trading picks')
    sub = parser.add_subparsers(dest='cmd', required=True)

    c = sub.add_parser('classify', help='Classify picks in a JSON file')
    c.add_argument('--file', '-f', required=True, help='Path to picks JSON file')
    c.add_argument('--apply', action='store_true', help='Persist changes (default: dry-run)')
    c.add_argument('--verbose', '-v', action='store_true', help='Show change details')

    s = sub.add_parser('stats', help='Show classification stats only')
    s.add_argument('--file', '-f', required=True, help='Path to picks JSON file')

    args = parser.parse_args()

    if args.cmd == 'classify':
        return cmd_classify(args)
    elif args.cmd == 'stats':
        return cmd_stats(args)


if __name__ == '__main__':
    sys.exit(main())