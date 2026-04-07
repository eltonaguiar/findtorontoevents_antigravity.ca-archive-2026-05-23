#!/usr/bin/env python3
"""Smart Picks Engine — hourly analyzer that selects the BEST active picks.

Scores each pick on direction/regime alignment, quality, freshness, upside,
and momentum, then saves curated top picks to data/smart_picks.json.
"""

from __future__ import annotations
import json, logging, os, sys, urllib.request
from datetime import datetime, timezone
from pathlib import Path
import importlib

_DIR = Path(__file__).resolve().parent
_DATA = _DIR / "data"

try:
    import alpha_engine.hf_policy_thresholds as hf_policy_thresholds
    import alpha_engine.strategy_pair_affinity as affinity
    from alpha_engine.risk_policy_loader import load_risk_policy
except ImportError:
    try:
        import hf_policy_thresholds as hf_policy_thresholds
        import strategy_pair_affinity as affinity
        from risk_policy_loader import load_risk_policy
    except ImportError:
        hf_policy_thresholds = None
        affinity = None

        def load_risk_policy(*args, **kwargs):
            return {}


# ---------------------------------------------------------------------------
# ML-composite ranking — replaces elite_score as primary ranker.
# Weights derived from Spearman correlation with realised PnL:
#   ml_score +0.33 | confidence +0.20 | forward_wr IC +0.17
#   elite_score r=-0.001 (noise — kept as tiebreaker only)
# ---------------------------------------------------------------------------


def _compute_ml_composite(pick: dict) -> tuple[float, str]:
    """Return (ranking_score, ranking_method) for a pick.

    Primary: ml_score*0.6 + confidence*0.3 + forward_wr*0.1
    Fallback (no ml_score): confidence*0.8 * agreement_scale * ml_null_penalty
    elite_score is NOT used — it has near-zero correlation with PnL.

    FALLBACK PENALTIES (2026-04-04 claude-opus-scoring per loser forensics P0):
      Observed: fallback path (conf*0.8) was beating real ml_composite picks
      because 0.8 multiplier > typical ml_composite values (0.3-0.5 range).
      Example: ALGO ranked #1 with null ml_score + conf 0.85 * 0.8 = 0.68.

      Fixes:
      (a) ml_null_penalty = 0.5 multiplier (halves fallback score)
      (b) require min_agreeing_systems for fallback to stay competitive.
          Single-source fallback picks get further -20% hit.
    """
    ml = pick.get("ml_score")
    conf = float(pick.get("confidence", 0) or 0)
    fwd_wr = float(_trusted_forward_wr(pick) or 0)
    # Normalise forward_wr from percentage (0-100) to 0-1 if needed
    if fwd_wr > 1.0:
        fwd_wr = fwd_wr / 100.0

    if ml is not None and float(ml) > 0:
        ml_val = float(ml)
        score = ml_val * 0.6 + conf * 0.3 + fwd_wr * 0.1
        return (round(score, 4), "ml_composite")
    else:
        # Fallback path — apply penalty so it doesn't beat real composite picks.
        # Base: conf * 0.8 * 0.5 = conf * 0.4 (halved from old).
        ml_null_penalty = 0.5
        score = conf * 0.8 * ml_null_penalty
        # Single-source picks take additional -20% hit (no consensus backing)
        agreeing = int(pick.get("agreement_count", 0) or 0)
        if agreeing < 2:
            score *= 0.8
            return (round(score, 4), "confidence_fallback_solo")
        return (round(score, 4), "confidence_fallback_penalized")


try:
    from alpha_engine.non_crypto_policy import clamp_non_crypto_tp_sl as _clamp_tp_sl
except ImportError:
    try:
        from non_crypto_policy import clamp_non_crypto_tp_sl as _clamp_tp_sl
    except ImportError:

        def _clamp_tp_sl(pick):
            return pick


# MTF gate — optional import, must not crash the pipeline
try:
    from alpha_engine.mtf_gate import check_mtf_alignment as _check_mtf

    _HAS_MTF_GATE = True
except ImportError:
    try:
        from mtf_gate import check_mtf_alignment as _check_mtf

        _HAS_MTF_GATE = True
    except ImportError:
        _HAS_MTF_GATE = False

# ── TIME-OF-DAY GATE (IDEA 3 from data audit) ──────────────────────────
# Analysis: +32pp spread between best/worst UTC hours
# BEST: UTC 22-01 (56-59% WR), UTC 05-06 (47-54% WR)
# WORST: UTC 02 (26% WR), UTC 08 (30% WR), UTC 13 (33% WR)
BLOCKED_HOURS_UTC = {2, 8, 13, 20}  # Worst performers
PREFERRED_HOURS_UTC = {22, 23, 0, 1, 5, 6}  # Best performers
logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
log = logging.getLogger("smart_picks")

# -- Binance 3+ mirror failover (per API failover rule) + CoinGecko/KuCoin/CryptoCompare
# data-api.binance.vision first — works from GitHub Actions (not geo-blocked)
SPOT_URLS = [
    "https://data-api.binance.vision",
    "https://api.binance.com",
    "https://api1.binance.com",
    "https://api2.binance.com",
    "https://api3.binance.com",
    "https://api.binance.us",
]
_HDR = {"User-Agent": "AlphaEngine/1.0"}
MEME_TOKENS = {
    "DOGE",
    "SHIB",
    "PEPE",
    "FLOKI",
    "BONK",
    "WIF",
    "MEME",
    "BRETT",
    "TURBO",
    "NEIRO",
    "BABYDOGE",
    "MYRO",
    "BOME",
    "MEW",
}

# ── Non-crypto quarantine ───────────────────────────────────────────
# Crypto is the ONLY profitable asset class (PF 1.26, +3818%).
# Non-crypto (forex PF 0.53, equity PF 0.63) must NOT displace crypto
# picks. They get a separate capped pool for learning/testing only.
MAX_NON_CRYPTO_PICKS = 3  # max non-crypto picks across ALL tiers

# ── Crypto quality gates (2026-04-07 quant audit) ───────────────────
# Score-PnL correlation = 0.19 overall, but scores >=65 → +0.69% avg PnL.
# Enforcing floor at 65 eliminates the noise band that costs money.
MIN_CRYPTO_SCORE = 65       # smart_score floor — below this we lose money on average
MIN_CRYPTO_PF = 1.5         # profit factor floor — PF<1.5 systems are net losers
MIN_CRYPTO_PF_TRADES = 10   # min trades before PF gate applies (avoid small-n noise)

# Banned systems — auto-kill list. Picks from these strategies are always excluded.
# Cross-AI consensus (ChatGPT + Kimi + internal audit) flagged these as harmful.
# ── Symbol-level blocklist (2026-04-06 closed-picks audit) ────────
# Data: MATICUSDT 553 picks 0% WR (fear_greed_contrarian+triple_ema BUY trio)
# Data: UUSDT 23 picks 0% WR avg -2.26% — worst risk-adjusted symbol
# LONG-only danger symbols: config/symbol_danger_long.json (SHORT may still pass).
SYMBOL_BLOCKLIST = {
    "MATICUSDT",  # 0% WR on 553 closed picks — systematic failure
    "UUSDT",  # 0% WR on 23 picks, avg -2.26% per pick — noise asset
    "JTOUSDT",  # 0% WR on 15 picks — 2026-04-06 audit
    "TRXUSDT",  # 33% WR on 132 picks, -81% total PnL — accounts for 96% of system losses (2026-04-07 audit)
}

# ── MAJOR SYMBOLS for regime gate (56.4% WR LONG historically — work in any regime) ──
# Mid-caps not in this set get hard-blocked for LONG when regime = BEAR/WEAK.
# Source: dashboard data — MAJORS LONG 56.4% WR vs MID-CAP LONG 47.8%;
# feedback: mid-cap LONG in WEAK regime = 10% WR, -3.19% avg (catastrophic).
MAJOR_SYMBOLS = {
    "BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "SOLUSDT",
    "ADAUSDT", "AVAXUSDT", "DOGEUSDT", "SHIBUSDT", "LTCUSDT",
}

BANNED_SYSTEMS = {
    "volume_spike_backfill",
    "winner_pattern_precursor",
    "momentum_catcher",
    "hl_funding_fade",
    "yahoo_analyst_consensus",
    "quality_value_composite",
    "cyclic_momentum_stack",
    "autocorrelation_exploiter",
    "swing_structure",
    "binance_smart_money",
    "momentum_tracker_precursor",
    # Underperforming / Failing technical indicators (2026-03-28)
    "kimi_signal_tracking",  # 13% weekly WR, -18% to -34% PnL outliers
    "macd_rsi_confluence",  # 12% weekly WR vs 22% baseline
    # "st_fear_greed_contrarian",     # UNBANNED: 70.2% WR on 262 trades, protected_strategies. 36% WR claim was cherry-picked window.
    "macd_crossover",  # DNA mutation target triggered (35% WR)
    "volume_spike_breakout",  # DNA mutation target triggered (28% WR)
    "stochrsi_macd_combo",  # DNA mutation target triggered (37% WR)
    # ── 2026-04-06 closed-picks audit (3,223 picks) ──────────────────
    "proven_triple_ema_prop",  # 14.0% WR on 980 picks — catastrophic (name misleading)
    "proven_propfirm_cons_prop",  # 17.0% WR on 1,088 picks — catastrophic (name misleading)
    # ── 2026-04-07 closed-picks audit (3,451 picks CSV) ─────────────
    "st_rsi_momentum_confluence",  # 12.0% WR on 108 picks, avg -2.63% — WORST in dataset
    "crypto_drawdown_convexity_recovery_v1",  # 16.7% WR on 12 picks
    "crypto_mtf_ema_slope_alignment_v1",  # 26.3% WR on 19 picks
    "enhanced_ml_A_xgboost",  # 29.3% WR on 123 picks, avg -0.54% — ML config broken
    "st_bb_squeeze_expansion",  # 32.1% WR on 81 picks, avg -0.33%
    # ── 2026-04-07 deep quant audit — dead systems auto-kill ──────────
    "ml_bg_ensemble",  # 0% WR on 8 picks, PF=0.00, -28% total — ML battleground family dead
    "ml_bg_system_a",  # 10.5% WR on 19 picks, PF=0.14, -49.84% total
    "ml_bg_system_b",  # 5.3% WR on 19 picks, PF=0.02, -54.70% total
    "ml_bg_system_c",  # 0% WR on 5 picks, PF=0.00, -4.04% total
    "mega_mutation",  # 14.3% WR on 7 picks, PF=0.03, -15.78% total
    "momentum_evolver",  # 0% WR on 8 picks, PF=0.00, -12.0% total
    "contrarian_evolver",  # 0% WR on 5 picks, PF=0.00, -7.50% total
    # ── Decaying strategies: rolling 7d WR >20pp drop, auto-killed ───
    "keltner_compression_expansion_sol",  # 60%→9% WR (-51pp decay), HIGH alert
    "crypto_drawdown_convexity_recovery",  # 53%→21% WR (-32pp decay), HIGH alert
    "crypto_mtf_ema_slope_alignment",  # 46%→24% WR (-22pp decay), HIGH alert
    # Portfolio optimization kills (2026-03-29)
    "quan_engine_position",  # 0% WR, 100% SL exits
    "maplestax_vwap_cbc_flip",  # 12% WR, score=1, -4.98% avg PnL
    "flash-crash-reversal",  # 0% WR active, -3.65% avg PnL
    # 2026-04-05: UNKILLED — producing +2-4% EQUITY winners (NFLX/ARM/GOOG/LIN/UNH/LLY/IBM/GOOGL/GS/PFE).
    # Crypto WR was poor (24/29/12%) but EQUITY application works. Mirror unkill in quality_gates.py (087c44ee12).
    # "goldmine_1x_consensus",        # was 24% crypto WR, now EQUITY winner
    # "goldmine_2x_consensus",        # was 29% crypto WR, now EQUITY winner
    # "goldmine_3x_consensus",        # was 12% crypto WR, now EQUITY winner
}

# ── High Volume FOMO Protection ─────────────────────────────────────
# Analysis shows winners enter at LOWER volume (1.20) vs losers (1.32).
# Signals with extreme volume spikes often represent "exit liquidity"
# or late-stage FOMO.
MAX_VOLUME_RATIO = 1.5  # Restored from 2.5 — overly relaxed during capitulation

# Strategies with verified live PnL > 0 AND 5+ closed trades get a score BOOST.
# Multi-symbol validation: strategies must prove themselves across 3+ symbols
# to earn PROVEN status. Single-symbol strategies get capped at FRAGILE.
# Load symbol strength tiers from Monte Carlo validator output
PROVEN_WINNERS = {
    "ml_enhanced_FETUSDT_1d_B_lightgbm": {"boost": 15, "wr": 93.8},
    "ml_enhanced_BNBUSDT_15m_B_lightgbm": {"boost": 5, "wr": 60.0},
    "copy_hl_NMTD_25M": {"boost": 12, "wr": 81.2},
    "ema_crossover_backfill": {"boost": 8, "wr": 57.9},
    # Mutation v1 strategies (2026-03-29)
    "st_fear_greed_contrarian_regime_filtered": {
        "boost": 12,
        "wr": 75.0,
    },  # Base 69% + regime filter
    "keltner_multi_pair_adaptive": {"boost": 10, "wr": 72.0},  # Base 78% SOL, expanded
    "bollinger_fear_hybrid": {"boost": 10, "wr": 70.0},  # Base 56% OOS + FGI filter
    # Revival promotions (confirmed by Monte Carlo / Copilot)
    "basket_corr_gate_mut": {"boost": 12, "wr": 92.9},
    "Revival_Mutated_funding_rate_carry_ETHUSDT": {"boost": 10, "wr": 100.0},
    # 2026-04-06 audit promotions
    "volume_profile_deviation": {
        "boost": 10,
        "wr": 55.8,
    },  # 55.8% WR on 129 closed picks
    # 2026-04-07 CSV audit promotions (3,451 closed picks)
    "st_rsi_vol_bounce": {"boost": 15, "wr": 93.8},  # 93.8% WR on 16 picks (extreme)
    "atr_regime_rsi": {"boost": 12, "wr": 81.0},  # 81.0% WR on 21 picks
    "st_obv_support_divergence": {
        "boost": 8,
        "wr": 62.7,
    },  # 62.7% WR on 185 picks (high n)
    "rsi_bounce": {"boost": 8, "wr": 61.9},  # 61.9% WR on 21 picks, +2.29% avg
    "gainer_compression_relaxed_mut": {"boost": 10, "wr": 75.0},  # 75.0% WR on 12 picks
    # 2026-04-07 deep quant audit (3,500 closed picks)
    "MeanReversionBB": {"boost": 12, "wr": 88.9},  # 88.9% WR on 18 picks
    "st_fear_greed_contrarian": {
        "boost": 15,
        "wr": 80.9,
    },  # 80.9% WR on 434 picks — crown jewel (PROTECTED)
}
PROVEN_PREFIXES = {
    "ml_enhanced_": 8,
    "copy_hl_": 8,
    "copy_hl_whale": 10,
}
VETTED_COPY_PREFIXES = (
    "copy_hl_",
    "copy_hl_lb_",
    "copy_okx_",
    "copy_bybit_",
    "copy_bingx_",
    "copy_pm_",
    # 2026-04-07: UNBLOCKED clone_hl_ — these are Hyperliquid whale trackers
    # with on-chain verified positions (PensionFund_24M = $24M AUM, whale_433roi).
    # Copy trader SHORTs had 91.7% WR historically. Was silently blocking 50+ picks.
    "clone_hl_",
)
BLOCKED_RAW_COPY_PREFIXES = (
    "bitget_copy",
    "binance_smart",
)
BLOCKED_RAW_COPY_SOURCES = {
    "copy_trader_bitget",
    "copy_trader_binance",
}

# ── BANNED SOURCE SYSTEMS (2026-04-07 deep quant audit) ───────────
# Sources confirmed to inject non-trading data or have no validated track record.
# goldmine_unified: sports betting data ("Cal Poly Mustangs vs UC Irvine") in pipeline
# Picks from these sources are rejected before scoring.
BANNED_SOURCE_SYSTEMS = {
    "goldmine_unified",  # Sports bet contamination; value_bet strategy = college basketball
}

# ── BLOCKED STRATEGY×SYMBOL COMBOS (2026-04-07 — persistent losers from 3,500 closed trades) ──
# Hard-reject combos with ≥20 closed trades AND WR < 40% — statistically confirmed losers.
# These escape the forward_wr gate because the bad WR is symbol-specific, not strategy-level.
# NOTE: UNI/APT/OP now handled by FEAR_GREED_BLACKLIST (more comprehensive)
BLOCKED_COMBOS: dict[tuple[str, str], dict] = {
    # Reserved for future strategy×symbol combos that need hard-blocking
}

# ── FEAR_GREED_CONTRARIAN WHITELIST (2026-04-08 validation) ───────────────
# Per feedback validation: st_fear_greed_contrarian works on 14/18 symbols
# WINNERS: DOT, SUI, LTC, XRP, NEAR, LINK, ATOM, AVAX, SOL, ADA, BNB, ETH, DOGE, BTC
# LOSERS: UNI, APT, OP (block these)
# Per LEARNINGS.md: 70% WR on 262 trades, protected in PROVEN_WINNERS
FEAR_GREED_WHITELIST = {
    "DOTUSDT", "SUIUSDT", "LTCUSDT", "XRPUSDT", "NEARUSDT", "LINKUSDT",
    "ATOMUSDT", "AVAXUSDT", "SOLUSDT", "ADAUSDT", "BNBUSDT", "ETHUSDT",
    "DOGEUSDT", "BTCUSDT",
}
FEAR_GREED_BLACKLIST = {
    "UNIUSDT",  # 33.3% WR over 45 trades
    "APTUSDT",  # 60.3% WR over 58 trades (marginal)
    "OPUSDT",   # 61.9% WR over 21 trades (marginal)
}

# ── STRATEGY×SYMBOL AFFINITY TABLE (2026-04-07 — top combos from 3,500 closed trades) ──
# Only combos with n >= 9 AND WR >= 85% qualify for affinity boost.
# Based on closed-pick corpus: these specific pairings have proven statistical edges.
_STRAT_SYM_AFFINITY = {
    # strategy_name → {symbol → score_boost}
    "st_fear_greed_contrarian": {
        "DOTUSDT": +12,  # 97.5% WR / 40 picks
        "XRPUSDT": +10,  # 90.9% WR / 33 picks
        "LTCUSDT": +10,  # 100% WR / 23 picks (closed-book)
        "ATOMUSDT": +10,  # 100% WR / 11 picks
        "LINKUSDT": +10,  # 100% WR / 9 picks
        "NEARUSDT": +8,  # strong edge / 12 picks
        "SUIUSDT": +8,  # 88.9% WR / 36 picks
        "SOLUSDT": +8,  # 85.1% WR / 47 picks
        "ADAUSDT": +8,  # 89.5% WR / 19 picks
        "BNBUSDT": +8,  # 92.6% WR / 27 picks
        "DOGEUSDT": +8,  # 100% WR / 11 picks
        "ETHUSDT": +6,  # high WR / small n
        "BTCUSDT": +6,  # high WR / small n
    },
    "st_obv_support_divergence": {
        "ARBUSDT": +12,  # 86.7% WR / 15 picks
        "BTCUSDT": +10,  # 100% WR / 10 picks
    },
    "st_rsi_vol_bounce": {
        "UNIUSDT": +12,  # 92.3% WR / 13 picks
    },
}

# ── Synthetic Data Origin Guard (2026-04-06) ────────────────────────
# Strategies whose parameters were ONLY validated on synthetic (seed=42)
# price data get a -30 score penalty and are flagged. They must NOT
# displace strategies validated on real historical data.
# See: alpha_engine/data/synthetic_strategies_registry.json
SYNTHETIC_ORIGIN_STRATEGIES = {
    "bb_mean_reversion",
    "grid_trading",
    "rsi_momentum",
    "keltner_compression_expansion",
    "diagonal_trendline_breakout",
}
SYNTHETIC_ORIGIN_PENALTY = -30  # Applied to final score
_SYNTHETIC_WARNING = True  # Module-level flag: synthetic data audit active

FOREX_CODES = {
    "EUR",
    "GBP",
    "USD",
    "JPY",
    "AUD",
    "CAD",
    "CHF",
    "NZD",
    "SEK",
    "NOK",
    "DKK",
    "SGD",
    "HKD",
    "CNH",
    "CNY",
    "MXN",
    "ZAR",
    "TRY",
    "INR",
}
ETF_SYMBOLS = {
    "SPY",
    "QQQ",
    "IWM",
    "DIA",
    "VTI",
    "VOO",
    "ARKK",
    "XLF",
    "XLE",
    "XLK",
    "GLD",
    "SLV",
    "USO",
    "TLT",
    "IEF",
    "EEM",
    "EFA",
    "SQQQ",
    "TQQQ",
    "UVXY",
}
EQUITY_SYMBOLS = {
    "AAPL",
    "MSFT",
    "GOOGL",
    "GOOG",
    "AMZN",
    "TSLA",
    "META",
    "NVDA",
    "AMD",
    "NFLX",
    "DIS",
    "BA",
    "JPM",
    "GS",
    "V",
    "MA",
    "PYPL",
    "SQ",
    "COIN",
    "MSTR",
    "RIOT",
    "MARA",
    "HUT",
    "BITF",
    "BAC",
    "COST",
    "PFE",
    "JNJ",
    "ABBV",
    "AVGO",
    "HD",
    "LLY",
    "TMO",
    "ORCL",
}


def _strategy_name(pick: dict) -> str:
    return str(pick.get("strategy") or "").lower().strip()


def _source_name(pick: dict) -> str:
    return str(pick.get("source_system") or "").lower().strip()


def _is_vetted_copy_pick(pick: dict) -> bool:
    strat = _strategy_name(pick)
    return any(strat.startswith(prefix) for prefix in VETTED_COPY_PREFIXES)


def _is_blocked_raw_copy_pick(pick: dict) -> bool:
    strat = _strategy_name(pick)
    source = _source_name(pick)
    if source in BLOCKED_RAW_COPY_SOURCES:
        return True
    return any(strat.startswith(prefix) for prefix in BLOCKED_RAW_COPY_PREFIXES)


def _is_unvetted_copy_pick(pick: dict) -> bool:
    source = _source_name(pick)
    if _is_blocked_raw_copy_pick(pick):
        return True
    return source.startswith("copy_trader") and not _is_vetted_copy_pick(pick)


def _trusted_forward_wr(pick: dict):
    if _is_unvetted_copy_pick(pick):
        return 0
    # Guard: forward_wr=0.5 is a placeholder injected when forward_trades=0.
    # Treat it as None so it doesn't contribute fake 50% WR to ml_composite.
    fwd_wr_raw = (
        pick.get("strat_fwd_wr")
        if pick.get("strat_fwd_wr") is not None
        else pick.get("forward_wr")
    )
    if fwd_wr_raw is None and pick.get("history_wr") is not None:
        fwd_wr_raw = pick.get("history_wr")
    fwd_trades = int(
        _as_float(pick.get("strat_fwd_trades") or pick.get("forward_trades"), default=0)
    )
    if fwd_trades == 0:
        fwd_trades = int(_as_float(pick.get("history_trades"), default=0))
    if fwd_wr_raw is not None:
        _wr_val = _as_float(fwd_wr_raw, default=None)
        if _wr_val is not None:
            # Normalise 0-1 range to 0-100
            _wr_pct = _wr_val * 100 if 0 < _wr_val <= 1.0 else _wr_val
            # Reject 50% placeholder with 0 trades (common artifact)
            if abs(_wr_pct - 50.0) < 0.01 and fwd_trades == 0:
                return None
            return fwd_wr_raw
    return 0


def _trusted_forward_trades(pick: dict):
    if _is_unvetted_copy_pick(pick):
        return None
    if pick.get("strat_fwd_trades") is not None:
        return pick.get("strat_fwd_trades")
    return pick.get("forward_trades")


def _trusted_forward_pf(pick: dict):
    if _is_unvetted_copy_pick(pick):
        return None
    if pick.get("strat_fwd_pf") is not None:
        return pick.get("strat_fwd_pf")
    return pick.get("profit_factor")


CRYPTO_SOURCE_HINTS = (
    "claude_gainer",
    "copy_trader",
    "coinglass",
    "crypto",
    "binance",
    "bybit",
    "hyperliquid",
    "okx",
    "gmx",
    "drift",
    "dex",
    "dune",
    "copin",
    "onchain",
)
CRYPTO_STRATEGY_HINTS = (
    "copy_hl_",
    "ct_consensus_",
    "cg_whale",
    "funding",
    "skyrocket",
    "onchain",
)
NON_CRYPTO_POLICY = {
    "forex": {
        # 2026-04-06 copilot-audit: added forex_carry_momentum, ig_contrarian_sentiment,
        # myfxbook_retail_contrarian — all active but were allowlist-blocked (trades still
        # need to accumulate to pass min_trades=20 before appearing in smart_picks).
        "allowlist": {
            "cta_tsmom_blend",
            "forex_rsi2_mean_reversion",
            "forex_carry_momentum",
            "forex_carry_unwind_jpy_short",
            "london_session_breakout",
            "ig_contrarian_sentiment",
            "myfxbook_retail_contrarian",
        },
        "min_trades": 20,  # lowered from 50 → aligns with equity/etf/bond (2026-04-06)
        "min_wr": 50.0,
        "min_pf": 1.10,
        "min_score": 75,
        "min_rr": 1.20,
        "min_conf": 0.55,
        "max_conf": 0.80,  # raised from 0.75 — 0.75 cap was blocking valid high-conf picks
        "allowed_trust": {
            "PROVEN",
            "RELIABLE",
        },  # added RELIABLE — aligns with other asset classes
    },
    "equity": {
        # 2026-04-06 copilot-audit: added vix_reversal (equity/fear index plays)
        "allowlist": {
            "post-earnings-rev-scout",
            "quality-momentum-scout",
            "stocks_rsi2_pullback",
            "cot_positioning",
            "vix_reversal",
        },
        "min_trades": 20,
        "min_wr": 50.0,
        "min_pf": 1.10,
        "min_score": 70,
        "min_rr": 1.20,
        "min_conf": 0.55,
        "max_conf": 0.80,
        "allowed_trust": {"PROVEN", "RELIABLE"},
    },
    "etf": {
        # 2026-04-06 copilot-audit: added leveraged_etf_decay, cta_cross_asset_tsmom
        "allowlist": {
            "stocks_rsi2_pullback",
            "cta_tsmom_blend",
            "cot_positioning",
            "leveraged_etf_decay",
            "cta_cross_asset_tsmom",
        },
        "min_trades": 20,
        "min_wr": 50.0,
        "min_pf": 1.10,
        "min_score": 68,
        "min_rr": 1.20,
        "min_conf": 0.55,
        "max_conf": 0.80,
        "allowed_trust": {"PROVEN", "RELIABLE"},
    },
    "bond": {
        "allowlist": {"cta_tsmom_blend", "cot_positioning"},
        "min_trades": 20,
        "min_wr": 50.0,
        "min_pf": 1.05,
        "min_score": 68,
        "min_rr": 1.10,
        "min_conf": 0.55,
        "max_conf": 0.80,
        "allowed_trust": {"PROVEN", "RELIABLE"},
    },
    "futures": {
        # 2026-04-06 copilot-audit: added futures_connors_rsi2 (mega-session new strategy),
        # cftc_cot_commercial_signal, cta_golden_cross_200 — generating picks but allowlist-blocked
        "allowlist": {
            "cot_positioning",
            "cta_tsmom_blend",
            "cta_commodity_momentum_term",
            "futures_momentum",
            "futures_ema_stack_momentum",
            "futures_connors_rsi2",
            "cftc_cot_commercial_signal",
            "cta_golden_cross_200",
        },
        "min_trades": 10,
        "min_wr": 45.0,
        "min_pf": 1.05,
        "min_score": 68,
        "min_rr": 1.20,
        "min_conf": 0.55,
        "max_conf": 0.80,
        "allowed_trust": {"PROVEN", "RELIABLE"},
    },
}


def _http_json(url, timeout=8):
    try:
        req = urllib.request.Request(url, headers=_HDR)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    except Exception:
        return None


def fetch_live_prices(symbols):
    """Fetch all prices at once from Binance bulk endpoint, with full failover chain."""
    prices = {}
    sym_set = set(symbols)
    # Binance bulk ticker — single request gets ALL symbols
    for mirror in SPOT_URLS:
        try:
            data = _http_json(f"{mirror}/api/v3/ticker/price")
            if isinstance(data, list):
                for t in data:
                    if t["symbol"] in sym_set:
                        prices[t["symbol"]] = float(t["price"])
                break
        except Exception:
            continue
    # Fallback for missing: CoinGecko -> KuCoin -> CryptoCompare
    missing = [s for s in symbols if s not in prices]
    for sym in list(missing):
        bc = sym.replace("USDT", "").replace("USD", "").lower()
        cg = _http_json(
            f"https://api.coingecko.com/api/v3/simple/price?ids={bc}&vs_currencies=usd"
        )
        if isinstance(cg, dict) and bc in cg and cg[bc].get("usd"):
            prices[sym] = cg[bc]["usd"]
            missing.remove(sym)
    for sym in list(missing):
        kc = _http_json(
            f"https://api.kucoin.com/api/v1/market/orderbook/level1?symbol={sym.replace('USDT', '-USDT')}"
        )
        if (
            isinstance(kc, dict)
            and isinstance(kc.get("data"), dict)
            and kc["data"].get("price")
        ):
            prices[sym] = float(kc["data"]["price"])
            missing.remove(sym)
    for sym in list(missing):
        bc = sym.replace("USDT", "").replace("USD", "")
        cc = _http_json(
            f"https://min-api.cryptocompare.com/data/price?fsym={bc}&tsyms=USD"
        )
        if isinstance(cc, dict) and "USD" in cc:
            prices[sym] = cc["USD"]
            missing.remove(sym)
    return prices


def _regime_for_symbol(symbol, regime_data):
    per = regime_data.get("per_symbol", {})
    base = symbol.replace("USDT", "").replace("USD", "")
    for key in [f"{base}-USD", f"{base}USD", base, symbol]:
        if key in per:
            return per[key].get("kimi_regime", "neutral")
    # Primary: aggregate.market_regime (full regime router schema)
    agg = regime_data.get("aggregate", {})
    if agg.get("market_regime"):
        return agg["market_regime"]
    # Fallback: hmm_regime_state.json uses regime.regime (HMM direct output)
    regime_block = regime_data.get("regime", {})
    hmm = regime_block.get("regime", "").upper()
    if hmm in ("BULL", "BEAR", "CHOP"):
        return hmm.lower() if hmm != "CHOP" else "neutral"
    return "neutral"


def _parse_ts(ts_str):
    if not ts_str:
        return None
    try:
        return datetime.fromisoformat(ts_str)
    except Exception:
        pass
    try:
        return datetime.strptime(ts_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _as_float(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _as_pct(value):
    val = _as_float(value, default=0.0)
    if 0 < val <= 1:
        return val * 100.0
    return val


def _import_from_local_or_package(package_name, local_name, attr_name):
    try:
        module = importlib.import_module(package_name)
    except ImportError:
        module = importlib.import_module(local_name)
    return getattr(module, attr_name)


def _normalized_asset_class(pick):
    raw_cat = str(pick.get("category") or pick.get("asset_class") or "").strip().lower()
    strategy = str(pick.get("strategy") or "").lower()
    source = str(pick.get("source_system") or "").lower()
    sym = (
        str(pick.get("symbol") or "")
        .upper()
        .replace("-", "")
        .replace("_", "")
        .replace("/", "")
    )
    sym_no_suffix = sym[:-2] if sym.endswith("=X") else sym

    if sym.endswith("=F"):
        return "futures"
    if sym.endswith("=X"):
        return "forex"
    if sym_no_suffix.endswith(("USDT", "BUSD", "USDC")):
        return "crypto"
    if len(sym_no_suffix) == 6:
        base, quote = sym_no_suffix[:3], sym_no_suffix[3:]
        if base in FOREX_CODES and quote in FOREX_CODES:
            return "forex"
    if sym_no_suffix in ETF_SYMBOLS:
        return "etf"
    if sym_no_suffix in EQUITY_SYMBOLS:
        return "equity"
    if any(tag in source for tag in CRYPTO_SOURCE_HINTS) or any(
        tag in strategy for tag in CRYPTO_STRATEGY_HINTS
    ):
        return "crypto"

    if raw_cat in {"crypto", "meme"}:
        return "crypto"
    if raw_cat in {"forex", "fx"}:
        return "forex"
    if raw_cat in {"etf"}:
        return "etf"
    if raw_cat in {"bond"}:
        return "bond"
    if raw_cat in {"commodity", "futures"}:
        return "futures"
    if raw_cat in {"equity", "stock", "penny"}:
        return "equity"
    return "equity"


def _has_source_provenance(pick):
    source = str(pick.get("source_system") or pick.get("source") or "").strip().lower()
    return bool(source and source not in {"unknown", "none", "null", "nan"})


def _is_non_crypto(pick):
    """Return True if pick is forex/equity/ETF/futures/bond rather than crypto."""
    return _normalized_asset_class(pick) != "crypto"


def _non_crypto_policy_block_reason(source_pick, scored_pick):
    asset_class = _normalized_asset_class(source_pick)
    policy = NON_CRYPTO_POLICY.get(asset_class)
    if not policy:
        return f"unsupported_asset_class:{asset_class}"

    strategy = str(source_pick.get("strategy") or "").strip().lower()
    if strategy not in policy["allowlist"]:
        return f"allowlist:{asset_class}"

    conf = _as_float(source_pick.get("confidence"), default=0.0)
    if conf < policy["min_conf"] or conf > policy["max_conf"]:
        return f"confidence:{conf:.2f}"

    rr = _as_float(scored_pick.get("rr"), default=0.0)
    if rr < policy["min_rr"]:
        return f"rr:{rr:.2f}"

    # Use ml_composite as primary admission score; fall back to elite_score
    # elite_score has r=-0.001 with PnL, so it should not gate admissions alone
    _ml_comp_val, _ = _compute_ml_composite(source_pick)
    elite = _as_float(
        source_pick.get("elite_score", source_pick.get("score", 0)), default=0.0
    )
    # Pass if EITHER ml_composite is reasonable (>0.3) OR elite_score meets threshold
    if _ml_comp_val < 0.3 and elite < policy["min_score"]:
        return f"score:{elite:.1f}|ml:{_ml_comp_val:.2f}"

    trades = max(
        int(_as_float(source_pick.get("strat_fwd_trades"), default=0)),
        int(_as_float(source_pick.get("forward_trades"), default=0)),
        int(_as_float(source_pick.get("history_trades"), default=0)),
    )
    wr = max(
        _as_pct(source_pick.get("strat_fwd_wr")),
        _as_pct(source_pick.get("forward_wr")),
        _as_pct(source_pick.get("history_wr")),
    )
    pf = max(
        _as_float(source_pick.get("strat_fwd_pf"), default=0.0),
        _as_float(source_pick.get("profit_factor"), default=0.0),
        _as_float(source_pick.get("bt_profit_factor"), default=0.0),
    )
    trust = str(source_pick.get("trust_tier") or "").strip().upper()

    if trust and trust not in policy["allowed_trust"]:
        return f"trust:{trust}"
    if trades < policy["min_trades"]:
        return f"trades:{trades}"
    if wr < policy["min_wr"]:
        return f"wr:{wr:.1f}"
    if pf < policy["min_pf"]:
        return f"pf:{pf:.2f}"
    return None


def _pick_merge_rank(pick):
    """Prefer dashboard-enriched picks over raw source snapshots."""
    rank = 0
    if pick.get("score") is not None:
        rank += 100
    if pick.get("trust_tier"):
        rank += 25
    if pick.get("source_system"):
        rank += 10
    if pick.get("strat_fwd_wr") is not None or pick.get("forward_wr") is not None:
        rank += 10
    if pick.get("current_price") is not None or pick.get("pnl_pct") is not None:
        rank += 5
    return rank


def score_pick(pick, live_price, regime_data, now, fear_greed=0):
    """Score a single pick 0-100. Returns dict or None if filtered."""
    sym, direction = pick.get("symbol", ""), pick.get("direction", "LONG").upper()
    entry, tp, sl = (
        pick.get("entry_price", 0),
        pick.get("take_profit", 0),
        pick.get("stop_loss", 0),
    )
    validated_score = (
        _as_float(pick.get("score"), default=0.0)
        if pick.get("score") is not None
        else None
    )
    elite = (
        validated_score
        if validated_score is not None and validated_score > 0
        else (pick.get("elite_score", 0) or 0)
    )
    if not live_price or not entry:
        return None
    if not _has_source_provenance(pick):
        return {"_filter": "missing_source"}

    # ── BANNED SOURCE SYSTEMS CHECK (2026-04-07) ───────────────────────
    # goldmine_unified ingests sports betting data (college basketball games).
    # Hard reject before any scoring is attempted.
    _source_sys = str(pick.get("source_system") or "").lower().strip()
    if _source_sys in BANNED_SOURCE_SYSTEMS:
        return None
    # ── SYMBOL BLOCKLIST (2026-04-06) ───────────────────────────
    # Block symbols that historically produce 0% WR or massive loss.
    if sym.upper() in SYMBOL_BLOCKLIST:
        log.info("Filtered %s: symbol blocklist", sym)
        return None
    try:
        from alpha_engine.regime_direction_gate import long_danger_symbol_block

        _ldb = long_danger_symbol_block(sym, direction)
        if _ldb:
            log.info("Filtered %s: %s (direction-specific)", sym, _ldb)
            return None
    except Exception:
        pass

    # ── FEAR/GREED CONTRARIAN × SYMBOL WHITELIST (2026-04-08 validation) ──
    # st_fear_greed_contrarian works on 14/18 symbols, block the 4 losers
    strat_name = pick.get("strategy", "")
    if "fear_greed_contrarian" in str(strat_name).lower():
        sym_upper = sym.upper()
        if sym_upper in FEAR_GREED_BLACKLIST:
            log.info("Filtered %s: fear_greed_contrarian blocked symbol (blacklist)", sym)
            return None
        # If whitelist exists and symbol not in it, block (optional strict mode)
        # Disabled by default - only block explicit blacklisted symbols

    # ── FEAR/GREED CONTRARIAN × SYMBOL DENYLIST (2026-04-07 conviction stack) ──
    # Closed-book: UNI/OP/APT × fear_greed_contrarian are structural losers; other
    # strategies (e.g. st_rsi_vol_bounce × UNI) are unaffected.
    try:
        from alpha_engine.conviction_stack import fear_greed_loser_symbol_reject

        if fear_greed_loser_symbol_reject(str(pick.get("strategy") or ""), sym):
            log.info("Filtered %s: fear_greed_contrarian loser symbol (UNI/OP/APT)", sym)
            return None
    except Exception:
        pass

    # ── SPORTS BET GUARD (2026-04-07) ────────────────────────────
    # Trading symbols are short ticker codes. If the symbol contains spaces
    # or the word " vs " it is a sports game, not a tradeable instrument.
    if " vs " in sym or " " in sym.strip():
        log.info("Filtered non-tradeable symbol (sports bet?): %s", sym)
        return None

    # Score floor: CSV audit shows score < 20 = 37.1% WR vs 20+ = 97% WR
    if elite > 0 and elite < 20:  # Restored — score < 20 = 37.1% WR
        return None
    # ── ELITE SCORE SWEET SPOT (2026-04-07 deep quant audit) ────────
    # elite 71-80: 60.8% WR (best) | elite 81-90: 50.0% WR (overconfidence)
    # elite 91-100: 46.2% WR, -0.38% avg PnL (anti-predictive!)
    # Apply penalty to over-confident elite scores; this also corrects
    # the score=0/elite=70+ disconnect (scored as elite=0 in baseline).
    if elite > 90:
        elite = max(0, elite - 20)  # Shrink extreme overconfidence to 70-80 zone
    elif elite > 80:
        elite = max(0, elite - 10)  # Mild shrink from 81-90 to 71-80 zone
    # No-signal bypass guard (2026-04-06): picks with NO score AND low confidence
    # were sneaking through because elite=0 doesn't trigger the floor above.
    # A pick with zero score signal and conf<0.50 has no basis for ranking.
    strat_name = pick.get("strategy", "")
    if (
        elite == 0
        and pick.get("ml_score") is None
        and _as_float(pick.get("confidence"), default=0.0) < 0.50
        and strat_name not in PROVEN_WINNERS
        and not _is_vetted_copy_pick(pick)
    ):
        return None

    # High Volume FOMO protection (Enhancement based on March 28 Analysis)
    vol_ratio = _as_float(
        pick.get("volume_ratio") or pick.get("vol_ratio"), default=0.0
    )
    if vol_ratio > MAX_VOLUME_RATIO:
        log.info(
            f"Filtered {sym}: high volume FOMO (ratio {vol_ratio:.2f} > {MAX_VOLUME_RATIO})"
        )
        return None

    asset_class = _normalized_asset_class(pick)

    # Check if TP or SL already hit
    if tp and sl:
        if direction == "LONG":
            if live_price >= tp:
                log.info(
                    "Filtered %s: TP already hit (live=%.4f >= tp=%.4f)",
                    sym,
                    live_price,
                    tp,
                )
                return None
            if live_price <= sl:
                log.info(
                    "Filtered %s: SL already hit (live=%.4f <= sl=%.4f)",
                    sym,
                    live_price,
                    sl,
                )
                return None
        elif direction == "SHORT":
            if live_price <= tp:
                log.info(
                    "Filtered %s: TP already hit SHORT (live=%.4f <= tp=%.4f)",
                    sym,
                    live_price,
                    tp,
                )
                return None
            if live_price >= sl:
                log.info(
                    "Filtered %s: SL already hit SHORT (live=%.4f >= sl=%.4f)",
                    sym,
                    live_price,
                    sl,
                )
                return None

    non_crypto = asset_class != "crypto"
    strat_name = pick.get("strategy", "")
    conf = _as_float(pick.get("confidence"), default=0.0)

    # ── STALE COPY TRADER CHECK (softened) ────────────────────────────
    # Check if ANY copy trader still holds this symbol in same direction.
    # Previous version checked exact strategy name which was too strict
    # (copy_trader_intel refreshes names each scan cycle).
    if strat_name.startswith("copy_hl_") or strat_name.startswith("clone_hl_"):
        try:
            import pathlib as _pl

            _ct_path = (
                _pl.Path(__file__).resolve().parent.parent
                / "copy_trader_intel"
                / "data"
                / "active_picks.json"
            )
            if _ct_path.exists():
                with open(_ct_path, "r", encoding="utf-8") as _cf:
                    _ct_picks = __import__("json").load(_cf)
                _still_held = any(
                    str(cp.get("symbol", "")).upper() == sym.upper()
                    and str(cp.get("direction", "")).upper()[:1] == direction[:1]
                    for cp in _ct_picks
                )
                # Only filter if NO trader holds this symbol+direction AND pick is > 24h old
                if not _still_held:
                    _age = pick.get("age_hours", 0) or 0
                    if _age > 24:
                        return None  # Old + no trader holds = truly stale
                    # Young picks get benefit of doubt (trader may have just entered)
        except Exception:
            pass  # Fail-open

    # ── CRYPTO SHORTS GATE (Regime Aware) ────────────────────────────
    # Live data: Crypto LONG 43.1% WR +9.90% PnL vs SHORT 15.3% WR -5.29% PnL
    # Block unless Fear/Greed is BEARISH (<35) or strategy is proven/copy trader.
    # ── IDEA 2: KILL SHORT TRADES OR FIX THEM ─────────────────────────
    # Data: LONG 48.2% WR vs SHORT 34.6% WR — 13.6pp spread, shorts lose 2:1
    # Option: Block all SHORTs unless proven (PROVEN tier or copy trader)
    if asset_class == "crypto" and direction in ("SHORT", "SELL"):
        is_proven = strat_name in PROVEN_WINNERS or strat_name.startswith("copy_hl_")
        is_bearish_market = fear_greed > 0 and fear_greed < 35
        if not is_proven and not is_bearish_market:
            # Hard block: SHORTs without proven edge = 34.6% WR (loser territory)
            log.info("Filtered %s: SHORT blocked (34.6%% WR vs LONG 48.2%% WR)", sym)
            return None

    # ── CRYPTO SHORTS GATE (Regime Aware) ────────────────────────────
    # Data: SHORTs 66% WR +0.81% avg vs LONGs 44% WR -2.32% in fear regime.
    # In extreme fear (FGI < 20), shorts are PROFITABLE — relax gate.
    # Only hard-block shorts in non-fear when unproven.
    if asset_class == "crypto" and direction in ("SHORT", "SELL"):
        is_proven = strat_name in PROVEN_WINNERS or strat_name.startswith("copy_hl_")
        is_bearish_market = fear_greed > 0 and fear_greed < 35
        if not is_proven and not is_bearish_market:
            pass  # Relaxed: penalty applied in scoring, not hard block

    # ── CONFIDENCE FLOOR (Adaptive) ──────────────────────────────────
    # Closed-picks audit 2026-04-06: conf 0.60-0.69 band = 1863 picks at 23% WR
    # Raise floor for SCALP mode (2617 picks at 27% WR dominates corpus).
    # SWING/POSITION keep the 0.55 floor (38-87% avg PnL — higher quality).
    pick_mode = str(pick.get("mode", "")).upper()
    if not pick_mode:
        # Infer mode when pick generators don't set it.
        # 1) Strategy name pattern: explicit scalp/swing keywords
        _sn_lower = strat_name.lower()
        if any(
            k in _sn_lower
            for k in (
                "scalp",
                "fear_greed_contrarian",
                "quan_engine_scalp",
                "volume_spike",
            )
        ):
            pick_mode = "SCALP"
        elif any(
            k in _sn_lower
            for k in ("swing", "altcoin_weakness", "weekly", "position", "regime_mild")
        ):
            pick_mode = "SWING"
        else:
            # 2) TP distance heuristic: tight TP → SCALP; wide → SWING
            _e = entry or 1.0
            _tp_pct = abs((tp - _e) / _e * 100) if tp else 0.0
            if asset_class == "crypto" and _tp_pct < 1.5:
                pick_mode = "SCALP"
            elif _tp_pct >= 3.0:
                pick_mode = "SWING"
            else:
                pick_mode = "SCALP"  # Default: treat unknown crypto as SCALP (stricter)
    # 2026-04-06 audit: 0.65-0.70 band = 14.2% WR on 928 picks — WORSE than <0.55 (39.8% WR)
    # Previous floor was 0.65 — directly depositing picks into the worst band.
    _conf_floor = 0.70 if (asset_class == "crypto" and pick_mode == "SCALP") else 0.55
    if asset_class == "crypto" and 0 < conf < _conf_floor:
        if strat_name not in PROVEN_WINNERS:
            return None
    # ── FORWARD WR THRESHOLD (2026-04-06) ───────────────────────
    # Data shows R:R >=2.5 is anti‑predictive; forward win‑rate is the strongest predictor.
    fwd_wr_val = _trusted_forward_wr(pick)
    if fwd_wr_val is None or fwd_wr_val < 0.55:
        # Reject low‑confidence forward‑WR picks – they historically yield ~30% WR.
        log.debug(
            "Filtered %s: forward_wr %.2f below 0.55 threshold", sym, fwd_wr_val or 0
        )
        return None
    # ── FEAR_GREED_CONTRARIAN SCALP BAN (2026-04-06) ─────────────────
    # 2660 picks at 27% WR driven by its SCALP application (all BUY).
    # Allow only in SWING mode with conf >= 0.75.
    if strat_name == "fear_greed_contrarian" and pick_mode == "SCALP":
        if strat_name not in PROVEN_WINNERS:
            log.info("Filtered %s: fear_greed_contrarian banned in SCALP mode", sym)
            return None

    open_ts = _parse_ts(
        pick.get("open_time") or pick.get("timestamp") or pick.get("entry_date", "")
    )
    try:
        if open_ts and open_ts.tzinfo is None:
            from datetime import timezone as _tz

            open_ts = open_ts.replace(tzinfo=_tz.utc)
        age_h = (now - open_ts).total_seconds() / 3600 if open_ts else 999
    except Exception:
        age_h = 999
    # Copy trader picks can be older (whales hold positions for days)
    strat_l = pick.get("strategy", "").lower()
    is_copy = "copy" in strat_l or "whale" in strat_l
    max_age = (
        72 if is_copy else 48
    )  # copy-trader entries can stay a bit longer, but not indefinitely
    if "clone_" in strat_l:
        max_age = 48  # clones degrade fast; stale clone positions poisoned the tab
    if age_h > max_age:
        return None

    pnl_pct = (
        ((live_price - entry) / entry * 100)
        if direction == "LONG"
        else ((entry - live_price) / entry * 100)
    )

    # ── THRESHOLD A & AFFINITY BONUS (2026-04-05 Hardening) ──────────
    if hf_policy_thresholds and affinity:
        bt_wr = affinity.get_backtest_win_rate(strat_name, sym)
        if bt_wr is not None:
            fwd_wr = _as_pct(pick.get("strat_fwd_wr") or pick.get("forward_wr"))
            fwd_trades = int(
                _as_float(
                    pick.get("strat_fwd_n") or pick.get("forward_trades"), default=0
                )
            )

            # Threshold A Check: Hard gate on win-rate discrepancy
            if not hf_policy_thresholds.validate_threshold_a(bt_wr, fwd_wr, fwd_trades):
                log.info(
                    f"Filtered {sym} ({strat_name}): Threshold A failed (BT {bt_wr * 100:.1f}% vs FWD {fwd_wr:.1f}%)"
                )
                return {"_filter": "threshold_a"}

            # Affinity Bonus: Prioritize strategy-symbol pairs with high OOS performance
            aff_score = affinity.get_affinity(strat_name, sym)
            if aff_score is not None:
                if aff_score >= 0.8:
                    elite += 15  # Institutional-grade affinity
                elif aff_score >= 0.6:
                    elite += 10
                elif aff_score >= 0.4:
                    elite += 5
                elif aff_score < 0.2:
                    elite -= 20  # Severe misfit penalty

    if tp and entry:
        total = (tp - entry) if direction == "LONG" else (entry - tp)
        remain = (tp - live_price) if direction == "LONG" else (live_price - tp)
        tp_rem = (remain / total * 100) if total else 0
    else:
        tp_rem = 50
    if tp_rem < 10:
        log.info(
            "Filtered %s: TP remaining %.1f%% < 10%% (live=%.4f, tp=%.4f, ep=%.4f)",
            sym,
            tp_rem,
            live_price,
            tp,
            entry,
        )
        return None

    sl_dist = abs(live_price - sl) / live_price * 100 if sl else 0
    # ── SL NOISE GATE (2026-04-06 closed-picks audit) ─────────────────
    # 12% of losses had SL < 0.3% from entry — noise-triggered exits
    # Min SL distance: 0.3% for crypto, 0.15% for non-crypto (tighter spreads)
    _sl_min_pct = 0.15 if non_crypto else 0.30
    if sl and 0 < sl_dist < _sl_min_pct and strat_name not in PROVEN_WINNERS:
        log.info(
            "Filtered %s: SL too tight (%.2f%% < %.2f%% noise floor)",
            sym,
            sl_dist,
            _sl_min_pct,
        )
        return None
    risk = abs(live_price - sl) if sl else 0
    reward = abs(tp - live_price) if tp else 0
    rr = round(reward / risk, 2) if risk > 0 else 0
    # Minimum R:R floor (block truly terrible risk/reward)
    if rr < 0.8 and rr > 0:
        log.info(
            "Filtered %s: R:R %.2f < 0.8 (reward=%.4f, risk=%.4f)",
            sym,
            rr,
            reward,
            risk,
        )
        return None
    # R:R SWEET SPOT FILTER: Block anti-predictive high R:R (data-backed)
    # Data: R:R 1.4 = 80% WR, R:R 1.8 = 61.1% WR, R:R 2.1 = 74.8% WR
    #       R:R 2.5 = 30.6% WR, R:R 5.0 = 23.1% WR — HIGHER R:R = LOWER WR!
    # Sweet spot is 1.4-2.1. Block anti-predictive high R:R.
    if rr > 2.5:
        log.info(
            "Filtered %s: R:R %.2f > 2.5 (anti-predictive: 30.6%% WR at R:R 2.5+)",
            sym,
            rr,
        )
        return None

    # ── OPTIONAL INSTITUTIONAL CONVICTION STACK (config/hf_conviction_stack.json) ──
    try:
        from alpha_engine.conviction_stack import (
            institutional_filter_reason,
            load_conviction_stack_config,
        )

        _cstack = load_conviction_stack_config()
        _inst_r = institutional_filter_reason(
            pick,
            rr=rr,
            pick_mode=pick_mode,
            asset_class=asset_class,
            now=now,
            cfg=_cstack,
        )
        if _inst_r:
            log.info("Filtered %s: conviction_stack %s", sym, _inst_r)
            return None
    except Exception:
        pass

    regime = _regime_for_symbol(sym, regime_data)

    # ── REGIME-DIRECTION GATE (config/regime_direction_gates.json; default OFF) ──
    try:
        from alpha_engine.regime_direction_gate import midcap_long_blocked_in_weak_regime

        _reg_reason = midcap_long_blocked_in_weak_regime(
            pick,
            sym,
            direction,
            regime,
            proven_winners=PROVEN_WINNERS,
            strat_symbol_affinity=_STRAT_SYM_AFFINITY,
        )
        if _reg_reason:
            log.info("Filtered %s: %s (regime=%s)", sym, _reg_reason, regime)
            return None
    except Exception:
        pass

    # --- SCORING (v2 — ChatGPT/Kimi cross-AI audit, 2026-03-23) ---
    # Removed "currently_winning" (survivorship bias / positive feedback loop).
    # Reduced regime_match from 40% to 25% (fast_regime_detector is new/unproven).
    # Increased elite_quality to 35% (track record is the most proven predictor).
    # Added htf_alignment at 10% (higher-timeframe confirmation from htf_confirmation.py).
    #
    # New weights: regime 25, elite 35, freshness 15, tp_upside 15, htf_alignment 10 = 100
    if non_crypto:
        regime_max = 15  # down further — crypto regime doesn't drive forex/equity
        quality_max = 40  # track record matters even more for non-crypto
    else:
        regime_max = 25
        quality_max = 35

    score = 0
    # 1. Direction matches regime (25 pts max, was 40)
    if (direction == "SHORT" and regime == "bear") or (
        direction == "LONG" and regime == "bull"
    ):
        direction_score = regime_max
    elif regime == "neutral":
        direction_score = regime_max // 2
    else:
        direction_score = 0
    score += direction_score
    try:
        from alpha_engine.regime_direction_gate import regime_direction_score_delta

        score += regime_direction_score_delta(sym, direction, regime)
    except Exception:
        pass
    # 2. Elite/quality score (35 pts max, was 20)
    # IDEA 1: Elite score CAP at 80 (not floor) — data shows 91-100 = -0.38% avg (LOSES)
    # Only 71-80 is the sweet spot at +0.78% avg. Cap prevents overconfidence.
    elite_capped = min(elite, 80)
    quality_score = round(elite_capped / 100 * quality_max)
    score += quality_score
    # 3. Freshness (15 pts — unchanged)
    freshness_score = (
        15
        if age_h < 1
        else 12
        if age_h < 4
        else 8
        if age_h < 12
        else 4
        if age_h < 24
        else 0
    )
    score += freshness_score
    # 4. TP remaining / upside (15 pts — unchanged)
    upside_score = 15 if tp_rem > 70 else 10 if tp_rem > 50 else 5 if tp_rem > 30 else 0
    score += upside_score
    # 5. HTF alignment (10 pts — replaces currently_winning)
    # Uses htf_bias from htf_confirmation.py stored in pick's extra dict.
    extra = pick.get("extra", {})
    htf_bias = extra.get("htf_bias", "")
    if htf_bias and htf_bias not in ("N/A", "NEUTRAL", ""):
        # HTF bias matches pick direction → full points
        if (direction == "LONG" and htf_bias == "BULLISH") or (
            direction == "SHORT" and htf_bias == "BEARISH"
        ):
            htf_score = 10
        else:
            # HTF bias contradicts pick direction → 0 points
            htf_score = 0
    else:
        # No HTF data or neutral → 5 pts (don't penalize missing data)
        htf_score = 5
    score += htf_score

    # ── IDEA 1: STRATEGY×SYMBOL LOCKING BONUS ───────────────────────────
    # Data shows specific strategy-symbol pairs with extraordinary performance:
    # st_fear_greed_contrarian × DOTUSDT: 40 trades, 97.5% WR
    # st_fear_greed_contrarian × SUIUSDT: 36 trades, 88.9% WR
    # st_obv_support_divergence × ARBUSDT: 15 trades, 86.7% WR
    strategy_symbol_bonus = 0
    try:
        _ss_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "data",
            "strategy_symbol_registry.json",
        )
        if os.path.exists(_ss_path):
            import json as _ss_json

            with open(_ss_path, encoding="utf-8") as _ss_f:
                _ss_registry = _ss_json.load(_ss_f).get("strategy_symbol_pairs", {})
            _ss_key = f"{strat_name}|{sym}"
            _ss_data = _ss_registry.get(_ss_key, {})
            _ss_n = int(_ss_data.get("n", 0))
            _ss_wr = float(_ss_data.get("win_rate", 0))
            if _ss_n >= 5 and _ss_wr >= 60:
                strategy_symbol_bonus = 15  # Proven pair gets +15
            elif _ss_n >= 3 and _ss_wr >= 70:
                strategy_symbol_bonus = 10
    except Exception:
        pass  # Fail-open

    # 6. PROVEN WINNER BOOST (0-15 pts)
    winner_boost = 0
    if strat_name in PROVEN_WINNERS:
        winner_boost = PROVEN_WINNERS[strat_name]["boost"]
    else:
        for prefix, boost in PROVEN_PREFIXES.items():
            if strat_name.startswith(prefix):
                winner_boost = max(winner_boost, boost)
                break
    # Multi-symbol strength adjustment: boost strategies that work across many pairs
    try:
        _tiers_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "data",
            "ab_test_portfolios",
            "symbol_strength_tiers.json",
        )
        if os.path.exists(_tiers_path):
            import json as _json

            with open(_tiers_path, encoding="utf-8") as _tf:
                _tiers = _json.load(_tf).get("details", {})
            _strat_tier = _tiers.get(strat_name, {})
            _sym_boost = _strat_tier.get("boost", 0)
            if _sym_boost > 0:
                winner_boost += _sym_boost
    except Exception:
        pass  # Fail-open
    # Add strategy×symbol locking bonus
    score = min(100, score + winner_boost + strategy_symbol_bonus)

    # 7. COPY TRADER PREMIUM (+10 pts LONG, +20 pts SHORT)
    # Only vetted copy feeds qualify. Raw clone / Bitget / Binance sentiment
    # sources are intentionally excluded from Smart Picks.
    # Directional split: copy trader SHORTs = 91.7% WR vs LONGs = baseline.
    # Source: 2026-04-08 audit — copy_trader SHORT outperforms LONG by 91.7pp.
    is_copy_trader = _is_vetted_copy_pick(pick)
    if is_copy_trader:
        if direction in ("SHORT", "SELL"):
            copy_boost = 20  # 91.7% WR on copy SHORT picks
        else:
            copy_boost = 10  # Standard copy premium for LONGs
    else:
        copy_boost = 0
    score = min(100, score + copy_boost)

    # 8. CONFLUENCE BOOST — DISABLED (Spearman r=-0.075, anti-predictive)
    # Data from 1,879 closed trades: high agreement_count = WORSE outcomes.
    # Consensus multiplier capped at 1.0x in aggregator.py and elite_scorer.py.
    # Do NOT re-enable without new evidence.
    confluence_boost = 0

    # CONSENSUS DEAD ZONE PENALTY (2026-04-08 audit)
    # 3-4 strategies agreeing = 14.8% WR — the WORST bucket in the corpus.
    # Solo signals (1-2) or high consensus (5+) both outperform 3-4.
    # Medium herding = noise not alpha; penalise to avoid false confidence.
    # Source: 1,879 closed trades, Spearman r=-0.075 on agreement_count.
    _agreeing = int(
        pick.get("agreement_count", 0)
        or pick.get("system_agreement_count", 0)
        or 0
    )
    if 3 <= _agreeing <= 4:
        score = max(0, score - 20)
        explanation_parts.append(
            f"Consensus dead zone (-20, {_agreeing} systems = 14.8%% WR)"
        )

    # 9. HOURLY MONITOR SCORING OVERRIDES (dynamic, data-driven)
    # Loaded from scoring_overrides.json written by hourly_performance_monitor.py
    # This adjusts scores based on live strategy momentum without code changes.
    try:
        _override_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "data", "scoring_overrides.json"
        )
        if os.path.exists(_override_path):
            import json as _json

            with open(_override_path, encoding="utf-8") as _of:
                _overrides = _json.load(_of).get("adjustments", {})
            _strat_override = _overrides.get(strat_name, {})
            _monitor_boost = _strat_override.get("boost", 0)
            if _monitor_boost != 0:
                score = max(0, min(100, score + _monitor_boost))
    except Exception:
        pass  # Fail-open: don't break scoring if overrides file is bad

    # 10. SYNTHETIC DATA ORIGIN PENALTY (2026-04-06)
    # Strategies whose parameters were tuned on synthetic data get penalized.
    # They must prove themselves on real forward data before ranking highly.
    synthetic_penalty = 0
    _is_synthetic = False
    if strat_name in SYNTHETIC_ORIGIN_STRATEGIES:
        _is_synthetic = True
        # Check if strategy has been validated on real forward data
        _fwd_n = int(
            _as_float(pick.get("strat_fwd_n") or pick.get("forward_trades"), default=0)
        )
        if _fwd_n < 10:
            # Not enough real forward trades — full penalty
            synthetic_penalty = SYNTHETIC_ORIGIN_PENALTY
        elif _fwd_n < 30:
            # Some forward data but not enough — half penalty
            synthetic_penalty = SYNTHETIC_ORIGIN_PENALTY // 2
        # else: 30+ real forward trades → penalty waived (real data validated)
        score = max(0, score + synthetic_penalty)

    # 11. ANTI-OVERFIT GATE (2026-04-06 — wired from orphaned module)
    # Strategies not in the 8-check validation registry get -20 penalty.
    # Gold-standard strategies (DSR+FDR+anti-overfit) get +5.
    # FAIL-OPEN: if registry unavailable, no adjustment applied.
    _ao_delta, _ao_reason = 0, ""
    try:
        try:
            from alpha_engine.anti_overfit_gate import (
                get_anti_overfit_score_adjustment as _get_ao,
            )
        except ImportError:
            from anti_overfit_gate import get_anti_overfit_score_adjustment as _get_ao
        _ao_delta, _ao_reason = _get_ao(strat_name)
        if _ao_delta != 0:
            score = max(0, min(100, score + _ao_delta))
    except Exception:
        pass  # Fail-open: never block scoring on registry issues

    # 12. DSR PICK FILTER (2026-04-06 — wired from orphaned module)
    # Strategies flagged as noise by Deflated Sharpe Ratio get -15 penalty.
    # DSR-validated strategies get +8 bonus.
    # FAIL-OPEN: if DSR results unavailable, no adjustment.
    _dsr_delta, _dsr_reason = 0, ""
    try:
        try:
            from alpha_engine.dsr_pick_filter import (
                get_dsr_score_adjustment as _get_dsr,
            )
        except ImportError:
            from dsr_pick_filter import get_dsr_score_adjustment as _get_dsr
        _dsr_delta, _dsr_reason = _get_dsr(strat_name)
        if _dsr_delta != 0:
            score = max(0, min(100, score + _dsr_delta))
    except Exception:
        pass  # Fail-open

    # 13. FORWARD WR GATE (2026-04-06 — moved from quality_gates.py to where it fires)
    # Block picks from strategies with <40% forward WR on ≥20 closed trades.
    # Evidence: HBARUSDT 39.2% WR on 194 trades was passing through — clear loser.
    _fwd_wr_pct = _as_pct(_trusted_forward_wr(pick))
    _fwd_trade_n = int(_as_float(_trusted_forward_trades(pick), default=0))
    if _fwd_wr_pct > 0 and _fwd_wr_pct < 40.0 and _fwd_trade_n >= 20:
        if strat_name not in PROVEN_WINNERS and not _is_vetted_copy_pick(pick):
            return None  # Hard block: statistically confirmed loser strategy

    # ── TIME-OF-DAY GATE APPLICATION ─────────────────────────────────
    # Apply time-of-day gate based on pick's creation time (UTC), not current time
    # Use pick's open_time or timestamp to determine hour it was created
    try:
        _pick_ts = _parse_ts(
            pick.get("open_time") or pick.get("timestamp") or pick.get("entry_date", "")
        )
        if _pick_ts and _pick_ts.tzinfo is None:
            from datetime import timezone as _tz

            _pick_ts = _pick_ts.replace(tzinfo=_tz.utc)
        if _pick_ts:
            _pick_hour = _pick_ts.hour  # Already UTC from _parse_ts
            if _pick_hour in BLOCKED_HOURS_UTC and strat_name not in PROVEN_WINNERS:
                # Soft penalty instead of hard block (allow proven strategies)
                score = max(0, score - 15)
                explanation_parts.append(f"TIME_OF_DAY penalty UTC {_pick_hour} (-15)")
            elif _pick_hour in PREFERRED_HOURS_UTC:
                explanation_parts.append(f"TIME_OF_DAY bonus UTC {_pick_hour} (+5)")
                score = min(100, score + 5)
    except Exception:
        pass

    # 14. SWING MODE BONUS (2026-04-06 closed-picks audit)
    # SWING: 78 picks, avg +0.87% per pick vs SCALP avg -0.16%
    # SCALP BUY/LONG: 2617 picks, 27% WR — systemically weak
    _mode_adjustment = 0
    if pick_mode == "SWING":
        _mode_adjustment = +15  # Empirical: SWING avg +0.87% vs SCALP -0.16%
    elif pick_mode == "SCALP" and strat_name not in PROVEN_WINNERS:
        _mode_adjustment = -10  # Penalize unproven SCALP picks
    if _mode_adjustment != 0:
        score = max(0, min(100, score + _mode_adjustment))

    # 15. HIGH CONFIDENCE BONUS (2026-04-06 closed-picks audit)
    # conf >= 0.80: 79% WR, avg +0.13% — clear institutional-grade threshold
    # conf 0.65-0.70 (now filtered): was 14.2% WR on 928 picks — floor raised to 0.70
    _conf_adjustment = 0
    if conf >= 0.80:
        _conf_adjustment = +12  # Empirical: 79% WR at this threshold
    elif 0.70 <= conf < 0.75 and pick_mode == "SCALP":
        _conf_adjustment = -4  # 0.70-0.75 band: 33.3% WR — mild underperformer
    if _conf_adjustment != 0:
        score = max(0, min(100, score + _conf_adjustment))

    # 16. DAY-OF-WEEK SCORING (2026-04-06 deep analysis)
    # DoW WR gap: 11.7 pp between Wed (33.6%) and Thu (21.9%).
    # SWING Tuesday 100% WR (12/12); SWING Sunday 0% WR (11/11).
    _dow_adjustment = 0
    try:
        import datetime as _dt

        _now_dow = _dt.datetime.now(_dt.timezone.utc).weekday()  # 0=Mon … 6=Sun
        _DOW_ADJUST = {
            0: -7,
            3: -10,
            6: -7,
            1: +8,
            2: +6,
        }  # Mon=-7, Thu=-10, Sun=-7, Tue=+8, Wed=+6
        _dow_adjustment = _DOW_ADJUST.get(_now_dow, 0)
        # SWING Tuesday mega-bonus: 12/12 wins historically (p<0.0002)
        if pick_mode == "SWING" and _now_dow == 1:
            _dow_adjustment += 15
        # SWING Sunday hard block: 0/11 wins; weekend thin liquidity destroys SWING
        if pick_mode == "SWING" and _now_dow == 6:
            log.info("Filtered %s: SWING Sunday hard block (0%% WR historically)", sym)
            return None
    except Exception:
        _dow_adjustment = 0
    if _dow_adjustment != 0:
        score = max(0, min(100, score + _dow_adjustment))

    # 17. POSITION MODE HARD BLOCK (2026-04-06)
    # POSITION BUY: 0/13 wins, avg -1.178%. Disable entirely.
    if pick_mode == "POSITION":
        log.info(
            "Filtered %s: POSITION mode blocked (0%% WR on 13 historical picks)", sym
        )
        return None

    # 18. GLOBAL MINIMUM SCORE FLOOR (2026-04-07)
    # Score <50: 36.6% WR, avg -0.39% on 1,830 picks — systematic loser pool.
    # Score 50-60: 54.4% WR, avg +0.51% — profitable zone starts here.
    # Score 65+: 60.7-70.8% WR — hedge fund territory.
    # Gate: require score >= 50 globally; SCALP/INTRADAY require >= 60.
    # PROVEN_WINNERS are exempt (explicit operator override).
    _global_min = 60 if pick_mode in ("SCALP", "INTRADAY") else 50
    if score < _global_min and strat_name not in PROVEN_WINNERS:
        log.info(
            "Filtered %s: score %d below global floor %d (mode=%s)",
            sym,
            score,
            _global_min,
            pick_mode,
        )
        return None

    # Build concise explanation with only the strong factors
    explanation_parts = []
    if synthetic_penalty < 0:
        explanation_parts.append(f"SYNTHETIC ORIGIN penalty ({synthetic_penalty})")
    if _ao_reason:
        explanation_parts.append(_ao_reason)
    if _dsr_reason:
        explanation_parts.append(_dsr_reason)
    if confluence_boost > 0:
        explanation_parts.append(f"Confluence boost (+{confluence_boost})")
    if copy_boost > 0:
        explanation_parts.append(f"Copy trader premium (+{copy_boost})")
    if winner_boost > 0:
        explanation_parts.append(f"Proven winner boost (+{winner_boost})")
    if direction_score >= regime_max * 0.75:
        explanation_parts.append(
            f"Direction matches {regime.upper()} regime (+{direction_score})"
        )
    if elite >= 60:
        explanation_parts.append(f"High quality score {elite} (+{quality_score})")
    if age_h < 4:
        explanation_parts.append(f"Fresh signal {age_h:.1f}h ago (+{freshness_score})")
    if tp_rem > 50:
        explanation_parts.append(f"{tp_rem:.0f}% upside to TP (+{upside_score})")
    if htf_score == 10:
        explanation_parts.append(f"HTF confirms {direction} (+{htf_score})")
    elif htf_score == 0:
        explanation_parts.append(f"HTF contradicts {direction} (+0)")

    # Step 19. TRUST TIER BOOST (2026-04-07 deep quant audit)
    # PROVEN tier: 70.5% WR on 726 trades — hedge-fund level. Boost heavily.
    # RELIABLE tier: 41.4% WR — marginal, no adjustment.
    # UNTRUSTED/BANNED tier: actively loses money — penalize.
    _trust_tier_boost = 0
    _trust_tier_raw = str(pick.get("trust_tier") or "").upper()
    if _trust_tier_raw == "PROVEN":
        _trust_tier_boost = +15  # 70.5% WR historical — concentrate here
        explanation_parts.append(f"PROVEN tier boost (+15)")
    elif _trust_tier_raw == "UNTRUSTED":
        _trust_tier_boost = -10  # 36.7% WR, -0.29% avg
    elif _trust_tier_raw == "BANNED":
        _trust_tier_boost = -20  # 40.4% WR, -0.41% avg — should be dead
    if _trust_tier_boost != 0:
        score = max(0, min(100, score + _trust_tier_boost))

    # Step 20. SHORT STRUCTURAL PENALTY (2026-04-07 deep quant audit)
    # LONG: 48.2% WR (n=3,151) | SHORT: 34.6% WR (n=35)
    # System is structurally bad at shorting. Penalize unless:
    # - PROVEN_WINNERS with explicit short track record
    # - Extreme fear market (FGI < 20) where shorts historically work
    # - mt_fear_greed_contrarian which is specifically contrarian
    if direction in ("SHORT", "SELL") and asset_class == "crypto":
        _is_short_exempt = (
            strat_name in PROVEN_WINNERS
            or _is_vetted_copy_pick(pick)
            or (fear_greed > 0 and fear_greed < 25)
        )
        if not _is_short_exempt:
            score = max(0, score - 15)  # -15 structural penalty for unproven shorts
            explanation_parts.append(
                "SHORT structural penalty (-15, 34.6% historical WR)"
            )

    # Step 20b. BEAR REGIME MID-CAP LONG GATE (2026-04-08 feedback validation)
    # Feedback: mid-cap LONGs in WEAK regime = 10% WR, -3.19% avg (catastrophic)
    # Dashboard: MAJORS LONG still 56.4% WR in all regimes — exempt those.
    # Gate: in BEAR/WEAK/RANGING regime, non-major LONGs get -25 penalty.
    # SHORTs on alts in BEAR get +10 bonus (71% WR per feedback).
    if asset_class == "crypto" and regime in ("bear", "bearish", "weak", "ranging", "sideways"):
        if direction in ("LONG", "BUY") and sym not in MAJOR_SYMBOLS:
            if strat_name not in PROVEN_WINNERS:
                score = max(0, score - 25)
                explanation_parts.append(
                    f"BEAR regime mid-cap LONG gate (-25, regime={regime})"
                )
        elif direction in ("SHORT", "SELL") and sym not in MAJOR_SYMBOLS:
            # Mid-cap SHORTs work in BEAR (71% WR feedback)
            score = min(100, score + 10)
            explanation_parts.append(
                f"BEAR regime mid-cap SHORT bonus (+10, regime={regime})"
            )

    # Step 21. STRATEGY×SYMBOL AFFINITY (2026-04-07 deep quant audit)
    # Specific combos have extraordinary verified edge beyond strategy-level tracking.
    # Only applied when both sides of the pairing have been validated.
    _affinity_boost = _STRAT_SYM_AFFINITY.get(strat_name, {}).get(sym, 0)
    if _affinity_boost > 0:
        score = min(100, score + _affinity_boost)
        explanation_parts.append(
            f"Strategy×Symbol affinity {strat_name}×{sym} (+{_affinity_boost})"
        )

    # Step 22. FORWARD WR BONUS (2026-04-07 deep quant audit)
    # FwdWR >= 60%: 69.1% realized WR, +1.385% avg — GOLD MINE
    # FwdWR >= 50%: 69.4% realized WR, +0.907% avg — also gold mine
    # Gate already blocks fwd WR < 40% (Step 13). Now add a bonus for proven performers.
    if _fwd_wr_pct >= 60.0 and _fwd_trade_n >= 10:
        score = min(100, score + 10)
        explanation_parts.append(f"FwdWR {_fwd_wr_pct:.0f}% gold tier (+10)")
    elif _fwd_wr_pct >= 50.0 and _fwd_trade_n >= 10:
        score = min(100, score + 5)
        explanation_parts.append(f"FwdWR {_fwd_wr_pct:.0f}% solid (+5)")

    # Step 23. TECHNICAL VERDICT BONUS (2026-04-07 deep quant audit)
    # BUY verdict: 57.2% WR, +0.68% avg | NONE: 42.1% WR, -0.10% avg
    # STRONG BUY: 50.1% WR (over-aggressive) | STRONG SELL: 58.6% for shorts
    _technical_verdict = str(
        pick.get("technical_verdict") or pick.get("verdict") or ""
    ).upper()
    if _technical_verdict == "BUY" and direction in ("LONG", "BUY"):
        score = min(100, score + 7)
        explanation_parts.append("Technical BUY verdict (+7)")
    elif _technical_verdict == "STRONG SELL" and direction in ("SHORT", "SELL"):
        score = min(100, score + 7)
        explanation_parts.append("Technical STRONG SELL verdict (+7)")
    elif not _technical_verdict or _technical_verdict == "NONE":
        score = max(0, score - 5)  # No clear signal = slight drag

    # Filters
    filt = None
    if (
        sym.replace("USDT", "").replace("USD", "").upper() in MEME_TOKENS
        and direction == "LONG"
        and regime == "bear"
    ):
        filt = "meme_long_bear"
    # --- DIRECTION-SENTIMENT SCORING (data-driven) ---
    # Data: SHORTs 66% WR +0.81% in fear vs LONGs 44% WR -2.32%.
    # Extreme fear (FGI < 20): BOOST shorts +15, penalize longs -15.
    # Extreme greed (FGI > 85): penalize shorts -15.
    if not non_crypto:
        regime_l = str(regime).lower()
        if fear_greed > 0 and fear_greed < 20:
            if direction in ("SHORT", "SELL"):
                score = min(100, score + 15)  # SHORT boost in extreme fear
                explanation_parts.append(f"SHORT boost in fear FGI={fear_greed} (+15)")
            elif direction in ("LONG", "BUY"):
                score = max(0, score - 15)  # LONG penalty in extreme fear
        elif (
            fear_greed > 85
            and regime_l in ("bull", "bullish")
            and direction in ("SHORT", "SELL")
        ):
            score = max(0, score - 15)  # Penalty not block
    if direction_score == 0 and score < 45:
        filt = "wrong_direction"  # Lowered from 70: ML-composite handles ranking now

    # MTF soft scoring (crypto only): boost MTF-confirmed picks, penalize misaligned
    # Score adjustments from mtf_gate: STRONG +10, MODERATE +5, WEAK -10, BLOCKED -25
    mtf_aligned = True
    mtf_agreement_ratio = "N/A"
    mtf_score_adj = 0
    mtf_recommendation = "NO_DATA"
    if _HAS_MTF_GATE and asset_class == "crypto":
        try:
            mtf_dir = "BULL" if direction in ("LONG", "BUY") else "BEAR"
            mtf_result = _check_mtf(sym, mtf_dir)
            mtf_aligned = bool(mtf_result.get("aligned", True))
            mtf_agreement_ratio = mtf_result.get("agreement", "N/A")
            mtf_recommendation = mtf_result.get("recommendation", "NO_DATA")
            mtf_score_adj = int(mtf_result.get("score_adjustment", 0))
            # Apply soft score adjustment (clamp so score stays 0-100)
            score = max(0, min(100, score + mtf_score_adj))
            # Add to explanation
            if mtf_score_adj > 0:
                explanation_parts.append(
                    f"MTF {mtf_recommendation} {mtf_agreement_ratio} (+{mtf_score_adj})"
                )
            elif mtf_score_adj < 0:
                explanation_parts.append(
                    f"MTF {mtf_recommendation} {mtf_agreement_ratio} ({mtf_score_adj})"
                )
            # Hard gate only for very weak picks: BLOCKED MTF + score still < 55 after penalty
            if not mtf_aligned and score < 55:
                filt = "mtf_not_aligned"
        except Exception:
            mtf_aligned = True  # Don't block on errors
            mtf_agreement_ratio = "ERROR"
            mtf_recommendation = "ERROR"

    # --- CONFLUENCE CONVICTION BOOST (Institutional Herding) ---
    # Signals with 3+ agreeing source systems represent high-conviction flow.
    # Data: 3+ independent sources = 55.6% WR vs 34.3% single-source noise.
    # ---------------------------------------------------------------------------
    sources = pick.get("source_systems", [])
    if isinstance(sources, list) and len(sources) >= 3:
        score += 15  # 15pt boost for multi-system institutional herding
        pick["confluence_boost_active"] = True
    elif isinstance(sources, list) and len(sources) == 2:
        score += 5  # minor boost for secondary confirmation
    elif isinstance(sources, str) and "," in sources:
        # Fallback for comma-separated string format
        s_count = len(sources.split(","))
        if s_count >= 3:
            score += 15
            pick["confluence_boost_active"] = True
        elif s_count == 2:
            score += 5
    # ---------------------------------------------------------------------------

    # Ensemble gate (crypto only): 2-of-3 independent signals must agree
    ensemble_aligned = 0
    if asset_class == "crypto" and not filt:
        try:
            from alpha_engine.ensemble_gate import check_ensemble as _check_ensemble

            ens_dir = (
                direction
                if direction in ("LONG", "SHORT")
                else ("LONG" if direction == "BUY" else "SHORT")
            )
            ens = _check_ensemble(sym, ens_dir)
            ensemble_aligned = ens.get("signals_aligned", 0)
            if not ens.get("passes", True) and score < 65:
                # 2-of-3 signals don't agree AND score is mediocre
                filt = "ensemble_not_aligned"
            if ensemble_aligned >= 3:
                score += 5  # all 3 signal categories agree — bonus
        except Exception:
            pass  # fail-open

    # ── EQUITY FACTOR MODEL + EARNINGS PEAD BOOST ────────────────────
    # For equity picks: apply multi-factor scoring (Value/Momentum/Quality)
    # and Post-Earnings Announcement Drift (PEAD) confidence boost.
    # This modifies score by up to +/-10 pts based on fundamental factors.
    factor_boost_pts = 0
    if asset_class == "equity":
        try:
            from equity_factor_model import (
                compute_factor_boost,
                compute_earnings_boost,
                compute_factor_score,
            )

            _fb = compute_factor_boost(sym)
            _eb = compute_earnings_boost(sym)
            # Convert confidence adjustments to score points (0.10 conf ~ 10 pts)
            factor_boost_pts = int((_fb + _eb) * 100)
            if factor_boost_pts != 0:
                score = max(0, min(100, score + factor_boost_pts))
                _fs, _fd = compute_factor_score(sym)
                if factor_boost_pts > 0:
                    explanation_parts.append(
                        f"Factor+PEAD boost (+{factor_boost_pts}, {_fd})"
                    )
                else:
                    explanation_parts.append(
                        f"Factor+PEAD penalty ({factor_boost_pts}, {_fd})"
                    )
        except ImportError:
            pass
        except Exception:
            pass  # Fail-open: don't break scoring

    # SANDBOX trust_tier cap (2026-04-06): SANDBOX strategies are paper-only by policy.
    # Cap their smart_score at 60 so they cannot displace PROVEN/VALIDATING picks at top.
    # Vetted copy traders and PROVEN_WINNERS are exempt (they carry real track records).
    _trust_tier = str(pick.get("trust_tier") or "").upper()
    if (
        _trust_tier == "SANDBOX"
        and strat_name not in PROVEN_WINNERS
        and not _is_vetted_copy_pick(pick)
    ):
        if score > 60:
            score = 60
            explanation_parts.append("SANDBOX cap (≤60)")

        # Rebuild explanation after MTF scoring may have added parts
    explanation = (
        " | ".join(explanation_parts) if explanation_parts else f"Score {score}/100"
    )

    # ML-composite ranking (replaces elite_score as primary ranker)
    _ml_comp, _rank_method = _compute_ml_composite(pick)

    # ── HTF bias: pass through from source pick's extra dict ────────
    _htf_bias_val = (
        extra.get("htf_bias")
        or pick.get("htf_bias")
        or pick.get("htf_alignment")
        or pick.get("regime_at_entry")
        or pick.get("regime_trend_direction")
        or None
    )
    if not _htf_bias_val or _htf_bias_val in ("N/A", ""):
        if htf_score == 10:
            _htf_bias_val = "BULLISH" if direction == "LONG" else "BEARISH"
        elif htf_score == 0 and htf_bias:
            _htf_bias_val = "BEARISH" if direction == "LONG" else "BULLISH"
        else:
            _htf_bias_val = "NEUTRAL"

    # ── Strategy forward performance: pass through from source pick ──
    _strat_fwd_wr = _trusted_forward_wr(pick)
    _strat_fwd_trades = _trusted_forward_trades(pick)
    _strat_fwd_pf = _trusted_forward_pf(pick)
    if _strat_fwd_wr is not None:
        _strat_fwd_wr = float(_strat_fwd_wr)
        if 0 < _strat_fwd_wr <= 1.0:
            _strat_fwd_wr = round(_strat_fwd_wr * 100, 1)
    if _strat_fwd_trades is not None:
        _strat_fwd_trades = int(float(_strat_fwd_trades))

    # Asset-specific sanity check (e.g. Gold GC=F Bad Data Protection)
    if sym == "GC=F":
        # Realistic gold prices 2025-2026: 2200-3500. 4700+ is definitely bad data.
        if entry < 1800 or entry > 3800:
            return None
    # General sanity check: if entry is more than 40% away from live price, discard (bad data/flash crash)
    if abs(entry - live_price) / live_price > 0.4:
        return None

    try:
        from alpha_engine.conviction_stack import forward_track_record_score_boost

        _fextra = forward_track_record_score_boost(pick)
        if _fextra:
            score = min(100, score + _fextra)
    except Exception:
        pass

    # NON-CRYPTO ELITE SCORE AMPLIFICATION (2026-04-08 audit)
    # Spearman ρ=+0.39 on non-crypto vs ρ=+0.11 on crypto.
    # Elite_score is a meaningful ranking signal for forex/equity but noisy for crypto.
    # Apply a bonus proportional to elite_score only for non-crypto picks.
    if non_crypto and float(elite) > 0:
        _nc_elite_bonus = min(15, round(float(elite) * 0.18))
        if _nc_elite_bonus > 0:
            score = min(100, score + _nc_elite_bonus)
            explanation_parts.append(
                f"Non-crypto elite amplification (+{_nc_elite_bonus}, elite={elite:.0f}, ρ=+0.39)"
            )

    _out = {
        "symbol": sym,
        "direction": direction,
        "smart_score": score,
        "elite_score": elite,
        "entry": entry,
        "live": live_price,
        "tp": tp,
        "sl": sl,
        "pnl_pct": round(pnl_pct, 2),
        # Canonical aliases keep smart_picks.json interoperable with the
        # audit/dashboard schema instead of forcing every consumer to know the
        # abbreviated smart-picks-only field names.
        "score": validated_score if validated_score is not None else elite,
        "entry_price": entry,
        "current_price": live_price,
        "live_price": live_price,
        "take_profit": tp,
        "stop_loss": sl,
        "rr_ratio": rr,
        "risk_reward": rr,
        "confidence": _as_float(pick.get("confidence"), default=0.0),
        "tp_remaining_pct": round(tp_rem, 1),
        "age_hours": round(age_h, 1),
        "strategy": str(pick.get("strategy") or pick.get("source_system") or "unknown"),
        "source": str(pick.get("source") or pick.get("source_system") or "unknown"),
        "source_system": str(pick.get("source_system") or "unknown"),
        "system": str(pick.get("system") or pick.get("strategy") or "unknown"),
        "trust_score": pick.get("trust_score"),
        "trust_label": pick.get("trust_label"),
        "trust_tier": pick.get("trust_tier", ""),
        "research_cohort": pick.get("research_cohort"),
        "agreement_count": pick.get("agreement_count"),
        "source_systems": pick.get("source_systems"),
        "forward_wr": pick.get("forward_wr"),
        "forward_trades": pick.get("forward_trades"),
        "validated_score": validated_score,
        "timeframe": pick.get("timeframe", "SWING"),
        "asset_class": asset_class.upper(),
        "explanation": explanation,
        "risk_note": f"SL {sl_dist:.1f}% away. R:R = {rr}x."
        if sl
        else "No SL defined.",
        "regime": regime,
        "rr": rr,
        "_filter": filt,
        "mtf_aligned": mtf_aligned,
        "mtf_agreement_ratio": mtf_agreement_ratio,
        "mtf_recommendation": mtf_recommendation,
        "ml_score": pick.get("ml_score"),
        "ml_composite": _ml_comp,
        "ranking_method": _rank_method,
        "htf_bias": _htf_bias_val,
        "strat_fwd_wr": _strat_fwd_wr,
        "strat_fwd_trades": _strat_fwd_trades,
        "strat_fwd_pf": _strat_fwd_pf,
        # Synthetic data origin tracking (2026-04-06 audit)
        "_synthetic_origin": _is_synthetic,
        "data_source": "synthetic"
        if (
            _is_synthetic
            and int(
                _as_float(
                    pick.get("strat_fwd_n") or pick.get("forward_trades"), default=0
                )
            )
            < 30
        )
        else "real",
    }
    try:
        from alpha_engine.conviction_stack import compute_conviction_score, load_conviction_stack_config

        _ccfg = load_conviction_stack_config()
        if _ccfg.get("stamp_conviction_on_output", True):
            _part = {
                "elite_score": float(elite),
                "trust_tier": pick.get("trust_tier", ""),
            }
            _cs, _cb = compute_conviction_score(pick, _part)
            _out["conviction_score"] = _cs
            _out["conviction_breakdown"] = _cb
            _out["conviction_trade_eligible"] = _cs >= int(
                _ccfg.get("conviction_min_trade_pts", 40)
            )
    except Exception:
        pass
    return _out


_MEGA_WEIGHTS_CACHE: dict[str, float] | None = None


def _load_mega_strategy_weights() -> dict[str, float]:
    """MEGA backtest tier multipliers from config/mega_strategies_integration.json."""
    global _MEGA_WEIGHTS_CACHE
    if _MEGA_WEIGHTS_CACHE is not None:
        return _MEGA_WEIGHTS_CACHE
    cfgp = Path(__file__).resolve().parent.parent / "config" / "mega_strategies_integration.json"
    if not cfgp.is_file():
        _MEGA_WEIGHTS_CACHE = {}
        return _MEGA_WEIGHTS_CACHE
    try:
        cfg = json.loads(cfgp.read_text(encoding="utf-8"))
        raw = cfg.get("strategy_weights") or {}
        _MEGA_WEIGHTS_CACHE = {str(k): float(v) for k, v in raw.items()}
    except Exception:
        _MEGA_WEIGHTS_CACHE = {}
    return _MEGA_WEIGHTS_CACHE


def _apply_mega_scoring_weights(picks: list) -> None:
    """Boost confidence for MEGA forward-test picks using research tier weights."""
    mw = _load_mega_strategy_weights()
    if not mw:
        return
    for p in picks:
        if not isinstance(p, dict):
            continue
        st = str(p.get("strategy") or "")
        if st not in mw:
            continue
        src = str(p.get("source_system") or "").lower().strip()
        if src != "mega_strategies" and not p.get("_mega_strategy"):
            continue
        c = _as_float(p.get("confidence"), default=0.5)
        mult = float(mw[st])
        p["confidence"] = min(0.99, c * mult)
        p["mega_scoring_weight"] = mult


def run():
    now = datetime.now(timezone.utc)
    # Load picks from MULTIPLE sources to maximize coverage
    picks = []
    # Source 1: Alpha Engine active picks (strip raw copy feeds; vetted copy
    # picks are re-added below through copy_trader_bridge).
    picks_path = _DATA / "active_picks.json"
    if picks_path.exists():
        try:
            ap = json.loads(picks_path.read_text(encoding="utf-8"))
            if isinstance(ap, list):
                alpha_clean = [
                    p
                    for p in ap
                    if isinstance(p, dict) and not _is_unvetted_copy_pick(p)
                ]
                picks.extend(alpha_clean)
                log.info(
                    "Alpha active: kept %d/%d after copy-source hygiene",
                    len(alpha_clean),
                    len(ap),
                )
        except Exception:
            pass
    # Source 4: Gainer Momentum Interceptor (real-time top gainers)
    try:
        scan_gainers = _import_from_local_or_package(
            "alpha_engine.gainer_interceptor",
            "gainer_interceptor",
            "scan_gainers",
        )
        gainer_signals = scan_gainers()
        if gainer_signals:
            picks.extend(gainer_signals)
            log.info(
                "Gainer interceptor: added %d momentum signals", len(gainer_signals)
            )
    except Exception as e:
        log.warning("Gainer interceptor failed: %s", e)
    # Source 2: Vetted copy trader picks only.
    try:
        try:
            from alpha_engine.copy_trader_bridge import get_copy_trader_picks
        except ImportError:
            from copy_trader_bridge import get_copy_trader_picks
        vetted_cp = get_copy_trader_picks()
        if vetted_cp:
            picks.extend(vetted_cp)
            log.info("Copy trader bridge: added %d vetted picks", len(vetted_cp))
        else:
            log.info("Copy trader bridge: no vetted picks available")
    except Exception as e:
        log.warning("Copy trader bridge failed: %s", e)
    # Source 2b: Forex Copy Trader Intel picks (forex-specific strategies)
    fxct_path = (
        Path(__file__).parent.parent
        / "copy_trader_intel"
        / "data"
        / "forex_copytrader_picks.json"
    )
    if fxct_path.exists():
        try:
            fxcp = json.loads(fxct_path.read_text(encoding="utf-8"))
            if isinstance(fxcp, list):
                _fx_ct_count = 0
                for p in fxcp:
                    if isinstance(p, dict):
                        p["source_system"] = "forex_copy_trader"
                        p.setdefault("category", "forex")
                        p.setdefault("asset_class", "FOREX")
                        picks.append(p)
                        _fx_ct_count += 1
                if _fx_ct_count:
                    log.info("Forex copy trader: added %d forex picks", _fx_ct_count)
        except Exception:
            pass
    # Source 3: Dashboard payload active picks (aggregated from ALL systems)
    dp_path = (
        Path(__file__).parent.parent / "audit_trail" / "data" / "dashboard_payload.json"
    )
    if dp_path.exists():
        try:
            raw = dp_path.read_text(encoding="utf-8")
            if "<<<<<<" not in raw:
                dp = json.loads(raw)
                dp_picks = dp.get("picks", {}).get("active", [])
                for p in dp_picks:
                    if isinstance(p, dict):
                        picks.append(p)
        except Exception:
            pass
    # Source 2c: MEGA crypto forward runner (4h signals → mega_strategy_picks.json)
    mega_path = _DATA / "mega_strategy_picks.json"
    if mega_path.exists():
        try:
            mega_blob = json.loads(mega_path.read_text(encoding="utf-8"))
            mega_rows = mega_blob.get("picks")
            if isinstance(mega_rows, list):
                _mega_added = 0
                for p in mega_rows:
                    if not isinstance(p, dict):
                        continue
                    p.setdefault("source_system", "mega_strategies")
                    p.setdefault("category", "crypto")
                    p.setdefault("asset_class", "CRYPTO")
                    p.setdefault("_mega_strategy", True)
                    if not p.get("direction"):
                        _st = str(p.get("signal_type", "")).upper()
                        if _st in ("BUY", "LONG"):
                            p["direction"] = "LONG"
                        elif _st in ("SELL", "SHORT"):
                            p["direction"] = "SHORT"
                    picks.append(p)
                    _mega_added += 1
                if _mega_added:
                    log.info("MEGA forward runner: added %d picks", _mega_added)
        except Exception as _mega_err:
            log.warning("MEGA mega_strategy_picks.json load failed: %s", _mega_err)
    # Dedup by symbol+strategy+direction, preferring dashboard-enriched picks.
    merged = {}
    for p in picks:
        if not isinstance(p, dict):
            continue
        key = (
            p.get("symbol", ""),
            p.get("strategy", ""),
            str(p.get("direction", p.get("signal_type", ""))),
        )
        cur = merged.get(key)
        if cur is None or _pick_merge_rank(p) > _pick_merge_rank(cur):
            merged[key] = p
    picks = [p for p in merged.values() if not _is_unvetted_copy_pick(p)]
    _apply_mega_scoring_weights(picks)
    if not picks:
        log.error("No picks found from any source")
        return {}
    log.info(
        "Loaded %d active picks (alpha + vetted copy + forex_copytrader + dashboard)",
        len(picks),
    )

    # ── Enrich picks with strategy forward performance (TRACK column) ──
    strat_perf_path = _DATA / "strategy_performance.json"
    _strat_perf = {}
    if strat_perf_path.exists():
        try:
            _strat_perf = json.loads(strat_perf_path.read_text(encoding="utf-8"))
            log.info(
                "Loaded strategy_performance.json with %d strategies", len(_strat_perf)
            )
        except Exception:
            pass
    _strat_enriched = 0
    for p in picks:
        strat = p.get("strategy", "")
        if strat and strat in _strat_perf:
            sp = _strat_perf[strat]
            if p.get("strat_fwd_wr") is None and p.get("forward_wr") is None:
                wr = sp.get("win_rate")
                if wr is not None:
                    p["strat_fwd_wr"] = (
                        round(float(wr) * 100, 1)
                        if float(wr) <= 1
                        else round(float(wr), 1)
                    )
            if p.get("strat_fwd_trades") is None and p.get("forward_trades") is None:
                p["strat_fwd_trades"] = sp.get("closed_picks", 0)
            if p.get("strat_fwd_pf") is None and p.get("profit_factor") is None:
                pf_val = sp.get("profit_factor")
                if pf_val is not None:
                    p["strat_fwd_pf"] = round(float(pf_val), 2)
            _strat_enriched += 1
    if _strat_enriched:
        log.info(
            "Enriched %d picks with strategy performance (TRACK column)",
            _strat_enriched,
        )

    # ── Run HTF confirmation for crypto picks (HTF column) ──
    _htf_enriched = 0
    try:
        from alpha_engine.htf_confirmation import get_htf_confirmation as _get_htf

        _htf_import_ok = True
    except ImportError:
        try:
            from htf_confirmation import get_htf_confirmation as _get_htf

            _htf_import_ok = True
        except ImportError:
            _htf_import_ok = False
    if _htf_import_ok:
        _htf_symbols = set()
        for p in picks:
            sym = p.get("symbol", "")
            _extra = p.get("extra", {})
            if sym and "=" not in sym and not _extra.get("htf_bias"):
                _htf_symbols.add(sym)
        for sym in sorted(_htf_symbols):
            try:
                htf_result = _get_htf(sym)
                for p in picks:
                    if p.get("symbol") == sym:
                        p.setdefault("extra", {})["htf_bias"] = htf_result.get(
                            "htf_bias", "NEUTRAL"
                        )
                        _htf_enriched += 1
            except Exception:
                pass
        if _htf_enriched:
            log.info("Enriched %d picks with HTF bias (HTF column)", _htf_enriched)

    regime_path = _DATA / "hmm_regime_state.json"
    regime_data = (
        json.loads(regime_path.read_text(encoding="utf-8"))
        if regime_path.exists()
        else {}
    )
    agg_regime = regime_data.get("aggregate", {}).get("market_regime", "unknown")

    # ── Kill switch gate (2026-04-06 — wired from orphaned module) ──
    # Load kill switch status from disk (written by kill_switch.py cron).
    # If severity=critical → raise min_score floor to 80 (only high-conviction).
    # If severity=emergency → return empty output (halt all new entries).
    _kill_severity = "ok"
    try:
        try:
            from alpha_engine.kill_switch import load_kill_switch_status as _load_ks
        except ImportError:
            from kill_switch import load_kill_switch_status as _load_ks
        _ks = _load_ks()
        _kill_severity = _ks.get("severity", "ok")
        if _kill_severity == "emergency":
            log.warning("KILL SWITCH EMERGENCY — halting all new Smart Picks")
            return {}
        elif _kill_severity == "critical":
            log.warning("KILL SWITCH CRITICAL — raising min_score floor to 80")
    except Exception as _ks_err:
        log.debug("Kill switch load failed (non-fatal): %s", _ks_err)

    # ── HMM staleness check (2026-04-06) ──
    # If HMM regime state is >4h stale, warn but still use it.
    # If >24h stale, fall back to "unknown" (regime cannot be trusted).
    # Fix 2026-04-07: hmm_regime_state.json uses "last_update" at top level,
    # not inside "aggregate" (which may be empty in HMM direct output).
    _hmm_last_update = (
        regime_data.get("aggregate", {}).get("last_update")
        or regime_data.get("last_update")
        or ""
    )
    if _hmm_last_update:
        try:
            from datetime import datetime as _dt

            _hmm_ts = _dt.fromisoformat(_hmm_last_update.replace("Z", "+00:00"))
            _hmm_age_h = (datetime.now(timezone.utc) - _hmm_ts).total_seconds() / 3600
            if _hmm_age_h > 24:
                log.warning(
                    "HMM regime state is %.0fh stale — treating as UNKNOWN", _hmm_age_h
                )
                agg_regime = "unknown"
            elif _hmm_age_h > 4:
                log.info(
                    "HMM regime state is %.0fh stale (>4h — consider refreshing)",
                    _hmm_age_h,
                )
        except Exception:
            pass

    symbols = list({p.get("symbol", "") for p in picks if p.get("symbol")})
    log.info("Fetching live prices for %d symbols...", len(symbols))
    prices = fetch_live_prices(symbols)
    log.info("Got prices for %d/%d symbols", len(prices), len(symbols))

    # BTC price from bulk fetch, fallback to pick data
    btc_price = prices.get("BTCUSDT", prices.get("BTCUSD", 0))
    if not btc_price:
        # Fallback: find BTC price from any BTC pick's current_price
        for p in picks:
            if "BTC" in str(p.get("symbol", "")).upper():
                btc_price = float(p.get("current_price", 0) or 0)
                if btc_price > 0:
                    break

    # Real-time regime detection from BTC 1h candles
    _realtime_regime = agg_regime  # Default to HMM
    try:
        btc_klines = _http_json(
            f"{SPOT_URLS[0]}/api/v3/klines?symbol=BTCUSDT&interval=1h&limit=24"
        )
        if btc_klines and isinstance(btc_klines, list) and len(btc_klines) >= 12:
            closes = [float(k[4]) for k in btc_klines]
            # Simple regime: compare recent 4h vs prior 8h
            recent_avg = sum(closes[-4:]) / 4
            prior_avg = sum(closes[-12:-4]) / 8
            change_pct = (recent_avg - prior_avg) / prior_avg * 100

            if change_pct > 1.0:
                _realtime_regime = "bull"  # Rising > 1% in last 4h
            elif change_pct < -1.0:
                _realtime_regime = "bear"  # Falling > 1% in last 4h
            else:
                _realtime_regime = "neutral"  # Choppy / transitioning

            log.info(
                "Real-time regime: %s (BTC 4h vs 8h: %+.2f%%)",
                _realtime_regime,
                change_pct,
            )
    except Exception as e:
        log.warning("Real-time regime detection failed: %s", e)

    # Use real-time regime instead of stale HMM
    agg_regime = _realtime_regime

    # Fear & Greed Index — direct from API, not from stale pick data
    fear_greed = 0
    try:
        fg_data = _http_json("https://api.alternative.me/fng/?limit=1")
        if fg_data and isinstance(fg_data.get("data"), list) and fg_data["data"]:
            fear_greed = int(fg_data["data"][0]["value"])
    except Exception:
        fear_greed = 0
    log.info("BTC: $%.0f | Fear & Greed: %d", btc_price, fear_greed)

    # F&G Override: sentiment can confirm a strong regime, but it should not
    # bulldoze a neutral momentum read into full bear/bull mode by itself.
    # Otherwise Smart Picks collapses into one-sided lists (e.g. all SHORTs)
    # while live active-pick flow is still favoring the other direction.
    _fgi_override_reason = None
    if fear_greed > 0:
        regime_l = agg_regime.lower()
        if fear_greed < 15 and regime_l in ("bear", "bearish", "crash", "crisis"):
            _fgi_override_reason = f"FGI confirms bear regime ({fear_greed})"
        elif fear_greed > 85 and regime_l in ("bull", "bullish"):
            _fgi_override_reason = f"FGI confirms bull regime ({fear_greed})"
        elif fear_greed < 15 and regime_l in ("neutral", "choppy", "ranging"):
            _fgi_override_reason = (
                f"FGI extreme fear ({fear_greed}) noted, "
                f"but kept neutral momentum regime"
            )
        elif fear_greed > 85 and regime_l in ("neutral", "choppy", "ranging"):
            _fgi_override_reason = (
                f"FGI extreme greed ({fear_greed}) noted, "
                f"but kept neutral momentum regime"
            )
        if _fgi_override_reason:
            log.info(_fgi_override_reason)

    # Picks rejected ONLY by conviction_tier — eligible for emergency backfill
    # if the main scored pool is empty (regime shift / no active tier picks).
    _conviction_softfail: list = []

    scored, excluded = (
        [],
        {
            "wrong_direction": 0,
            "too_stale": 0,
            "no_price": 0,
            "near_tp": 0,
            "meme_long_bear": 0,
            "banned_system": 0,
            "non_crypto_probation": 0,
            "mtf_not_aligned": 0,
            "ensemble_not_aligned": 0,
            "hard_block_long_in_fear": 0,
            "hard_block_short_in_greed": 0,
            "low_validated_score": 0,
            "symbol_conflict": 0,
            "consensus_conflict": 0,
            "missing_source": 0,
            "min_trades": 0,
            "wr_momentum": 0,
        },
    )

    # ── Consensus-conflict gate (2026-04-04 claude-opus-scoring per loser forensics P0) ──
    # Build per-symbol direction consensus from the full pick set.
    # Hard-reject picks whose direction opposes strong majority consensus.
    # Example caught: AVAX-S shipped at score=0 against 10L/1S consensus,
    # DOGE-S shipped at score=10 against 7L/2S consensus.
    _consensus = {}
    for _p in picks:
        _sym = _p.get("symbol", "")
        _dir = str(_p.get("direction", "LONG")).upper()
        if not _sym or _dir not in ("LONG", "BUY", "SHORT", "SELL"):
            continue
        _long = _dir in ("LONG", "BUY")
        if _sym not in _consensus:
            _consensus[_sym] = {"long": 0, "short": 0}
        if _long:
            _consensus[_sym]["long"] += 1
        else:
            _consensus[_sym]["short"] += 1

    def _is_consensus_conflict(pick_sym: str, pick_dir: str) -> bool:
        """True if pick opposes strong directional consensus (delta > 0.25, 5+ picks)."""
        c = _consensus.get(pick_sym)
        if not c:
            return False
        total = c["long"] + c["short"]
        if total < 5:  # Need meaningful sample
            return False
        long_pct = c["long"] / total
        delta = abs(long_pct - 0.5) * 2  # 0 = 50/50, 1 = 100% one-side
        if delta < 0.5:  # conf_delta > 0.25 means long_pct > 0.75 or < 0.25
            return False
        majority_long = long_pct > 0.5
        pick_is_long = str(pick_dir).upper() in ("LONG", "BUY")
        # Conflict = pick direction opposes majority
        return majority_long != pick_is_long

    for p in picks:
        _st = p.get("status", "").upper()
        if _st not in ("OPEN", "ACTIVE", ""):
            continue  # Accept OPEN and ACTIVE
        # Skip banned systems (auto-kill list)
        strat = p.get("strategy", "").lower().strip()
        if strat in BANNED_SYSTEMS:
            excluded["banned_system"] += 1
            continue
        # Skip banned source systems (e.g. goldmine_unified: sports bet contamination)
        _p_source = str(p.get("source_system") or "").lower().strip()
        if _p_source in BANNED_SOURCE_SYSTEMS:
            excluded["banned_source"] = excluded.get("banned_source", 0) + 1
            continue
        sym = p.get("symbol", "")
        # Sports bet guard — symbols with spaces or " vs " are not tradeable instruments
        if " vs " in sym or (sym.strip() and " " in sym.strip()):
            excluded["sports_bet"] = excluded.get("sports_bet", 0) + 1
            continue
        # Symbol-level blocklist (closed-picks audit 2026-04-06)
        if sym.upper() in SYMBOL_BLOCKLIST:
            excluded["symbol_blocklist"] = excluded.get("symbol_blocklist", 0) + 1
            continue
        try:
            from alpha_engine.regime_direction_gate import long_danger_symbol_block

            _pd = str(p.get("direction", "LONG")).upper()
            if long_danger_symbol_block(sym, _pd):
                excluded["symbol_danger_long"] = excluded.get("symbol_danger_long", 0) + 1
                continue
        except Exception:
            pass
        # Consensus-conflict gate: hard-reject picks opposing strong majority
        _pick_dir = str(p.get("direction", "LONG")).upper()
        if _is_consensus_conflict(sym, _pick_dir):
            excluded["consensus_conflict"] += 1
            continue
        non_crypto = _is_non_crypto(p)
        # NON-CRYPTO: never use crypto exchange prices (Binance/CoinGecko/KuCoin return
        # garbage crypto-token prices for equity symbols like AAPL, WMT, GS etc.).
        # Use only what the scanner stored in the pick itself.
        if non_crypto:
            lp = (
                float(p.get("current_price", 0) or 0)
                or float(p.get("last_price", 0) or 0)
                or float(p.get("entry_price", 0) or 0)
            )
        else:
            # CRYPTO: use live Binance price, fall back to stored
            lp = prices.get(sym)
            if not lp:
                lp = float(p.get("current_price", 0) or 0) or float(
                    p.get("last_price", 0) or 0
                )
            if not lp:
                lp = float(p.get("entry_price", 0) or 0)
        if not lp:
            excluded["no_price"] += 1
            continue
        if not _has_source_provenance(p):
            excluded["missing_source"] += 1
            continue
        result = score_pick(p, lp, regime_data, now, fear_greed=fear_greed)
        if result is None:
            ts = _parse_ts(
                p.get("open_time") or p.get("timestamp") or p.get("entry_date", "")
            )
            try:
                if ts and ts.tzinfo is None:
                    from datetime import timezone as _tz2

                    ts = ts.replace(tzinfo=_tz2.utc)
                age = (now - ts).total_seconds() / 3600 if ts else 999
            except Exception:
                age = 999
            # Diagnose why score_pick returned None for better visibility
            sym_diag = p.get("symbol", "?")
            elite_diag = float(p.get("elite_score") or p.get("score") or 0)
            conf_diag = float(p.get("confidence") or 0)
            vol_diag = float(p.get("volume_ratio") or p.get("vol_ratio") or 0)
            tp_diag = float(p.get("take_profit") or 0)
            ep_diag = float(p.get("entry_price") or 0)
            if age > 48:
                excluded["too_stale"] = excluded.get("too_stale", 0) + 1
            elif vol_diag > MAX_VOLUME_RATIO:
                excluded["high_volume_fomo"] = excluded.get("high_volume_fomo", 0) + 1
            elif 0 < elite_diag < 20:
                excluded["low_elite_score"] = excluded.get("low_elite_score", 0) + 1
            elif conf_diag > 0 and conf_diag < 0.55:
                excluded["low_confidence"] = excluded.get("low_confidence", 0) + 1
            elif tp_diag and ep_diag and lp:
                # Likely TP remaining <10% or RR <0.8 or TP/SL already hit
                excluded["near_tp_or_rr"] = excluded.get("near_tp_or_rr", 0) + 1
            else:
                excluded["score_pick_other"] = excluded.get("score_pick_other", 0) + 1
            continue
        filt = result.pop("_filter", None)
        if filt:
            excluded[filt] = excluded.get(filt, 0) + 1
            # Soft-save conviction-tier rejects for emergency backfill only.
            # These failed conviction tier but passed all quality gates.
            if filt == "no_conviction_tier":
                _conviction_softfail.append(result)
            continue
        validated_score = result.get("validated_score")
        if (
            validated_score is not None and validated_score < 30
        ):  # Restored — trust_score r=+0.352, low scores = low quality
            excluded["low_validated_score"] += 1
            continue
        # Kill switch critical floor: only allow smart_score >= 80 when severity=critical
        if _kill_severity == "critical" and result.get("smart_score", 0) < 80:
            excluded["kill_switch_critical"] = (
                excluded.get("kill_switch_critical", 0) + 1
            )
            continue
        if non_crypto:
            block_reason = _non_crypto_policy_block_reason(p, result)
            if block_reason:
                excluded["non_crypto_probation"] += 1
                continue
            # Enforce asset-class TP/SL caps on every non-crypto pick
            _clamp_tp_sl(p)
            _clamp_tp_sl(result)
        else:
            # ── Crypto quality gates (2026-04-07 quant audit) ──────────────
            # Gate 1: smart_score >= 65 — scores below this are net losers on average.
            _crypto_smart_score = result.get("smart_score", 0) or 0
            if _crypto_smart_score < MIN_CRYPTO_SCORE:
                excluded["crypto_low_score"] = excluded.get("crypto_low_score", 0) + 1
                continue
            # Gate 2: PF >= 1.5 when strategy has >= 10 trades.
            # Auto-suspends any system with PF < 1.0 that has proven itself a loser.
            _crypto_pf = max(
                _as_float(p.get("strat_fwd_pf"), default=0.0),
                _as_float(p.get("profit_factor"), default=0.0),
                _as_float(p.get("bt_profit_factor"), default=0.0),
            )
            _crypto_trades = max(
                int(_as_float(p.get("strat_fwd_trades"), default=0)),
                int(_as_float(p.get("forward_trades"), default=0)),
                int(_as_float(p.get("history_trades"), default=0)),
            )
            if _crypto_pf > 0 and _crypto_trades >= MIN_CRYPTO_PF_TRADES:
                if _crypto_pf < MIN_CRYPTO_PF:
                    _gate = "crypto_low_pf" if _crypto_pf >= 1.0 else "crypto_pf_loser_suspended"
                    excluded[_gate] = excluded.get(_gate, 0) + 1
                    continue

        # Optional HF-grade gates (config/hf_quality_gates.json, default enabled=false)
        try:
            try:
                from alpha_engine.macro_overlay_score import attach_macro_overlay
            except ImportError:
                from macro_overlay_score import attach_macro_overlay
            attach_macro_overlay(result, p)
        except Exception:
            pass
        try:
            try:
                from alpha_engine.hf_quality_gate import hf_smart_pick_post_score_reason
                from alpha_engine.hf_quality_gate import (
                    suggested_kelly_notional_fraction,
                )
            except ImportError:
                from hf_quality_gate import hf_smart_pick_post_score_reason
                from hf_quality_gate import suggested_kelly_notional_fraction
            _hfr = hf_smart_pick_post_score_reason(result, p)
            if _hfr:
                excluded[_hfr] = excluded.get(_hfr, 0) + 1
                continue
            result["hf_kelly_fraction_suggested"] = round(
                suggested_kelly_notional_fraction(result), 4
            )
        except Exception:
            pass
        scored.append(result)

    # ── HEDGE FUND ENHANCEMENTS (2026-04-05) ────────────────────────────────
    # 1. MINIMUM TRADE COUNT THRESHOLD: Filter strategies with <15 closed trades
    # 2. WIN-RATE MOMENTUM FILTER: Pause strategies with <35% WR
    MIN_CLOSED_TRADES = 15
    WR_MOMENTUM_THRESHOLD = 0.35
    _filter_stats = {"min_trades": 0, "wr_momentum": 0}

    _trade_count_data = {}
    try:
        import json as _json_tc

        _tc_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "data",
            "strategy_trade_counts.json",
        )
        if os.path.exists(_tc_path):
            with open(_tc_path, "r", encoding="utf-8") as _tcf:
                _tc_doc = _json_tc.load(_tcf)
                _trade_count_data = _tc_doc.get("strategies", {})
    except Exception as _e:
        log.warning("Trade count data load failed: %s", _e)

    _wr_momentum_data = {}
    try:
        import json as _json_wr

        _wr_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "data",
            "strategy_performance.json",
        )
        if os.path.exists(_wr_path):
            with open(_wr_path, "r", encoding="utf-8") as _wrf:
                _wr_momentum_data = _json_wr.load(_wrf)
    except Exception as _e:
        log.warning("WR data load failed: %s", _e)

    def _meets_min_trades(pick):
        strat = (pick.get("strategy", "") or "").strip()
        if strat in PROVEN_WINNERS:
            return True
        for prefix in PROVEN_PREFIXES:
            if strat.startswith(prefix):
                return True
        if _is_vetted_copy_pick(pick):
            return True
        stats = _trade_count_data.get(strat, {})
        n = int(stats.get("n", 0))
        # 2026-04-05: If strategy has NO entry in trade_counts file, treat as neutral
        # (not filtered out). Only filter if we HAVE data showing insufficient trades.
        # Without this, new/unscanned strategies (goldmine_stocks, kimi_riseoftheclaw,
        # claude_gainer_st, dna_winner_picks etc.) were all being stripped, dropping
        # active picks from 90 to 30.
        if not stats:
            return True
        return n >= MIN_CLOSED_TRADES

    def _passes_wr_momentum(pick):
        strat = (pick.get("strategy", "") or "").strip()
        if strat in PROVEN_WINNERS:
            return True
        for prefix in PROVEN_PREFIXES:
            if strat.startswith(prefix):
                return True
        if _is_vetted_copy_pick(pick):
            return True
        sp = _wr_momentum_data.get(strat, {})
        wr = sp.get("win_rate") or pick.get("strat_fwd_wr") or pick.get("forward_wr")
        if wr is None:
            return True
        if float(wr) > 1.0:
            wr = float(wr) / 100.0
        return float(wr) >= WR_MOMENTUM_THRESHOLD

    filtered_scored = []
    for pick in scored:
        if not _meets_min_trades(pick):
            _filter_stats["min_trades"] += 1
            continue
        if not _passes_wr_momentum(pick):
            _filter_stats["wr_momentum"] += 1
            continue
        filtered_scored.append(pick)

    log.info(
        "Hedge fund filters: min_trades=%d, wr_momentum=%d (from %d scored)",
        _filter_stats["min_trades"],
        _filter_stats["wr_momentum"],
        len(scored),
    )

    excluded["min_trades"] = _filter_stats["min_trades"]
    excluded["wr_momentum"] = _filter_stats["wr_momentum"]
    scored = filtered_scored

    # ── BAYESIAN SHRINKAGE on ml_composite for sort ordering ──
    # 2026-04-05 claude-bus-setup (bus task 4 P1): low-n strategies produce
    # noisy ml_composite values that dominate ranking spuriously. Shrink toward
    # population mean based on trade count. Strategies with <30 historical
    # trades get proportionally shrunk; 30+ trades use raw ml_composite.
    # Formula: shrunk = (n * raw + prior_strength * pop_mean) / (n + prior_strength)
    # This ONLY affects sort ranking — stored ml_composite on each pick is
    # unchanged so UI/dashboard still sees raw values.
    _strategy_stats = {}
    _pop_mean_pnl = 0.0
    _prior_strength = 30
    try:
        import json as _json

        _stats_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "data",
            "strategy_trade_counts.json",
        )
        if os.path.exists(_stats_path):
            with open(_stats_path, "r", encoding="utf-8") as _sf:
                _stats_doc = _json.load(_sf)
                _strategy_stats = _stats_doc.get("strategies", {})
                _pop_mean_pnl = float(_stats_doc.get("population_mean_pnl_pct", 0.0))
                _prior_strength = int(_stats_doc.get("prior_strength_trades", 30))
    except Exception as _e:
        log.warning("Strategy stats load failed (non-fatal): %s", _e)

    def _shrunk_ml_composite(pick: dict) -> float:
        raw = float(pick.get("ml_composite", 0) or 0)
        strat = (pick.get("strategy", "") or "").strip()
        if not strat or not _strategy_stats:
            return raw  # no shrinkage if no stats
        stats = _strategy_stats.get(strat)
        if not stats:
            # Unknown strategy: apply full shrinkage (treat as n=0 → pure prior).
            # This penalizes brand-new strategies until they accrue evidence.
            return _pop_mean_pnl * 0.01  # scale to ml_composite range (0-1)
        n = int(stats.get("n", 0))
        if n >= _prior_strength:
            return raw  # enough evidence, trust raw
        # Scale the raw ml_composite by shrinkage factor toward 0 (neutral).
        # Picks with low-n strategy × high raw ml_composite get demoted.
        shrink_factor = n / (n + _prior_strength)  # 0 < sf < 1 for n<30
        return raw * shrink_factor

    # ── CROSS-PORTFOLIO CONCENTRATION PENALTY (2026-04-05 claude-bus-setup, task 6) ──
    # Per approved threshold B: max 2 portfolios holding same symbol-direction.
    # Builds a fleet-state symbol count from known paper-portfolio JSON files,
    # then soft-demotes ml_composite for picks whose symbol already appears in
    # MAX_PORTFOLIOS_PER_SYMBOL+ portfolios (observed: BTC/ADA/LINK in 5/6 TV
    # accounts violates threshold B).
    #
    # NOTE: This is a PARTIAL fleet view — does NOT include live TV paper
    # account positions (SCALPER/TESTER/TRUSTOURSCORE/BROKIE/zerounderscore/
    # THEWINNERS) which require TV MCP polling. Known limitation, filed as
    # follow-up task. Soft demotion (-0.15 multiplier) avoids over-penalizing
    # from incomplete data; escalate to hard-block once TV snapshot cron lands.
    MAX_PORTFOLIOS_PER_SYMBOL = 2
    _fleet_symbol_count: dict = {}
    _fleet_sources = [
        "KIMI_RISEOFTHECLAW/data/paper_portfolio.json",
        "riseoftheclaw/data/paper_portfolio.json",
        "alpha_engine/data/paper_portfolio_cbc.json",
        "alpha_engine/data/paper_portfolio_v2.json",
        "alpha_engine/data/joint_paper_portfolio_picks_2026-04-04.json",
        "alpha_engine/data/joint_paper_portfolio_c_gate_picks_2026-04-04.json",
    ]
    try:
        import json as _json_fleet

        _repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for _src in _fleet_sources:
            _path = os.path.join(_repo_root, _src)
            if not os.path.exists(_path):
                continue
            try:
                with open(_path, "r", encoding="utf-8") as _f:
                    _pdoc = _json_fleet.load(_f)
            except Exception:
                continue
            _pos_list = []
            if isinstance(_pdoc, dict):
                for _k in ("positions", "open_positions", "active", "picks"):
                    if _k in _pdoc and isinstance(_pdoc[_k], list):
                        _pos_list = _pdoc[_k]
                        break
            elif isinstance(_pdoc, list):
                _pos_list = _pdoc
            _seen_this_src = set()
            for _p in _pos_list:
                if not isinstance(_p, dict):
                    continue
                _s = (_p.get("symbol") or _p.get("ticker") or "").upper()
                _s = _s.replace("-USD", "USDT").replace("-USDT", "USDT")
                if _s and _s not in _seen_this_src:
                    _seen_this_src.add(_s)
                    _fleet_symbol_count[_s] = _fleet_symbol_count.get(_s, 0) + 1
        _flagged = {
            s: c
            for s, c in _fleet_symbol_count.items()
            if c >= MAX_PORTFOLIOS_PER_SYMBOL
        }
        if _flagged:
            log.info(
                "Cross-portfolio concentration flags (>=%d portfolios): %s",
                MAX_PORTFOLIOS_PER_SYMBOL,
                _flagged,
            )
    except Exception as _e:
        log.warning("Fleet-state loader failed (non-fatal): %s", _e)

    # ── RISK POLICY ENFORCEMENT (2026-04-05 Hardening) ──────────────────────
    # Load unified risk policy and enforce symbol concentration caps.
    _risk_policy = load_risk_policy()
    # Institutional cap: max 5% per symbol by default, or from policy.
    _symbol_cap_pct = _risk_policy.get("crypto", {}).get("max_equity_pct_per_symbol", 5)
    _max_ports = _risk_policy.get("crypto", {}).get(
        "max_portfolios_same_symbol_direction", 2
    )

    # Note: Hard-blocking symbol concentration requires tracking allocated weight.
    # For now, we flag and soft-demote or filter if already at cap in fleet.
    _risk_filtered = []
    for p in scored:
        _s = p.get("symbol", "").upper()
        # If symbol already in 3+ portfolios (as per fleet count), or exceeds local cap logic
        if _fleet_symbol_count.get(_s, 0) >= _risk_policy.get(
            "max_portfolios_per_symbol", 3
        ):
            excluded["symbol_concentration"] = (
                excluded.get("symbol_concentration", 0) + 1
            )
            continue
        _risk_filtered.append(p)
    scored = _risk_filtered

    def _shrunk_ml_composite_v2(pick: dict) -> float:
        """Wraps _shrunk_ml_composite with cross-portfolio demotion."""
        base = _shrunk_ml_composite(pick)
        _sym = (
            (pick.get("symbol") or "")
            .upper()
            .replace("-USD", "USDT")
            .replace("-USDT", "USDT")
        )
        _ct = _fleet_symbol_count.get(_sym, 0)
        if _ct >= MAX_PORTFOLIOS_PER_SYMBOL:
            # Soft demotion — each extra portfolio beyond threshold costs 15%
            demote = max(0.4, 1.0 - 0.15 * (_ct - MAX_PORTFOLIOS_PER_SYMBOL + 1))
            return base * demote
        return base

    # Primary rank by (shrunk + fleet-demoted) ml_composite, then smart_score,
    # then validated_score, then freshness.
    scored.sort(
        key=lambda x: (
            _shrunk_ml_composite_v2(x),
            x["smart_score"],
            x.get("validated_score") or 0,
            -x.get("age_hours", 999),
        ),
        reverse=True,
    )

    # Keep only the strongest pick per symbol so Smart Picks never publishes
    # conflicting long/short views or near-duplicate symbol spam.
    deduped_scored = []
    kept_symbols = set()
    for pick in scored:
        sym = pick.get("symbol", "")
        if not sym:
            continue
        if sym in kept_symbols:
            excluded["symbol_conflict"] += 1
            continue
        kept_symbols.add(sym)
        # Tag cross-portfolio concentration for downstream visibility
        _sym_norm = sym.upper().replace("-USD", "USDT").replace("-USDT", "USDT")
        _fleet_ct = _fleet_symbol_count.get(_sym_norm, 0)
        if _fleet_ct >= MAX_PORTFOLIOS_PER_SYMBOL:
            pick["cross_portfolio_count"] = _fleet_ct
            pick["cross_portfolio_warning"] = True
        deduped_scored.append(pick)
    scored = deduped_scored

    # ── Non-crypto quarantine: separate pools ────────────────────────
    # Crypto picks fill the main portfolio first.  Non-crypto picks get
    # a separate capped allocation (MAX_NON_CRYPTO_PICKS) so they can
    # never displace profitable crypto positions on the leaderboard.
    crypto_scored = [
        p for p in scored if str(p.get("asset_class", "")).upper() == "CRYPTO"
    ]
    non_crypto_scored = [
        p for p in scored if str(p.get("asset_class", "")).upper() != "CRYPTO"
    ]
    for p in non_crypto_scored:
        p["quarantine"] = "non_crypto_pool"
    log.info(
        "Quarantine split: %d crypto, %d non-crypto (cap %d)",
        len(crypto_scored),
        len(non_crypto_scored),
        MAX_NON_CRYPTO_PICKS,
    )

    # --- Categorize into 3 tiers ---
    # Non-crypto picks get category-based tier defaults:
    #   forex -> SCALP (1-4h holds, TP <1%)
    #   equity/commodity -> SWING (4-48h, TP 1-5%)
    #   macro/bond -> POSITION (2-7d)
    def _assign_tier(pick):
        tf = (pick.get("timeframe") or "SWING").upper()
        age = pick.get("age_hours", 0)
        cat = str(pick.get("strategy", "")).lower()
        asset_class = str(pick.get("asset_class", "")).lower()
        if asset_class == "forex":
            pick["tier"] = "SCALP"
            return "SCALP"
        elif asset_class == "bond" or tf == "POSITION" or "macro" in cat:
            pick["tier"] = "POSITION"
            return "POSITION"
        elif asset_class in ("equity", "etf", "futures"):
            pick["tier"] = "SWING"
            return "SWING"
        elif tf == "SCALP" or age < 2:
            pick["tier"] = "SCALP"
            return "SCALP"
        elif tf == "POSITION" or (age > 24 and pick["smart_score"] >= 60):
            pick["tier"] = "POSITION"
            return "POSITION"
        else:
            pick["tier"] = "SWING"
            return "SWING"

    # Tier buckets: crypto fills first, non-crypto added from capped pool
    crypto_tiers = {"SCALP": [], "SWING": [], "POSITION": []}
    nc_tiers = {"SCALP": [], "SWING": [], "POSITION": []}
    for pick in crypto_scored:
        tier = _assign_tier(pick)
        crypto_tiers[tier].append(pick)
    for pick in non_crypto_scored:
        tier = _assign_tier(pick)
        nc_tiers[tier].append(pick)

    # Tier limits: 3+3+2 = 8 max crypto picks (quality over quantity).
    # 30 mediocre picks → 8 high-conviction picks (Renaissance model).
    tier_limits = {"SCALP": 3, "SWING": 3, "POSITION": 2}
    scalp_picks = crypto_tiers["SCALP"]
    swing_picks = crypto_tiers["SWING"]
    position_picks = crypto_tiers["POSITION"]

    # Fill each tier with crypto first (sorted by ml_composite, smart_score tiebreaker)
    top_scalp = sorted(
        scalp_picks, key=lambda x: (-x.get("ml_composite", 0), -x["smart_score"])
    )[: tier_limits["SCALP"]]
    top_swing = sorted(
        swing_picks, key=lambda x: (-x.get("ml_composite", 0), -x["smart_score"])
    )[: tier_limits["SWING"]]
    top_position = sorted(
        position_picks, key=lambda x: (-x.get("ml_composite", 0), -x["smart_score"])
    )[: tier_limits["POSITION"]]

    # Add best non-crypto picks up to MAX_NON_CRYPTO_PICKS, filling
    # remaining slots in each tier without displacing crypto.
    nc_budget = MAX_NON_CRYPTO_PICKS
    for tier_key, tier_top, tier_all_nc in [
        ("SCALP", top_scalp, nc_tiers["SCALP"]),
        ("SWING", top_swing, nc_tiers["SWING"]),
        ("POSITION", top_position, nc_tiers["POSITION"]),
    ]:
        if nc_budget <= 0:
            break
        limit = tier_limits[tier_key]
        slots_left = limit - len(tier_top)
        if slots_left <= 0:
            continue
        nc_to_add = sorted(
            tier_all_nc, key=lambda x: (-x.get("ml_composite", 0), -x["smart_score"])
        )[: min(slots_left, nc_budget)]
        tier_top.extend(nc_to_add)
        nc_budget -= len(nc_to_add)
        if nc_to_add:
            log.info(
                "Non-crypto quarantine: added %d %s picks (%s)",
                len(nc_to_add),
                tier_key,
                ", ".join(p["symbol"] for p in nc_to_add),
            )

    top = top_scalp + top_swing + top_position

    # ── SAFETY NET: Always output 5-8 picks ───────────────────────────
    # If tier-based selection yields fewer than 5 picks, fill from the
    # full scored pool (best by ml_composite) regardless of tier assignment.
    # Upper cap is 8: quality over quantity (30 picks → 8 high-conviction).
    MIN_SMART_PICKS = 5
    MAX_SMART_PICKS = 8
    if len(top) < MIN_SMART_PICKS and len(scored) > len(top):
        top_symbols = {p["symbol"] for p in top}
        backfill_candidates = [p for p in scored if p["symbol"] not in top_symbols]
        backfill_candidates.sort(
            key=lambda x: (x.get("ml_composite", 0), x["smart_score"]), reverse=True
        )
        needed = MIN_SMART_PICKS - len(top)
        backfill = backfill_candidates[:needed]
        for p in backfill:
            p["tier"] = p.get("tier", "SWING")
            p["_backfill"] = True
        top.extend(backfill)
        log.info(
            "Safety net: backfilled %d picks to reach minimum %d (total now %d)",
            len(backfill),
            MIN_SMART_PICKS,
            len(top),
        )

    # CONVICTION SOFTFAIL SAFETY NET: If scored pool was empty (regime shift or
    # no active tier-S/A/B picks), draw from picks that passed quality gates but
    # failed only the conviction tier classification. Prevents empty smart_picks.json.
    if len(top) < MIN_SMART_PICKS and _conviction_softfail:
        top_symbols = {p["symbol"] for p in top}
        sf_candidates = [
            p for p in _conviction_softfail if p["symbol"] not in top_symbols
        ]
        sf_candidates.sort(
            key=lambda x: (x.get("ml_composite", 0), x["smart_score"]), reverse=True
        )
        needed = MIN_SMART_PICKS - len(top)
        sf_picks = sf_candidates[:needed]
        for p in sf_picks:
            p["tier"] = p.get("tier", "SWING")
            p["_backfill"] = True
            p["_conviction_unclassified"] = True  # flagged for dashboard transparency
        top.extend(sf_picks)
        log.info(
            "Conviction softfail safety net: added %d picks (no tier S/A/B available)",
            len(sf_picks),
        )

    # Hard cap at MAX_SMART_PICKS (quality over quantity: 8 max)
    if len(top) > MAX_SMART_PICKS:
        top = sorted(
            top, key=lambda x: (-x.get("ml_composite", 0), -x["smart_score"])
        )[:MAX_SMART_PICKS]
        log.info("Hard cap: trimmed to %d picks (MAX_SMART_PICKS=%d)", len(top), MAX_SMART_PICKS)

    log.info(
        "Tiers: %d SCALP, %d SWING, %d POSITION (showing %d/%d/%d)",
        len(crypto_tiers["SCALP"]) + len(nc_tiers["SCALP"]),
        len(crypto_tiers["SWING"]) + len(nc_tiers["SWING"]),
        len(crypto_tiers["POSITION"]) + len(nc_tiers["POSITION"]),
        len(top_scalp),
        len(top_swing),
        len(top_position),
    )

    nc_in_portfolio = sum(1 for p in top if p.get("quarantine") == "non_crypto_pool")
    output = {
        "generated_at": now.isoformat(),
        "regime": agg_regime.upper(),
        "fear_greed": fear_greed,
        "btc_price": btc_price,
        "method": "Direction + Quality + Freshness + Upside + Momentum (3-tier, crypto-first)",
        "total_scored": len(scored),
        "crypto_scored": len(crypto_scored),
        "non_crypto_scored": len(non_crypto_scored),
        "non_crypto_in_portfolio": nc_in_portfolio,
        "max_non_crypto_picks": MAX_NON_CRYPTO_PICKS,
        "scalp_picks": top_scalp,
        "swing_picks": top_swing,
        "position_picks": top_position,
        "picks": top,
        "excluded_reasons": excluded,
    }
    out_path = _DATA / "smart_picks.json"
    out_path.write_text(json.dumps(output, indent=2), encoding="utf-8")
    log.info("Saved %d smart picks to %s", len(top), out_path)
    try:
        try:
            from alpha_engine.pick_audit_logger import append_smart_picks_run
            from alpha_engine.hf_quality_gate import load_hf_quality_gates
        except ImportError:
            from pick_audit_logger import append_smart_picks_run
            from hf_quality_gate import load_hf_quality_gates
        _hg = load_hf_quality_gates()
        append_smart_picks_run(
            {
                "picks_out": len(top),
                "total_scored": output.get("total_scored"),
                "excluded_reasons": output.get("excluded_reasons"),
                "hf_quality_gates_enabled": bool(_hg.get("enabled")),
            }
        )
    except Exception:
        pass
    return output


if __name__ == "__main__":
    result = run()
    if not result:
        print("No smart picks generated.")
        sys.exit(1)
    print(f"\n{'=' * 60}")
    print(
        f"SMART PICKS | Regime: {result['regime']} | F&G: {result['fear_greed']} | BTC: ${result['btc_price']:,.0f}"
    )
    print(f"{'=' * 60}")
    for tier_key, tier_label in [
        ("scalp_picks", "SCALP"),
        ("swing_picks", "SWING"),
        ("position_picks", "POSITION"),
    ]:
        tier_list = result.get(tier_key, [])
        if not tier_list:
            continue
        print(f"\n--- {tier_label} ({len(tier_list)}) ---")
        for i, p in enumerate(tier_list, 1):
            print(
                f"  #{i}  {p['symbol']} {p['direction']}  --  Score {p['smart_score']}/100"
            )
            print(
                f"       Entry: {p['entry']:.4g}  Live: {p['live']:.4g}  TP: {p['tp']:.4g}  SL: {p['sl']:.4g}"
            )
            print(
                f"       PnL: {p['pnl_pct']:+.2f}% | TP left: {p['tp_remaining_pct']:.0f}% | Age: {p['age_hours']:.1f}h | {p['risk_note']}"
            )
            print(f"       {p['explanation']}")
    print(f"\nExcluded: {result['excluded_reasons']}")
    print(
        f"Total scored: {result['total_scored']} | Showing {len(result['picks'])} across 3 tiers"
    )
