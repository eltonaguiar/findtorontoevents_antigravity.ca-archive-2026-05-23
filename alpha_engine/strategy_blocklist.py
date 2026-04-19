"""
Strategy blocklist - retire dead/toxic strategies at the feed level.

Strategies listed here are rejected by `feed_hygiene.is_valid_active_pick` so
no new active picks using them are emitted. Add entries only after a proper
investigation per `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md` and mutation
analysis per `docs/MUTATION_THREE_AXIS_PROTOCOL.md`.

Two categories tracked:
  * RETIRED   - negative-EV proven from realized data (hard-block forever)
  * PAPER-ONLY - new strategies that haven't passed Strategy Factory S4
                 (forward paper test; see docs/STRATEGY_FACTORY_V1_1_AMENDMENTS.md).
                 Hard-blocked from live emission until validated; may still run
                 in paper-trading mode when feed_hygiene is bypassed intentionally.
"""

# 2026-04-18: retired after V3 playbook review (peer-review external AIs).
# All three have n >= 1500 closed trades with sub-30% WR and cumulative losses.
_RETIRED_STRATEGIES = frozenset({
    # fear_greed_contrarian: n=3525, WR 28.3%, -456% cumulative PnL
    "fear_greed_contrarian",
    # proven_propfirm_cons_prop: n=1832, WR 19.5%
    "proven_propfirm_cons_prop",
    # proven_triple_ema_prop: n=1616, WR 17.2%
    "proven_triple_ema_prop",
})

# 2026-04-19: 6 strategies landed on main from 2 different Copilot PRs
# without passing Strategy Factory v1.1 gate (S0 hypothesis, S1 backtest,
# S2 OOS, S3 Monte Carlo, S4 forward paper). Paper-flagging until validated.
# Revive by removing entry here AFTER:
#   - docs/hypotheses/<strategy>.md with falsifiable claims
#   - backtest_results/<strategy>_IS.json with Sharpe > 1.0 and realistic costs
#   - 50 resolved forward-paper trades OR 30-day calendar (whichever first)
#   - Wilson LB > 50% with Bonferroni correction
# See docs/STRATEGY_FACTORY_V1_1_AMENDMENTS.md for full ladder.
_PAPER_ONLY_STRATEGIES = frozenset({
    # PR #256 (branch copilot/add-integration-strategies) - ARE/RC/SWEEP
    # Volume threshold 1.15x is below normal breakout bar (1.5-2x); RC RSI
    # upper 78 buys into overbought territory; no OOS or calibration data.
    "ARE_LONG",
    "RC_LONG",
    "SWEEP_SHORT",
    # Commit 90c88b53c7 - 3 more strategies added same day, same pattern.
    # Classic pattern detectors (squeeze breakout, MACD+OBV, Fibonacci RSI)
    # with no backtest data in the commit.
    "bollinger_squeeze_stochastic_breakout",
    "macd_obv_momentum",
    "fibonacci_rsi_mean_reversion",
    # 2026-04-19: ETF-1 Intermarket-Flow-Scout flagged by DeepSeek-v3.1:671b
    # peer review: "Recent 85% WR vs all-time 52.2% is a red flag for
    # overfitting. Immediately paper-trade only until it passes full S1-S3."
    # Currently wired live in backtest-and-deploy.yml workflow but lacks
    # hypothesis doc, formal backtest, and Monte Carlo validation.
    # Lives at KIMI_RISEOFTHECLAW/live_scanner.py:1525-4413.
    "intermarket-flow-scout",
    "intermarket_flow_scout",
    # 2026-04-19: PR #256 (copilot/add-integration-strategies) added 20 new
    # strategies to alpha_engine/{bond,etf,forex,futures}_strategies.py
    # WITHOUT v1.1 gate validation. Paper-flag all 20 names per Cloud Agent's
    # integration log. Revive each only after S0 hypothesis + S1 backtest +
    # S2 OOS + S3 Monte Carlo + S4 forward paper per Strategy Factory v1.1.
    # BOND (+6):
    "bond_credit_spread",
    "bond_inflation_breakeven",
    "bond_high_yield_rotation",
    "bond_term_premium",
    "bond_curve_steepener",
    "bond_vol_regime_mr",
    # COMMODITY (+1):
    "silver_gold_ratio_breakout",
    # FUTURES (+6):
    "futures_rsi_divergence",
    "futures_overnight_gap",
    "futures_dollar_trend",
    "futures_equity_seasonality",
    "futures_macd_momentum",
    "futures_metals_momentum",
    # ETF (+5):
    "etf_volatility_target",
    "etf_small_cap_premium",
    "etf_gold_miners_ratio",
    "etf_equal_weight_rotation",
    "etf_emerging_market_momentum",
    # FOREX (+2):
    "stochastic_mean_reversion_forex",  # Cloud Agent named it forex_stochastic_mr
    "forex_stochastic_mr",
    "usd_index_trend_forex",  # Cloud Agent named it forex_usd_trend
    "forex_usd_trend",
})

# Legacy symbol kept for any caller still importing it.
_BLOCKED_STRATEGIES = _RETIRED_STRATEGIES | _PAPER_ONLY_STRATEGIES


def is_blocked_strategy(name) -> bool:
    """Return True if the strategy name is retired or paper-only (not allowed live)."""
    if not name:
        return False
    return str(name).strip() in _BLOCKED_STRATEGIES


def block_reason(name) -> str:
    """Return why a strategy is blocked: 'retired', 'paper-only', or ''."""
    if not name:
        return ""
    s = str(name).strip()
    if s in _RETIRED_STRATEGIES:
        return "retired"
    if s in _PAPER_ONLY_STRATEGIES:
        return "paper-only"
    return ""
