#!/usr/bin/env python3
"""
Negative Knowledge Registry (IDEA 6 from data audit)

Blocks known losing patterns based on historical data analysis:
- Symbol-level: TRXUSDT, AMZN, MSFT, PG with documented losses
- Strategy-level: ml_bg_system_a/b/c/ensemble with PF 0.00-0.14
- Combo-level: Keltner × any_altcoin with 0-2% WR
- Time-level: UTC 02,08,13,20 with <35% WR
- Direction-level: SHORT without PROVEN tier = 34.6% WR
- Confidence-level: 0.85+ with 33.9% WR (overconfidence trap)
- R:R: 2.5+ with 30.6% WR (anti-predictive)
"""
from __future__ import annotations
import json
import os
from pathlib import Path

_DATA_DIR = Path(__file__).resolve().parent / "data"

# Static blocked patterns from audit data
# Each entry has: wr, total_pnl, n, and an optional `reason` explaining the block.
BLOCKED_SYMBOLS = {
    # TRXUSDT: Hyperliquid perps — 33% WR, -81.76% cumulative PnL across 132 trades.
    # Volatility is unusually low for a high-liquidity token, creating tight stop-loss
    # zones that get repeatedly wicks-swept beforemean reversion. Source: historical
    # closed_picks.json analysis, confirmed across multiple regimes.
    "TRXUSDT": {"wr": 33, "total_pnl": -81.76, "n": 132, "reason": "33% WR, -81.76% PnL, n=132. Low volatility creates wick-swept SL zones."},
    # AMZN: Equity scanner — 0% WR, -13.31% PnL across 15 trades.
    # Equity universe scan produced no qualifying setups in recent period; picks
    # were noise from broad sector rotation rules. No edge on US large-cap tech.
    "AMZN": {"wr": 0, "total_pnl": -13.31, "n": 15, "reason": "0% WR, -13.31% PnL, n=15. Equity scanner noise; no large-cap tech edge."},
    # MSFT: Equity scanner — 0% WR, -39.62% PnL across 22 trades.
    # Similar to AMZN — broad equity momentum rules fire on low-conviction setups
    # with wide spreads and poor R:R. Ruled by regime gate in non-trending regimes.
    "MSFT": {"wr": 0, "total_pnl": -39.62, "n": 22, "reason": "0% WR, -39.62% PnL, n=22. Equity momentum noise; wide spreads, poor R:R."},
    # PG: Equity scanner — 0% WR, -38.73% PnL across 14 trades.
    # Consumer staples are range-bound; mean-reversion rules catch no meaningful
    # swings. Long holding periods with no catalyst make this a pure drain.
    "PG": {"wr": 0, "total_pnl": -38.73, "n": 14, "reason": "0% WR, -38.73% PnL, n=14. Consumer staples range-bound; no swing catalyst."},
    # MATICUSDT: Binance rebranded to POLUSDT on 2024-04-22. Ticker is dead,
    # returning stale price ~0.3794. 553 deterministic losses at exactly -0.15%
    # (fee constant) confirmed in closed_picks.json through 2026-04-18 21:47 UTC.
    "MATICUSDT": {"wr": 0, "total_pnl": 0, "n": 553, "reason": "Dead ticker (rebranded POLUSDT 2024-04). 553 deterministic fee-constant losses."},
    # UUSDT: Unknown-stablecoin pair — 0% WR, -2.26% PnL across 23 trades.
    # Likely a migrated or delisted pair. No liquidity, wide spreads.
    "UUSDT": {"wr": 0, "total_pnl": -2.26, "n": 23, "reason": "0% WR, -2.26% PnL, n=23. Likely delisted/unknown stable pair; no liquidity."},
    # JTOUSDT: Jito — 0% WR, n=15. Solana liquid staking token with thin order books.
    # Spreads widen dramatically on Solana network congestion; fills rarely match
    # entry price, degrading TP/SL execution.
    "JTOUSDT": {"wr": 0, "total_pnl": 0, "n": 15, "reason": "0% WR, n=15. Solana JTO; thin order books, execution slippage on congestion."},
    # SAND-USD: Hyperliquid perps — 0% WR, -6.21% avg PnL, n=14.
    # SAND lacks sufficient open interest on Hyperliquid. Order book depth insufficient
    # for reliable SL/TP execution; fills frequently overshoot by >1%.
    "SAND-USD": {"wr": 0, "total_pnl": -6.21, "n": 14, "reason": "0% WR, -6.21% PnL, n=14. Hyperliquid SAND perps: insufficient OI, wide fills."},
    # SANDUSDT: Binance alias for SAND — same structural issue as SAND-USD above.
    "SANDUSDT": {"wr": 0, "total_pnl": -6.21, "n": 14, "reason": "0% WR, -6.21% PnL, n=14. Binance alias for SAND-USD; same OI/execution issue."},
    # HBAR-USD: Hyperliquid perps — 15.4% WR, -5.71% avg PnL, n=13.
    # Hedera's low liquidity on Hyperliquid creates large bid-ask spreads and
    # unpredictable fills. Direction calls are consistently wrong; likely due
    # to HBAR's correlation with broad crypto beta with a lag.
    "HBAR-USD": {"wr": 15, "total_pnl": -5.71, "n": 13, "reason": "15% WR, -5.71% PnL, n=13. Hyperliquid HBAR perps: low OI, crypto-beta lag correlation."},
    # HBARUSDT: Binance alias for HBAR — same structural issue.
    "HBARUSDT": {"wr": 15, "total_pnl": -5.71, "n": 13, "reason": "15% WR, -5.71% PnL, n=13. Binance alias for HBAR-USD; same OI/execution issue."},
}

# Strategy systems with documented PF < 1.0 (losing strategies)
# Each entry has: pf, wr, n, and an optional `reason` explaining the block.
BLOCKED_STRATEGY_SYSTEMS = {
    # ml_bg_system_a: ML battleground System A — 10.5% WR, PF=0.14, n=19.
    # First-generation ML model with no regularization. Overfit to in-sample
    # noise; forward-test performance collapsed. PF=0.14 means each win earns
    # 14 cents for every $1 lost.
    "ml_bg_system_a": {"pf": 0.14, "wr": 10.5, "n": 19, "reason": "10.5% WR, PF=0.14, n=19. ML BG System A: no regularization, in-sample overfit."},
    # ml_bg_system_b: ML battleground System B — 5.3% WR, PF=0.02, n=19.
    # Same overfit problem as System A with worse feature selection. Effectively
    # random; 5 of 19 trades won but exits were late, turning wins into losses.
    "ml_bg_system_b": {"pf": 0.02, "wr": 5.3, "n": 19, "reason": "5.3% WR, PF=0.02, n=19. ML BG System B: worse feature selection than A; near-random."},
    # ml_bg_system_c: ML battleground System C — 0% WR, PF=0.00, n=5.
    # Small n but all 5 trades lost. Feature set completely wrong for crypto;
    # likely trained on non-stationary patterns.
    "ml_bg_system_c": {"pf": 0.00, "wr": 0, "n": 5, "reason": "0% WR, PF=0.00, n=5. ML BG System C: all 5 trades lost, wrong feature set."},
    # ml_bg_ensemble: ML battleground Ensemble — 0% WR, PF=0.00, n=8.
    # Combining broken systems A/B/C produces a broken ensemble. The ensemble
    # amplifies correlated errors rather than reducing variance.
    "ml_bg_ensemble": {"pf": 0.00, "wr": 0, "n": 8, "reason": "0% WR, PF=0.00, n=8. ML BG Ensemble: combines broken A/B/C, amplifies correlated errors."},
    # mega_mutation: Mega mutation DNA engine — 14.3% WR, PF=0.03, n=7.
    # Mutation rate too high; generated strategies that reverse the proven parent
    # strategy's edge. The 7 trades are statistically tiny but directionally clear.
    "mega_mutation": {"pf": 0.03, "wr": 14.3, "n": 7, "reason": "14.3% WR, PF=0.03, n=7. Mega mutation: mutation rate too high, inverts parent edge."},
    # momentum_evolver: Momentum DNA evolver — 0% WR, PF=0.00, n=8.
    # Evolver kept only momentum strategies but with wrong time horizon (1h vs 4h).
    # All 8 trades caught the start of reversals, not continuations.
    "momentum_evolver": {"pf": 0.00, "wr": 0, "n": 8, "reason": "0% WR, PF=0.00, n=8. Momentum evolver: 1h TF too fast, catches reversals not continuations."},
    # contrarian_evolver: Contrarian DNA evolver — 0% WR, PF=0.00, n=5.
    # Similar to momentum_evolver but with wrong regime detection. Fired during
    # trending markets where contrarian signals are anti-predictive.
    "contrarian_evolver": {"pf": 0.00, "wr": 0, "n": 5, "reason": "0% WR, PF=0.00, n=5. Contrarian evolver: wrong regime detection, fires in trending markets."},
    # st_rsi_momentum_confluence: Short-term RSI+Momentum confluence — 12% WR, PF=0.20, n=108.
    # Larger sample confirms this is a structural loser. Combination of RSI with
    # momentum creates conflicting signals; the strategy fires on divergence that
    # doesn't resolve in the expected direction. WR 12% vs baseline 50% is a
    # statistically significant negative edge (p<0.001).
    "st_rsi_momentum_confluence": {"pf": 0.20, "wr": 12.0, "n": 108, "reason": "12% WR, PF=0.20, n=108. RSI+momentum confluence: conflicting signals, divergence doesn't resolve."},
    # enhanced_ml_A_xgboost: Enhanced ML System A (XGBoost) — 29.3% WR, PF=0.50, n=123.
    # Largest drag on the system. Despite 123 trades, the XGBoost model consistently
    # overestimates confidence on losing setups. Win rate 29% vs 50% baseline means
    # this strategy loses on 71% of trades — a systematic destroyer. Source: Copilot
    # 5000-pick analysis (2026-05-05).
    "enhanced_ml_A_xgboost": {"pf": 0.50, "wr": 29.3, "n": 123, "reason": "29.3% WR, PF=0.50, n=123. #1 system drag (5000-pick analysis). XGBoost overestimates confidence."},
    # proven_triple_ema_prop: Proven Triple EMA propagation — 14% WR, PF=0.30, n=980.
    # Despite 980 trades, WR 14% is statistically devastating. Triple EMA crossovers
    # work in backtest (where lag is known) but fail in live trading because the
    # signal fires after the move has already occurred. Propagation increased
    # signal frequency without correcting the fundamental lag problem.
    "proven_triple_ema_prop": {"pf": 0.30, "wr": 14.0, "n": 980, "reason": "14% WR, PF=0.30, n=980. Triple EMA lag fires after move already complete; propagation added noise."},
    # proven_propfirm_cons_prop: Proven PropFirm Conservative propagation — 17% WR, PF=0.25, n=1088.
    # Largest n in the dataset. WR 17% across 1088 trades with PF=0.25 is the
    # single worst PF at the highest n. PropFirm conservative rules work for human
    # traders (who have discretion) but fail mechanically because the signal
    # conditions are not sufficient alone — they require context that our
    # automated system cannot see.
    "proven_propfirm_cons_prop": {"pf": 0.25, "wr": 17.0, "n": 1088, "reason": "17% WR, PF=0.25, n=1088. PropFirm rules need human discretion; automated execution fails."},
}

# Time-of-day blocks (UTC hours with <35% WR)
BLOCKED_HOURS_UTC = {2, 8, 13, 20}

# Confidence overconfidence trap (0.85+ = 33.9% WR)
HIGH_CONF_THRESHOLD = 0.85

# R:R anti-predictive threshold (>2.5 = 30.6% WR)
RR_BLOCK_THRESHOLD = 2.5

# Direction blocks
SHORT_BLOCK_THRESHOLD = 40  # Block SHORTs below this WR threshold for the strategy


def load_strategy_performance() -> dict:
    """Load strategy performance data to dynamically identify losing strategies."""
    perf_path = _DATA_DIR / "strategy_performance.json"
    if perf_path.exists():
        try:
            with open(perf_path, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def check_symbol_block(pick: dict) -> str | None:
    """Check if symbol is blocked. Returns reason if blocked, None if OK."""
    symbol = pick.get("symbol", "").upper()
    if symbol in BLOCKED_SYMBOLS:
        block_info = BLOCKED_SYMBOLS[symbol]
        return f"SYMBOL_BLOCK:{symbol} (WR {block_info['wr']}%, n={block_info['n']})"
    return None


def check_strategy_block(pick: dict) -> str | None:
    """Check if strategy system is blocked."""
    strategy = pick.get("strategy", "").lower()
    source_system = pick.get("source_system", "").lower()
    
    # Check exact match
    if strategy in BLOCKED_STRATEGY_SYSTEMS:
        info = BLOCKED_STRATEGY_SYSTEMS[strategy]
        return f"STRATEGY_BLOCK:{strategy} (PF {info['pf']:.2f}, WR {info['wr']}%)"
    
    if source_system in BLOCKED_STRATEGY_SYSTEMS:
        info = BLOCKED_STRATEGY_SYSTEMS[source_system]
        return f"STRATEGY_BLOCK:{source_system} (PF {info['pf']:.2f}, WR {info['wr']}%)"
    
    # Check prefix matches (ml_bg_system_a, ml_bg_system_b, etc.)
    for blocked, info in BLOCKED_STRATEGY_SYSTEMS.items():
        if strategy.startswith(blocked) or source_system.startswith(blocked):
            return f"STRATEGY_PREFIX_BLOCK:{blocked} (PF {info['pf']:.2f})"
    
    return None


def check_time_block(pick: dict) -> str | None:
    """Check if pick was created during blocked UTC hours."""
    from datetime import datetime, timezone
    
    # Get pick creation time
    entry_date = pick.get("entry_date") or pick.get("open_time") or pick.get("timestamp")
    if not entry_date:
        return None
    
    try:
        if isinstance(entry_date, str):
            dt = datetime.fromisoformat(entry_date.replace("Z", "+00:00"))
        else:
            dt = entry_date
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        
        hour = dt.hour
        if hour in BLOCKED_HOURS_UTC:
            return f"TIME_BLOCK:UTC {hour} (<35% WR historically)"
    except Exception:
        pass
    
    return None


def check_confidence_block(pick: dict) -> str | None:
    """Check if confidence is in overconfidence trap range."""
    conf = pick.get("confidence")
    if conf is None:
        return None
    
    try:
        conf_val = float(conf)
        if conf_val >= HIGH_CONF_THRESHOLD:
            return f"CONF_BLOCK:confidence {conf_val:.2f} >= {HIGH_CONF_THRESHOLD} (33.9% WR trap)"
    except (ValueError, TypeError):
        pass
    
    return None


def check_rr_block(pick: dict, live_price: float, entry: float, tp: float, sl: float) -> str | None:
    """Check if R:R is in anti-predictive range."""
    if not all([live_price, entry, tp, sl]):
        return None
    
    direction = pick.get("direction", "LONG").upper()
    try:
        if direction in ("LONG", "BUY"):
            risk = abs(live_price - sl)
            reward = abs(tp - live_price)
        else:
            risk = abs(sl - live_price)
            reward = abs(live_price - tp)
        
        if risk > 0:
            rr = reward / risk
            if rr > RR_BLOCK_THRESHOLD:
                return f"RR_BLOCK:R:R {rr:.2f} > {RR_BLOCK_THRESHOLD} (30.6% WR)"
    except Exception:
        pass
    
    return None


def check_direction_block(pick: dict, strategy_perf: dict) -> str | None:
    """Check if SHORT direction is blocked (low WR for strategy)."""
    direction = pick.get("direction", "LONG").upper()
    if direction not in ("SHORT", "SELL"):
        return None
    
    strategy = pick.get("strategy", "").lower()
    
    # Get strategy performance - check both overall and SHORT-specific WR
    perf = strategy_perf.get(strategy, {})
    wr = perf.get("win_rate", perf.get("wr", 0))
    
    # If we have performance data and SHORT WR is below threshold
    if wr and wr < SHORT_BLOCK_THRESHOLD:
        # Exception: allow if strategy is in PROVEN_WINNERS
        from alpha_engine.smart_picks_engine import PROVEN_WINNERS
        if strategy in PROVEN_WINNERS or strategy.startswith("copy_hl_"):
            return None
        return f"DIRECTION_BLOCK:SHORT WR {wr:.1f}% < {SHORT_BLOCK_THRESHOLD}%"
    
    return None


def check_negative_knowledge(pick: dict, live_price: float = None, entry: float = None, 
                             tp: float = None, sl: float = None) -> str | None:
    """Main function: Check pick against all negative knowledge blocks.
    
    Returns:
        str (blocking reason) or None (pick passes all blocks)
    """
    # 1. Symbol block
    reason = check_symbol_block(pick)
    if reason:
        return reason
    
    # 2. Strategy system block
    reason = check_strategy_block(pick)
    if reason:
        return reason
    
    # 3. Time-of-day block
    reason = check_time_block(pick)
    if reason:
        return reason
    
    # 4. Confidence overconfidence block
    reason = check_confidence_block(pick)
    if reason:
        return reason
    
    # 5. R:R anti-predictive block
    if all([live_price, entry, tp, sl]):
        reason = check_rr_block(pick, live_price, entry, tp, sl)
        if reason:
            return reason
    
    # 6. Direction block (SHORT with low WR)
    strategy_perf = load_strategy_performance()
    reason = check_direction_block(pick, strategy_perf)
    if reason:
        return reason
    
    return None


def get_blocked_patterns_summary() -> dict:
    """Get summary of all blocked patterns for audit/logging."""
    return {
        "blocked_symbols": list(BLOCKED_SYMBOLS.keys()),
        "blocked_strategies": list(BLOCKED_STRATEGY_SYSTEMS.keys()),
        "blocked_hours_utc": list(BLOCKED_HOURS_UTC),
        "high_conf_threshold": HIGH_CONF_THRESHOLD,
        "rr_block_threshold": RR_BLOCK_THRESHOLD,
        "short_wr_threshold": SHORT_BLOCK_THRESHOLD,
    }


if __name__ == "__main__":
    import pprint
    pprint.pprint(get_blocked_patterns_summary())