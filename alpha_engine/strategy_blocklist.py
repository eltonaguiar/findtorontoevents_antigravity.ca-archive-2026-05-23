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
    # Additional deterministic-loser pattern found 2026-04-19:
    # copy_hl_lb_None on crypto: 25 picks, 0% WR, -270.8% PnL (MATIC-pattern)
    "copy_hl_lb_None",
    # 2026-04-20: st_fear_greed_contrarian promoted from paper-only to retired.
    # Data-pipeline gap check (docs/AUDIT_DATA_PIPELINE_GAP_CHECKS_2026_04_20.md)
    # found 640 closed picks under this st_ prefix variant — it's the #1
    # historical-damage driver in the entire closed ledger. Kimi fact-check
    # confirmed 10.5% WR / -381.62% cumulative PnL. Same underlying logic
    # as the already-retired `fear_greed_contrarian` but bypassed the block
    # via the `st_` prefix. Hard-retire to match the parent strategy.
    "st_fear_greed_contrarian",
    # 2026-04-22: non_crypto_consensus 0% WR on 87 trades (deep strategy investigation).
    # copy_trader_intel module building consensus from non-crypto copy traders.
    # Every single trade lost. Hard-retire to block emission.
    "non_crypto_consensus",
    # 2026-04-20: st_obv_support_divergence promoted from paper-only to retired
    # after effectiveness + additional-fixes audit found persistent negative
    # contribution. 17.0% WR / n=53 / 35.9pp drop from all-time baseline (per
    # Gemini walkthrough) + presence in every toxic consensus combo (Kimi
    # fact-check). Paper-only tier insufficient; hold-block emission.
    "st_obv_support_divergence",
    # 2026-04-21: non_crypto_consensus retired. Per per-asset-class pick
    # analysis 2026-04-21 (updates/per_asset_class_pick_analysis_2026-04-21.md)
    # and cycle-8/9 perf-reviews:
    #   FOREX: n=85 closed, WR 0.0%, cum +0.01% — the cum label makes it look
    #   harmless but the 0% WR is unambiguous. Likely TP-at-entry / resolver
    #   zeroing bug behind the pnl=0 pattern; whatever the cause, the
    #   strategy is not producing differentiable signal.
    #   System-wide: n=88 closed with the same pnl=0 pattern. Currently
    #   generating 2 of the 3 active FOREX picks; every active FOREX pick
    #   flags on the dashboard sanity filter.
    # Reference: x-post review + per-class analysis
    #   (updates/2026-04-21-x-post-repos-and-tweak-queue.md).
    "non_crypto_consensus",
    # 2026-04-22: quan_engine_scalp retired after deep asset-class edge analysis
    # (updates/2026-04-22-deep-asset-class-edge-analysis.md).
    # n=4741 closed picks, 29.7% WR, -810.12% cumulative PnL. Single largest
    # alpha destroyer in the entire closed ledger. Already blacklisted in
    # config.py, scanner.py, smart_picks_engine.py, auto_tuner.py, etc. but
    # was missing from the canonical _RETIRED_STRATEGIES set, allowing it to
    # slip through code paths that only check strategy_blocklist.is_blocked_strategy().
    "quan_engine_scalp",
    # 2026-04-22: inverse_quan_engine_scalp is the inverse mutation of the
    # parent quan_engine_scalp. The parent is retired (n=4741, 29.7% WR,
    # -810% PnL). The inverse mutation inherits the same toxic signal source.
    # Already blocked in quality_gates.py line 1075 but missing from the
    # canonical _RETIRED_STRATEGIES. Block here for defense-in-depth.
    "inverse_quan_engine_scalp",
    # 2026-04-22: enhanced_ml_A_xgboost retired after deep asset-class edge analysis.
    # 28% WR, PF 0.42, 189 picks, 0% winning days. Already in quality_gates
    # BLOCKED_STRATEGIES and forward_degradation_tracker but NOT in the
    # canonical blocklist. 24 active picks were leaking through code paths
    # that only check is_blocked_strategy().
    "enhanced_ml_A_xgboost",
    # 2026-04-28: TP/SL sensitivity deep dive (research/17) confirms these
    # remain negative-EV even at optimal SL-tightening (V4_SL0.5). They are
    # candidates for mutation/rehab, not live emission:
    #   - volume_spike_breakout: PF 0.28 -> 0.55 (still <1)
    #   - ml_enhanced_TRXUSDT_1d_B_lightgbm: PF 0.05 -> 0.09 (still <1)
    #   - ml_enhanced_APEUSDT_1d_D_ensemble_stack: PF 0.15 -> 0.27 (still <1)
    # Source: updates/long_term_value_project_2026-04-27/research/17_tpsl_sensitivity.md
    "volume_spike_breakout",
    "ml_enhanced_TRXUSDT_1d_B_lightgbm",
    "ml_enhanced_APEUSDT_1d_D_ensemble_stack",
})

# Composite (system, strategy) pairs that are toxic only in a specific combo.
# Use is_blocked_pick() to check — do not add generic strategy names here.
# 2026-04-19: kimi_signal_tracking/default on FOREX pairs. Verified from
# live /audit dashboard:
#   n=158 resolved, WR 30.4%, avg -6.17%/trade, total -974.66%
#   USDCHF=X: 8W/27L = 22.9% WR, -441.77% PnL
#   AUDJPY=X: 0W/18L = 0.0% WR, -208.60% PnL  (deterministic-loser pattern)
#   NZDJPY=X: 1W/16L = 5.9% WR, -204.47% PnL
# Accounts for 98% of the entire FOREX asset-class bleed (-816% of -833%).
# Blocking this flips FOREX aggregate from -816% to +17%.
# See docs/STRATEGY_SUMMARY_BY_ASSET_CLASS_EXTENSIVE_2026_04_19.md.
_RETIRED_SYSTEM_STRATEGY_PAIRS = frozenset({
    ("kimi_signal_tracking", "default"),
    # 2026-04-20: copy_hl_lb_None is already in _RETIRED_STRATEGIES, but
    # still emitted 233 closed picks through copy_trader_intel (n=233,
    # total -766%) and 45 through alpha_engine (-40%) in the current
    # window. Composite pair added for defense-in-depth so emitters
    # that bypass is_blocked_strategy(name) but pass through
    # is_blocked_pick(pick) get caught. See
    # docs/AUDIT_ADDITIONAL_FIXES_2026_04_20.md Finding #2.
    ("copy_trader_intel", "copy_hl_lb_None"),
    ("alpha_engine", "copy_hl_lb_None"),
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
    # 2026-04-19: PR #256 (copilot/add-integration-strategies) — 20 new
    # strategies across alpha_engine/{bond,etf,forex,futures}_strategies.py,
    # no v1.1 gate validation. Paper-flag per Cloud Agent's named list.
    "bond_credit_spread", "bond_inflation_breakeven", "bond_high_yield_rotation",
    "bond_term_premium", "bond_curve_steepener", "bond_vol_regime_mr",
    "silver_gold_ratio_breakout",
    "futures_rsi_divergence", "futures_overnight_gap", "futures_dollar_trend",
    "futures_equity_seasonality", "futures_macd_momentum", "futures_metals_momentum",
    "etf_volatility_target", "etf_small_cap_premium", "etf_gold_miners_ratio",
    "etf_equal_weight_rotation", "etf_emerging_market_momentum",
    "stochastic_mean_reversion_forex", "forex_stochastic_mr",
    "usd_index_trend_forex", "forex_usd_trend",
    # 2026-04-19: PR #265 — commodity range-position reversion, no S2/S3/S4
    "commodity_range_position_reversion",
    # 2026-04-19: PR #262 — 10 baby strategies, backtest-only evidence
    "mfi_extreme_reversion", "cmo_extreme_reversion",
    "keltner_fresh_break_reversion", "aroon_oscillator_reversal",
    "crypto_elders_ray_bear_power", "equity_rsi2_volume_confirmed",
    "price_sma_deviation_reversion", "stochastic_slow_extreme_reversion",
    "trix_extreme_reversion", "daily_range_extreme_reversion",
    # 2026-04-19: Gemini walkthrough decay analysis — rolling 7d WR < 35% with
    # large sample size (n>=10) and >20pp drop from all-time baseline. Paper-flag
    # pending rehab per STRATEGY_INVESTIGATION_BEFORE_KILL.md escalation ladder.
    # NOTE: st_fear_greed_contrarian was promoted to _RETIRED_STRATEGIES on
    # 2026-04-20 after 640 closed picks confirmed catastrophic baseline
    # performance (see entry above in _RETIRED_STRATEGIES).
    # NOTE: st_obv_support_divergence was promoted to _RETIRED_STRATEGIES on
    # 2026-04-20 after persistent negative contribution (see entry above).
    # crypto_mtf_ema_slope_alignment_v1: 9.1% WR n=11
    "crypto_mtf_ema_slope_alignment_v1",
    # 2026-04-19: GitHub Copilot audit converged with Kimi + Cursor + Claude: high-score/low-PnL
    # cohort (n=395, total -1911.6%) is dominated by copy_trader_intel/copy_hl_lb_None at n=143
    # avg -11.34%/trade. copy_hl_lb_None is already RETIRED (hard-block). copy_hl_whale shares
    # the same copy-trader lineage with no S2/S4 evidence — paper-flag defensively.
    "copy_hl_whale",
    # 2026-04-19: Kimi Code fact-check — luxalgo_confluence appears in every
    # toxic consensus combo with n>=5. luxalgo_confluence + st_obv_support_divergence
    # = 8.3% WR n=12. See .planning/md_review/script_fact_check_feedback.md.
    "luxalgo_confluence",
    # 2026-04-19: feat/golden-combos-across-assets proposed Golden Combo super-picks
    # at 0.80-0.95 confidence from small-n consensus mining. Some combos claim
    # PF=inf / 100% WR (zero losing trades = n likely <10). Mercury BH-FDR on
    # 45 parallel tests: zero clearing 5% FDR. Kimi fact-check confirmed the
    # mine_consensus_edge.py math is broken (sums averaged %s). Paper-flag until
    # S2 walk-forward + n-disclosure + BH-FDR gate clears.
    "golden_combo_crypto_quan_rsi",
    "golden_combo_equity_quality_rs",
    "golden_combo_forex_rsi_ema",
    "golden_combo_commodity_tsmom",
    "golden_combo_crypto_choppiness_quan",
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


def is_blocked_pick(pick) -> bool:
    """Return True if the pick should be blocked, checking both strategy name
    and system-strategy composite pairs.

    Accepts a pick dict with optional 'strategy' and 'source_system' fields."""
    if not isinstance(pick, dict):
        return False
    strat = str(pick.get("strategy") or "").strip()
    sys_name = str(pick.get("source_system") or "").strip()
    if is_blocked_strategy(strat):
        return True
    if (sys_name, strat) in _RETIRED_SYSTEM_STRATEGY_PAIRS:
        return True
    return False


def pick_block_reason(pick) -> str:
    """Return the reason a pick is blocked, or ''."""
    if not isinstance(pick, dict):
        return ""
    strat = str(pick.get("strategy") or "").strip()
    sys_name = str(pick.get("source_system") or "").strip()
    r = block_reason(strat)
    if r:
        return r
    if (sys_name, strat) in _RETIRED_SYSTEM_STRATEGY_PAIRS:
        return "retired-composite"
    return ""
