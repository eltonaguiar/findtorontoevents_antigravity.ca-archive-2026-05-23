# flake8: noqa
# ─────────────────────────────────────────────────────────────────────────────
# ALPHA_ENGINE — Configuration
# Copied from .kilo/worktrees/stump-cycle/alpha_engine/config.py on 2026-05-07
# Reason: Missing from main alpha_engine/ directory (root scanner blocker)
# ─────────────────────────────────────────────────────────────────────────────

from __future__ import annotations
import json
import os
from pathlib import Path

# ── Paths ──────────────────────────────────────────────────────────────────
ENGINE_DIR = Path(__file__).resolve().parent
DATA_DIR   = ENGINE_DIR /  'data'
DB_PATH    = DATA_DIR   /  'alpha.db'

# ── Capital & position sizing ────────────────────────────────────────────────
STARTING_CAPITAL = 10_000.0
MAX_RISK_PER_TRADE       = 0.02    # 2% of capital per trade
MAX_ALLOCATION_PER_PICK  = 0.15    # max 15% in any single pick
MAX_TOTAL_EXPOSURE       = 0.80
MAX_CORRELATED_EXPOSURE  = 0.40
# ── Kimi HIGH: Correlation cap ───────────────────────────────────────────────
# KIMI RISK-CONC-001: Enforce 0.50 correlation cap (current 0.75 actual)
# KIMI RISK-CONC-002: 15% max per sector exposure
CORRELATION_CAP        = 0.50  # max allowed correlation between active picks
MAX_SECTOR_EXPOSURE_PCT = 15.0  # 15% max per sector
# ── Kimi CRITICAL: Tail Hedge ────────────────────────────────────────────────
# KIMI RISK-TAIL-001: kurtosis=77.1 = 25.7x normal tail risk → mandatory 5% tail hedge
TAIL_HEDGE_ALLOCATION_PCT = 5.0  # 5% mandatory tail hedge (options, puts, or low-beta assets)
MAX_OPEN_PICKS           = 20
MAX_PICKS_PER_STRATEGY   = 3
MAX_PICKS_PER_SYMBOL     = 1
MAX_PICKS_PER_SECTOR     = 3
KELLY_CAP                = 0.05
# Kimi Risk Review (2026-05-07): Kelly incompatible with kurtosis=77.1 (25.7x normal tail risk)
# Primary method: 0.5% hard cap per trade. Kelly is decorative/informational only.
PER_TRADE_RISK_CAP_PCT  = 0.5   # 0.5% hard cap per trade (primary sizing method)

# ── Kimi CRITICAL: Circuit Breakers ──────────────────────────────────────────
# KIMI RISK-CB-001/003: HALT recovery + daily/weekly loss limits
# kurtosis=77.1 demands independent circuit breakers
DAILY_LOSS_LIMIT_PCT  = 3.0    # -3% daily portfolio loss → HARD STOP for the day
WEEKLY_LOSS_LIMIT_PCT = 5.0    # -5% weekly portfolio loss → HARD STOP for the week
HALT_COOLDOWN_HOURS   = 24     # mandatory 24h cooldown after HALT triggered
HALT_RECOVERY_SIZE_PCT = 25.0  # 25% of normal size for first 30 trades after HALT

# ── API endpoints (public, no auth) ─────────────────────────────────────────
BINANCE_BASE         = 'https://api.binance.com'
BINANCE_FUTURES_BASE = 'https://fapi.binance.com'
BYBIT_BASE           = 'https://api.bybit.com'
OKEX_BASE            = 'https://www.okx.com'
COINGECKO_BASE       = 'https://api.coingecko.com/api/v3'
CRYPTOCOMPARE_BASE   = 'https://min-api.cryptocompare.com/data'
FEAR_GREED_URL       = 'https://api.alternative.me/fng/'

# ── Symbol universes ─────────────────────────────────────────────────────────
CRYPTO_SYMBOLS = {
    'BTC-USD':    {'name': 'Bitcoin',     'binance': 'BTCUSDT',  'cat': 'crypto'},
    'ETH-USD':    {'name': 'Ethereum',    'binance': 'ETHUSDT',  'cat': 'crypto'},
    'SOL-USD':    {'name': 'Solana',      'binance': 'SOLUSDT',  'cat': 'crypto'},
    'BNB-USD':    {'name': 'BNB',         'binance': 'BNBUSDT',  'cat': 'crypto'},
    'XRP-USD':    {'name': 'XRP',         'binance': 'XRPUSDT',  'cat': 'crypto'},
    'ADA-USD':    {'name': 'Cardano',     'binance': 'ADAUSDT',  'cat': 'crypto'},
    'AVAX-USD':   {'name': 'Avalanche',   'binance': 'AVAXUSDT', 'cat': 'crypto'},
    'LINK-USD':   {'name': 'Chainlink',   'binance': 'LINKUSDT', 'cat': 'crypto'},
    'DOT-USD':    {'name': 'Polkadot',    'binance': 'DOTUSDT',  'cat': 'crypto'},
    'DOGE-USD':   {'name': 'Dogecoin',    'binance': 'DOGEUSDT', 'cat': 'meme'},
    'LTC-USD':    {'name': 'Litecoin',    'binance': 'LTCUSDT',  'cat': 'crypto'},
    'UNI-USD':    {'name': 'Uniswap',     'binance': 'UNIUSDT',  'cat': 'crypto'},
    'AAVE-USD':   {'name': 'Aave',        'binance': 'AAVEUSDT', 'cat': 'crypto'},
    'MATIC-USD':  {'name': 'Polygon',     'binance': 'MATicusDT', 'cat': 'crypto'},
    'SHIB-USD':   {'name': 'Shiba Inu',   'binance': 'SHIBUSDT', 'cat': 'meme'},
    'NEAR-USD':   {'name': 'NEAR',        'binance': 'NEARUSDT', 'cat': 'crypto'},
    'ATOM-USD':   {'name': 'Cosmos',      'binance': 'ATOMUSDT', 'cat': 'crypto'},
    'APT-USD':    {'name': 'Aptos',       'binance': 'APTUSDT',  'cat': 'crypto'},
    'FIL-USD':    {'name': 'Filecoin',    'binance': 'FILUSDT',  'cat': 'crypto'},
    'XLM-USD':    {'name': 'Stellar',     'binance': 'XLMUSDT',  'cat': 'crypto'},
    'BCH-USD':    {'name': 'Bitcoin Cash','binance': 'BCHUSDT',  'cat': 'crypto'},
    'ETC-USD':    {'name': 'Ethereum Cls','binance': 'ETCUSDT',  'cat': 'crypto'},
    'HBAR-USD':   {'name': 'Hedera',      'binance': 'HBARUSDT', 'cat': 'crypto'},
    'CRO-USD':    {'name': 'Cronos',      'binance': 'CROUSDT',  'cat': 'crypto'},
    'VET-USD':    {'name': 'VeChain',     'binance': 'VETUSDT',  'cat': 'crypto'},
    'ALGO-USD':   {'name': 'Algorand',    'binance': 'ALGOUSDT', 'cat': 'crypto'},
    'SAND-USD':   {'name': 'Sandbox',     'binance': 'SANDUSDT', 'cat': 'crypto'},
    'MANA-USD':   {'name': 'Decentraland','binance': 'MANAUSDT', 'cat': 'crypto'},
    'AXS-USD':    {'name': 'Axie Infin.','binance': 'AXSUSDT',  'cat': 'crypto'},
    'AAVE-USD':   {'name': 'Aave',        'binance': 'AAVEUSDT', 'cat': 'defi'},
    'MKR-USD':    {'name': 'Maker',       'binance': 'MKRUSDT',  'cat': 'defi'},
    'SNX-USD':    {'name': 'Synthetix',   'binance': 'SNXUSDT',  'cat': 'defi'},
    'CRV-USD':    {'name': 'Curve',       'binance': 'CRVUSDT',  'cat': 'defi'},
    'LDO-USD':    {'name': 'Lido',        'binance': 'LDOUSDT',  'cat': 'defi'},
    'INJ-USD':    {'name': 'Injective',   'binance': 'INJUSDT',  'cat': 'l1'},
    'TIA-USD':    {'name': 'Celestia',    'binance': 'TIAUSDT',  'cat': 'l1'},
    'SEI-USD':    {'name': 'Sei',         'binance': 'SEIUSDT',  'cat': 'l1'},
    'STX-USD':    {'name': 'Stacks',      'binance': 'STXUSDT',  'cat': 'l1'},
    'IMX-USD':    {'name': 'ImmutableX',  'binance': 'IMXUSDT',  'cat': 'l2'},
    'ARB-USD':    {'name': 'Arbitrum',    'binance': 'ARBUSDT',  'cat': 'l2'},
    'OP-USD':     {'name': 'Optimism',    'binance': 'OPUSDT',   'cat': 'l2'},
    'STRK-USD':   {'name': 'Starknet',    'binance': 'STRKUSDT', 'cat': 'l2'},
    'PEPE-USD':   {'name': 'Pepe',        'binance': 'PEPEUSDT', 'cat': 'meme'},
    'WIF-USD':    {'name': 'dogwifhat',   'binance': 'WIFUSDT',  'cat': 'meme'},
    'BONK-USD':   {'name': 'Bonk',        'binance': 'BONKUSDT', 'cat': 'meme'},
    'FLOKI-USD':  {'name': 'Floki',       'binance': 'FLOKIUSDT','cat': 'meme'},
    'SHIB-USD':   {'name': 'Shiba Inu',   'binance': 'SHIBUSDT', 'cat': 'meme'},
    'RENDER-USD': {'name': 'Render',      'binance': 'RENDERUSDT','cat': 'ai'},
    'FET-USD':    {'name': 'Fetch.ai',    'binance': 'FETUSDT',  'cat': 'ai'},
    'TAO-USD':    {'name': 'Bittensor',   'binance': 'TAOUSDT',  'cat': 'ai'},
    'NEIRO-USD':  {'name': 'Neiro',       'binance': 'NEIROUSDT','cat': 'meme'},
}

FOREX_SYMBOLS = {
    'EURUSD=X': {'name': 'EUR/USD', 'cat': 'forex', 'base': 'EUR', 'quote': 'USD'},
    'GBPUSD=X': {'name': 'GBP/USD', 'cat': 'forex', 'base': 'GBP', 'quote': 'USD'},
    'USDJPY=X': {'name': 'USD/JPY', 'cat': 'forex', 'base': 'USD', 'quote': 'JPY'},
    'AUDUSD=X': {'name': 'AUD/USD', 'cat': 'forex', 'base': 'AUD', 'quote': 'USD'},
    'USDCAD=X': {'name': 'USD/CAD', 'cat': 'forex', 'base': 'USD', 'quote': 'CAD'},
    'NZDUSD=X': {'name': 'NZD/USD', 'cat': 'forex', 'base': 'NZD', 'quote': 'USD'},
    'USDCHF=X': {'name': 'USD/CHF', 'cat': 'forex', 'base': 'USD', 'quote': 'CHF'},
    'EURJPY=X': {'name': 'EUR/JPY', 'cat': 'forex', 'base': 'EUR', 'quote': 'JPY'},
    'GBPJPY=X': {'name': 'GBP/JPY', 'cat': 'forex', 'base': 'GBP', 'quote': 'JPY'},
}

EQUITY_SYMBOLS = {
    'AAPL':  {'name': 'Apple',      'cat': 'stock'},
    'MSFT':  {'name': 'Microsoft',  'cat': 'stock'},
    'NVDA':  {'name': 'Nvidia',     'cat': 'stock'},
    'TSLA':  {'name': 'Tesla',      'cat': 'stock'},
    'AMZN':  {'name': 'Amazon',     'cat': 'stock'},
    'GOOGL': {'name': 'Alphabet',   'cat': 'stock'},
    'META':  {'name': 'Meta',       'cat': 'stock'},
    'AMD':   {'name': 'AMD',        'cat': 'stock'},
    'SPY':   {'name': 'S&P 500 ETF','cat': 'etf'},
    'QQQ':   {'name': 'Nasdaq 100', 'cat': 'etf'},
    'PLTR':  {'name': 'Palantir',   'cat': 'penny'},
    'SOFI':  {'name': 'SoFi',       'cat': 'penny'},
    'RIVN':  {'name': 'Rivian',     'cat': 'penny'},
    'LCID':  {'name': 'Lucid',      'cat': 'penny'},
    'GME':   {'name': 'GameStop',   'cat': 'meme'},
    'AMC':   {'name': 'AMC',        'cat': 'meme'},
    'COIN':  {'name': 'Coinbase',   'cat': 'stock'},
}

COMMODITY_SYMBOLS = {
    'GC=F': {'name': 'Gold',         'cat': 'commodity'},
    'SI=F': {'name': 'Silver',       'cat': 'commodity'},
    'NG=F': {'name': 'Natural Gas',  'cat': 'commodity'},
    'HG=F': {'name': 'Copper',       'cat': 'commodity'},
    'ZC=F': {'name': 'Corn',         'cat': 'commodity'},
    'ZW=F': {'name': 'Wheat',        'cat': 'commodity'},
}

ETF_SYMBOLS = {
    'XLK':  {'name': 'Technology',   'cat': 'etf'},
    'XLF':  {'name': 'Financial',    'cat': 'etf'},
    'XLE':  {'name': 'Energy',       'cat': 'etf'},
    'XLV':  {'name': 'Healthcare',   'cat': 'etf'},
    'GLD':  {'name': 'Gold ETF',     'cat': 'etf'},
    'SLV':  {'name': 'Silver ETF',   'cat': 'etf'},
    'TLT':  {'name': '20Y Treasury', 'cat': 'bond'},
    'IWM':  {'name': 'Russell 2000', 'cat': 'etf'},
}

# Convenience: all symbols in one dict
ALL_SYMBOLS = {**CRYPTO_SYMBOLS, **FOREX_SYMBOLS, **EQUITY_SYMBOLS,
               **COMMODITY_SYMBOLS, **ETF_SYMBOLS}

# Sector map (exempt btc/eth/forex from per-sector cap)
SECTOR_MAP: dict[str, str] = {
    'BTCUSDT': 'btc', 'ETHUSDT': 'eth',
    'EURUSD=X': 'forex', 'GBPUSD=X': 'forex',
}
SECTOR_CAP_EXEMPT = {'btc', 'eth', 'forex'}

# ── Risk parameters per category ─────────────────────────────────────────────
CATEGORY_RISK = {
    'crypto':    (-0.08,  0.15, 7),
    'meme':      (-0.15,  0.35, 3),
    'penny':     (-0.12,  0.25, 5),
    'forex':     (-0.002, 0.003, 7),
    'stock':     (-0.06,  0.12, 10),
    'equity':    (-0.03,  0.05, 14),
    'commodity': (-0.05,  0.10, 14),
    'etf':       (-0.05,  0.10, 15),
    'bond':      (-0.03,  0.06, 20),
}

TRAILING_STOP = {
    'crypto': 0.10, 'meme': 0.15, 'penny': 0.10,
    'forex':  0.02, 'stock': 0.06, 'equity': 0.04,
    'commodity': 0.08, 'etf': 0.06,
}
TRAIL_ACTIVATE_PCT = 0.04

# ── Strategy families ────────────────────────────────────────────────────────
INDICATOR_FAMILIES = {'momentum', 'trend', 'volume', 'sentiment',
                      'on_chain', 'structure', 'volatility'}

STRATEGY_FAMILIES: dict[str, str] = {
    'btc_ichimoku_cloud':            'trend',
    'btc_200d_sma_bounce':           'trend',
    'crypto_fear_greed_contrarian':   'sentiment',
    'funding_rate_extreme':          'sentiment',
    'wyckoff_accumulation':          'structure',
    'smart_money_fvg':               'structure',
    'rsi_hidden_divergence':         'momentum',
    'crypto_breakout_volume':        'volume',
    'stochrsi_oversold_bounce':      'momentum',
    'hurst_mean_reversion':          'volatility',
    'entropy_adaptive_rsi':          'momentum',
    'coingecko_trending_volume':     'volume',
    'altcoin_season_rotation':       'momentum',
    'ape_wisdom_social_momentum':    'sentiment',
    'btc_dominance_reversal':        'sentiment',
    'connors_rsi2_crypto':           'momentum',
    'funding_rate_carry':            'sentiment',
    'funding_rate_arbitrage':        'sentiment',
    'oi_funding_squeeze':            'sentiment',
    'liquidation_cascade_bottom':    'structure',
    'cross_sectional_momentum':      'momentum',
    'atr_volatility_breakout':       'volatility',
    'whale_accumulation_detector':   'volume',
    'multi_timeframe_ema_stack':     'trend',
    'rsi_macd_confluence':           'momentum',
    # Forex
    'carry_trade_momentum':          'sentiment',
    'forex_mean_reversion_200d':     'trend',
    'forex_bollinger_squeeze':       'volatility',
    'forex_rsi2_mean_reversion':     'momentum',
    'cot_positioning':               'sentiment',
    # Equities
    'momentum_factor_12m':           'momentum',
    'penny_volume_breakout':         'volume',
    'quality_value_composite':       'momentum',
    'support_resistance_bounce':     'structure',
    'connors_rsi2_scanner':          'momentum',
    # Commodities
    'gold_momentum':                 'momentum',
    'silver_mean_reversion':         'volatility',
    # On-chain
    'mvrv_sma_proxy':                'on_chain',
    'hash_ribbon_buy':               'on_chain',
    'stablecoin_buying_power':       'on_chain',
    'nvt_overvaluation':             'on_chain',
    # Statistical
    'multi_sigma_reversal':          'volatility',
    'bollinger_keltner_squeeze_breakout': 'volatility',
    'volume_profile_poc_reversion':  'volume',
    # Pattern
    'fractal_sr_bounce':             'structure',
    'head_shoulders_detector':       'structure',
    # Carry
    'cross_exchange_basis_carry':    'carry',
    'funding_rate_carry_pro':        'sentiment',
}

# ── Global flags ─────────────────────────────────────────────────────────────
BINANCE_FUTURES_DISABLED = os.environ.get('DISABLE_BINANCE_FUTURES') == '1'
BINANCE_DISABLED         = os.environ.get('DISABLE_BINANCE')         == '1'
OBI_SHADOW_MODE          = False

# ── Fast mode ─────────────────────────────────────────────────────────────────
FAST_MODE = os.environ.get('FAST_MODE') == '1'

# ── Kimi CRITICAL: COMMODITY allocation cap ─────────────────────────────────
# KIMI STRAT-002: Live WR 22.9%, OOS Sharpe -1.940. Reduce COMMODITY allocation 75%.
# No COMMODITY picks until walk-forward confirms positive Sharpe.
MAX_COMMODITY_PICKS: int = 2   # was unlimited, cap at 2 max (75% reduction)
MAX_COMMODITY_ALLOCATION_PCT: float = 3.0  # 3% max of capital in commodity positions

# ── Strategy weights & allocation ─────────────────────────────────────────────
# Manual weight overrides for specific strategies (boost or reduce allocation).
# Value is a multiplier: 0.5 = half allocation, 2.0 = double allocation.
STRATEGY_WEIGHT_OVERRIDES: dict[str, float] = {"fractal_sr_bounce": 1.0, "seasonal_factor_rotation": 0.5, "autocorrelation_exploiter": 0.5, "widened_tp_momentum_carry": 0.5, "order_book_imbalance": 0.5, "kalman_filter_trend": 0.5, "forex_rsi2_mean_reversion": 1.0, "bollinger_keltner_squeeze_breakout": 0.5, "proven_propfirm_conservative": 1.0, "hurst_regime_adaptive": 1.0, "day_of_week_effect": 1.0, "markov_zone_transition": 1.0, "cyclic_momentum_adaptive": 1.0, "community_london_breakout_v2_forex": 1.0, "proven_vwap_mean_reversion": 1.0, "tsmom_28d": 1.0, "volume_profile_poc_reversion": 1.0, "swing_structure": 1.0, "entropy_regime_breakout": 1.0, "cumulative_delta_divergence": 1.0, "ttm_squeeze": 1.0, "rsi_hidden_divergence": 1.0, "hurst_mean_reversion": 1.0, "options_25delta_skew": 1.0, "proven_triple_ema_pullback": 1.0, "ai_ema_pullback": 1.0, "cyclic_momentum_stack": 1.0, "momentum_rider_ml": 1.0, "cross_system_regime_arbitrage": 1.0, "momentum_rider_base": 1.0, "sr_breakout_retest": 1.0, "lw_vwap_mean_reversion": 1.0, "multi_sigma_reversal": 1.0, "hayes_liquidity_index": 1.0, "ctrend_multi_horizon": 1.0, "cmf_zero_line_cross": 1.0, "super_hma_breakout_volume": 1.0, "carry_trade_momentum": 1.0, "connors_rsi2_scanner": 1.0, "adaptive_vr_confluence": 1.0, "mvrv_contrarian_dip": 1.0, "volume_profile_value_area": 1.0, "ascending_triangle_breakout": 1.0, "liquidity_sweep_reversal": 1.0, "spike_momentum_ignition": 1.0, "triple_rsi_scanner": 1.0, "fast_rsi2_extended": 1.0, "futures_momentum": 1.0, "smart_money_accumulation": 1.0, "spot_perp_basis_arb": 1.0, "profit_taking_reentry": 1.0, "cointegration_pair_trade": 1.0, "funding_term_structure": 1.0, "dxy_correlation_regime": 1.0, "swing_failure_pattern": 1.0, "candle_momentum": 1.0, "fractal_decay": 1.0, "candle_momentum_high_conviction": 1.0, "stochastic_momentum_index": 1.0, "forex_tsmom_12m": 1.0, "fractal_decay_penny": 1.0, "community_forex_zscore_mean_reversion": 1.0, "obv_divergence_breakout": 1.0, "hash_ribbon_buy": 1.0, "time_filtered_momentum": 1.0, "hoffman_keltner_expansion": 1.0}

# Default portfolio allocation per pick (fraction of capital).
# Used by forward_validator.py and production_scanner.py.
DEFAULT_ALLOCATION = 0.05  # 5% of capital per pick

# ── P0-C: Per-asset-class elite score thresholds (2026-05-07) ───────────────
# Different asset classes require different bar-to-entry for Smart Picks.
# Crypto is the most crowded category; non-crypto symbols were starved because
# crypto's high scores dominated the portfolio cap. These per-class floors
# ensure each asset class gets fair representation in Smart Picks / HC filter.
# Keys are asset_class values as stored in picks; threshold is the minimum
# elite_score required for a pick to be considered "elite" in its class.
ELITE_SCORE_THRESHOLDS: dict[str, float] = {
    "CRYPTO":  55.0,   # competitive — most picks fall here
    "FOREX":   35.0,   # lower bar — fewer signals, larger spread = lower raw scores
    "STOCK":   40.0,   # reasonable bar for equities
    "EQUITY":  40.0,   # alias for STOCK
    "COMMODITY": 40.0, # reasonable bar for commodities
    "ETF":     40.0,   # reasonable bar for ETFs
    "BOND":    35.0,   # lower bar — fewer signals
    "INDEX":   40.0,   # reasonable bar for indices
}

# ── Backtest dates ───────────────────────────────────────────────────────────
BACKTEST_START = '2020-01-01'
YF_PERIOD_DAILY  = '1y'
YF_INTERVAL_DAILY = '1d'

# ── Strategy track aliases ────────────────────────────────────────────────────
# Alias map for raw strategy names used in track records.
# Usage: aliases.get(raw_strat, raw_strat) — returns raw_strat if no alias exists.
# Added 2026-05-07 to fix production_scanner.py import error (was missing from config).
STRATEGY_TRACK_ALIASES: dict[str, str] = {}

# ── Symbol resolution for yfinance ──────────────────────────────────────────
# Resolves a list of ALL_SYMBOLS keys into:
#   yf_tickers   — symbols that yfinance can fetch directly (stocks, forex, commodities)
#   yf_to_key    — mapping: yf_ticker → ALL_SYMBOLS key (for crypto where ticker differs)
#   binance_only — crypto symbols that yfinance cannot fetch (use Binance API instead)
#
# Example: 'BTC-USD' → yf_tickers=['BTC-USD'], yf_to_key={'BTC-USD':'BTC-USD'}, binance_only=[]
#          'BTCUSDT'  → yf_tickers=[], yf_to_key={}, binance_only=['BTCUSDT']
#
# Usage in forward_validator.py line ~2039:
#   yf_tickers, yf_to_key, binance_only = resolve_yf_symbols(all_syms)
#   raw_data = fetch_market_data(yf_tickers + binance_only)
#
def resolve_yf_symbols(all_syms: list[str]) -> tuple[list[str], dict[str, str], list[str]]:
    """Split symbol list into yfinance-fetchable vs Binance-only.

    Returns: (yf_tickers, yf_to_key, binance_only)
      yf_tickers  = list of tickers yfinance can resolve (stocks, forex, ETFs, commodities)
      yf_to_key   = {yf_ticker: all_symbols_key} for tickers that need remapping
      binance_only = list of crypto pair names yfinance can't fetch (use Binance API)
    """
    yf_tickers = []
    yf_to_key: dict[str, str] = {}
    binance_only: list[str] = []

    for sym in all_syms:
        # yfinance-compatible tickers (stocks, forex, ETFs, futures, commodities)
        # These use standard Yahoo Finance symbols
        if sym.endswith('=X') or sym in EQUITY_SYMBOLS or sym in ETF_SYMBOLS or sym in COMMODITY_SYMBOLS:
            yf_tickers.append(sym)
            yf_to_key[sym] = sym
        # Binance USDT pairs that yfinance can't resolve (use Binance API)
        elif sym.endswith('USDT') or sym.endswith('BTC'):
            binance_only.append(sym)
        elif sym in CRYPTO_SYMBOLS:
            binance_only.append(sym)
        # Generic crypto symbols with hyphen notation
        elif '-' in sym and sym not in FOREX_SYMBOLS:
            # yfinance can sometimes resolve these as-is
            yf_tickers.append(sym)
            yf_to_key[sym] = sym
        else:
            # Unknown format — try yfinance first, fall back to Binance
            yf_tickers.append(sym)
            yf_to_key[sym] = sym

    return yf_tickers, yf_to_key, binance_only
