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
    # 2026-04-27: deep per-class roadmap audit
    # (reports/hedge_fund_performance_roadmap_2026_04_27_detailed.md).
    # CRYPTO bottom-strategies in the 3,500-row recent_closed window:
    #   macd_rsi_confluence: n=172, WR 37.2%, PF 0.79, sum −49.38%  (largest single CRYPTO bleeder)
    #   quan_engine:         n=314, WR 30.3%, PF 0.66, sum −24.02%  (sibling of already-retired quan_engine_scalp)
    #   rsi_bounce:          n=32,  WR 40.6%, PF 0.64, sum −21.37%
    #   ensemble:            n=37,  WR 27.0%, PF 0.52, sum −18.74%
    # All four have negative-EV proven on n>=30 with PF<0.80. Combined drag ≈ −113% cum PnL.
    "macd_rsi_confluence",
    "quan_engine",
    "rsi_bounce",
    "ensemble",
})

# 2026-04-27: poison-symbol blocklist by asset class. Symbols with n>=10 closed
# picks and WR<28% in the 3,500-row recent_closed window. Per
# reports/hedge_fund_performance_roadmap_2026_04_27_detailed.md.
#
# These are checked in is_blocked_pick() against pick['symbol'] AND
# pick['asset_class'] (with same normalization as the audit reports:
# STOCKS/EQUITIES → EQUITY, COMMODITIES → COMMODITY, BONDS → BOND).
#
# Adding/removing symbols here is the single source of truth — do not edit
# universe lists in individual strategy files; this gate runs at pick
# emission time via feed_hygiene.is_valid_active_pick().
_POISON_SYMBOLS_BY_CLASS = {
    "CRYPTO": frozenset({
        "TONUSDT",   # n=11, WR 9.1%,  sum -18.03%
        "ONDOUSDT",  # n=24, WR 12.5%, sum -16.32%
        "OPUSDT",    # n=22, WR 27.3%, sum -12.51%
        "HYPEUSDT",  # n=46, WR 26.1%, sum  -8.50%
        "TIAUSDT",   # n=16, WR 25.0%, sum  -7.71%
        "LTCUSDT",   # n=81, WR 27.2%, sum  -0.88%   (drag despite ~breakeven sum)
    }),
    "EQUITY": frozenset({
        "JNJ",       # n=23, WR 13.0%, sum -44.21%   (single-symbol responsible for ~30% of EQUITY DD)
    }),
    "COMMODITY": frozenset({
        "CT=F",      # n=12, WR 8.3%, sum -8.41%    (Cotton — illiquid soft commodity)
        "KC=F",      # n=12, WR 8.3%, sum -6.02%    (Coffee — illiquid soft commodity)
    }),
}


def _norm_asset_class(ac) -> str:
    """Mirror the normalization used in audit_trail/audit reports."""
    s = str(ac or "").strip().upper()
    if s in ("STOCKS", "EQUITIES"):
        return "EQUITY"
    if s == "COMMODITIES":
        return "COMMODITY"
    if s == "BONDS":
        return "BOND"
    return s


def is_poison_symbol(asset_class, symbol) -> bool:
    """Return True if symbol is on the per-class poison blocklist."""
    cls = _norm_asset_class(asset_class)
    poison = _POISON_SYMBOLS_BY_CLASS.get(cls)
    if not poison:
        return False
    return str(symbol or "").strip().upper() in poison


# 2026-04-27: machine-readable justification metadata for every retired
# strategy, paper-only strategy, poison symbol, and retired (system,strategy)
# pair. Future agents (rehab router, dashboard, audit reports) can read this
# instead of parsing comments. Keys mirror the entries in the corresponding
# blocklist set; values are dicts with these fields:
#
#   added_on:    ISO date the entry was added (YYYY-MM-DD)
#   added_by:    short tag — agent name, audit doc, or peer review
#   category:    one of "retired", "paper-only", "retired-composite", "poison-symbol"
#   metrics:     observed numbers that drove the decision
#                 - n          : closed-pick sample size
#                 - wr_pct     : win-rate %
#                 - pf         : profit factor (sum_wins / |sum_losses|)
#                 - sum_pnl_pct: cumulative PnL %
#   asset_class: optional — only for poison symbols
#   evidence:    path(s) to docs/reports that justify the block
#   notes:       free-form context (sibling strategies, leak paths, etc.)
#
# Promotion/rehab workflow: to revive an entry, an agent MUST update the
# justification dict (or remove it) AND link a reproducing report. Do not
# silently delete entries — leave a tombstone in `notes`.
_BLOCK_JUSTIFICATIONS = {
    # ---- _RETIRED_STRATEGIES ----
    "fear_greed_contrarian": {
        "added_on": "2026-04-18", "added_by": "V3 playbook peer review",
        "category": "retired",
        "metrics": {"n": 3525, "wr_pct": 28.3, "sum_pnl_pct": -456.0},
        "evidence": "docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md",
        "notes": "Sub-30% WR on n>=1500. See st_fear_greed_contrarian for the prefix-bypass variant.",
    },
    "proven_propfirm_cons_prop": {
        "added_on": "2026-04-18", "added_by": "V3 playbook peer review",
        "category": "retired",
        "metrics": {"n": 1832, "wr_pct": 19.5},
        "evidence": "docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md",
    },
    "proven_triple_ema_prop": {
        "added_on": "2026-04-18", "added_by": "V3 playbook peer review",
        "category": "retired",
        "metrics": {"n": 1616, "wr_pct": 17.2},
        "evidence": "docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md",
    },
    "copy_hl_lb_None": {
        "added_on": "2026-04-19", "added_by": "deterministic-loser pattern audit",
        "category": "retired",
        "metrics": {"n": 25, "wr_pct": 0.0, "sum_pnl_pct": -270.8},
        "notes": "MATIC-pattern deterministic loser; also enforced via composite pair guards.",
    },
    "st_fear_greed_contrarian": {
        "added_on": "2026-04-20", "added_by": "data-pipeline gap check + Kimi fact-check",
        "category": "retired",
        "metrics": {"n": 640, "wr_pct": 10.5, "sum_pnl_pct": -381.62},
        "evidence": "docs/AUDIT_DATA_PIPELINE_GAP_CHECKS_2026_04_20.md",
        "notes": "Same logic as `fear_greed_contrarian` but bypassed via st_ prefix.",
    },
    "non_crypto_consensus": {
        "added_on": "2026-04-22", "added_by": "deep strategy investigation",
        "category": "retired",
        "metrics": {"n": 87, "wr_pct": 0.0},
        "notes": "copy_trader_intel module; every trade lost. Plus FOREX pnl=0 resolver-noise pattern (n=85, WR 0%).",
    },
    "st_obv_support_divergence": {
        "added_on": "2026-04-20", "added_by": "Gemini walkthrough + Kimi fact-check",
        "category": "retired",
        "metrics": {"n": 53, "wr_pct": 17.0},
        "evidence": "docs/AUDIT_ADDITIONAL_FIXES_2026_04_20.md",
        "notes": "20pp+ drop from all-time baseline; appears in every toxic consensus combo.",
    },
    "quan_engine_scalp": {
        "added_on": "2026-04-22", "added_by": "deep asset-class edge analysis",
        "category": "retired",
        "metrics": {"n": 4741, "wr_pct": 29.7, "sum_pnl_pct": -810.12},
        "evidence": "updates/2026-04-22-deep-asset-class-edge-analysis.md",
        "notes": "Largest alpha destroyer in the entire closed ledger.",
    },
    "inverse_quan_engine_scalp": {
        "added_on": "2026-04-22", "added_by": "deep asset-class edge analysis",
        "category": "retired",
        "metrics": {},
        "notes": "Inverse mutation inherits parent's toxic signal source.",
    },
    "enhanced_ml_A_xgboost": {
        "added_on": "2026-04-22", "added_by": "deep asset-class edge analysis",
        "category": "retired",
        "metrics": {"n": 189, "wr_pct": 28.0, "pf": 0.42},
        "notes": "0% winning days. Was leaking through code paths that only check is_blocked_strategy().",
    },
    # 2026-04-27 batch — per hedge-fund roadmap audit
    "macd_rsi_confluence": {
        "added_on": "2026-04-27", "added_by": "hedge-fund-roadmap-2026-04-27",
        "category": "retired",
        "metrics": {"n": 172, "wr_pct": 37.2, "pf": 0.79, "sum_pnl_pct": -49.38},
        "evidence": "reports/hedge_fund_performance_roadmap_2026_04_27_detailed.md",
        "notes": "Largest single CRYPTO bleeder in 3,500-row recent_closed window.",
    },
    "quan_engine": {
        "added_on": "2026-04-27", "added_by": "hedge-fund-roadmap-2026-04-27",
        "category": "retired",
        "metrics": {"n": 314, "wr_pct": 30.3, "pf": 0.66, "sum_pnl_pct": -24.02},
        "evidence": "reports/hedge_fund_performance_roadmap_2026_04_27_detailed.md",
        "notes": "Sibling of already-retired `quan_engine_scalp`; same toxic signal lineage.",
    },
    "rsi_bounce": {
        "added_on": "2026-04-27", "added_by": "hedge-fund-roadmap-2026-04-27",
        "category": "retired",
        "metrics": {"n": 32, "wr_pct": 40.6, "pf": 0.64, "sum_pnl_pct": -21.37},
        "evidence": "reports/hedge_fund_performance_roadmap_2026_04_27_detailed.md",
    },
    "ensemble": {
        "added_on": "2026-04-27", "added_by": "hedge-fund-roadmap-2026-04-27",
        "category": "retired",
        "metrics": {"n": 37, "wr_pct": 27.0, "pf": 0.52, "sum_pnl_pct": -18.74},
        "evidence": "reports/hedge_fund_performance_roadmap_2026_04_27_detailed.md",
        "notes": "Generic name — likely a zombie attribution bucket; investigate emitter if revived.",
    },
    # ---- _POISON_SYMBOLS_BY_CLASS ----
    "CRYPTO:TONUSDT": {
        "added_on": "2026-04-27", "added_by": "hedge-fund-roadmap-2026-04-27",
        "category": "poison-symbol", "asset_class": "CRYPTO",
        "metrics": {"n": 11, "wr_pct": 9.1, "sum_pnl_pct": -18.03},
        "evidence": "reports/hedge_fund_performance_roadmap_2026_04_27_detailed.md",
    },
    "CRYPTO:ONDOUSDT": {
        "added_on": "2026-04-27", "added_by": "hedge-fund-roadmap-2026-04-27",
        "category": "poison-symbol", "asset_class": "CRYPTO",
        "metrics": {"n": 24, "wr_pct": 12.5, "sum_pnl_pct": -16.32},
    },
    "CRYPTO:OPUSDT": {
        "added_on": "2026-04-27", "added_by": "hedge-fund-roadmap-2026-04-27",
        "category": "poison-symbol", "asset_class": "CRYPTO",
        "metrics": {"n": 22, "wr_pct": 27.3, "sum_pnl_pct": -12.51},
    },
    "CRYPTO:HYPEUSDT": {
        "added_on": "2026-04-27", "added_by": "hedge-fund-roadmap-2026-04-27",
        "category": "poison-symbol", "asset_class": "CRYPTO",
        "metrics": {"n": 46, "wr_pct": 26.1, "sum_pnl_pct": -8.50},
    },
    "CRYPTO:TIAUSDT": {
        "added_on": "2026-04-27", "added_by": "hedge-fund-roadmap-2026-04-27",
        "category": "poison-symbol", "asset_class": "CRYPTO",
        "metrics": {"n": 16, "wr_pct": 25.0, "sum_pnl_pct": -7.71},
    },
    "CRYPTO:LTCUSDT": {
        "added_on": "2026-04-27", "added_by": "hedge-fund-roadmap-2026-04-27",
        "category": "poison-symbol", "asset_class": "CRYPTO",
        "metrics": {"n": 81, "wr_pct": 27.2, "sum_pnl_pct": -0.88},
        "notes": "Sub-breakeven sum but consistent low WR — drag on portfolio variance.",
    },
    "EQUITY:JNJ": {
        "added_on": "2026-04-27", "added_by": "hedge-fund-roadmap-2026-04-27",
        "category": "poison-symbol", "asset_class": "EQUITY",
        "metrics": {"n": 23, "wr_pct": 13.0, "sum_pnl_pct": -44.21},
        "evidence": "reports/hedge_fund_performance_roadmap_2026_04_27_detailed.md",
        "notes": "Single symbol responsible for ~30% of EQUITY drawdown. "
                 "Removing it is projected to lift EQUITY PF 1.385 -> ~1.55.",
    },
    "COMMODITY:CT=F": {
        "added_on": "2026-04-27", "added_by": "hedge-fund-roadmap-2026-04-27",
        "category": "poison-symbol", "asset_class": "COMMODITY",
        "metrics": {"n": 12, "wr_pct": 8.3, "sum_pnl_pct": -8.41},
        "notes": "Cotton — illiquid soft commodity, weather-shock noise.",
    },
    "COMMODITY:KC=F": {
        "added_on": "2026-04-27", "added_by": "hedge-fund-roadmap-2026-04-27",
        "category": "poison-symbol", "asset_class": "COMMODITY",
        "metrics": {"n": 12, "wr_pct": 8.3, "sum_pnl_pct": -6.02},
        "notes": "Coffee — illiquid soft commodity, weather-shock noise.",
    },
}


def block_justification(key):
    """Return the structured justification dict for a blocklist entry, or None.

    `key` accepts:
      * a strategy name (matched against _RETIRED_STRATEGIES / _PAPER_ONLY_STRATEGIES)
      * a "CLASS:SYMBOL" string for poison symbols (e.g. "CRYPTO:TONUSDT")
      * a (system, strategy) tuple for composite pairs

    Designed for downstream tools (rehab router, dashboard, audit reports)
    so they don't have to grep comments to learn why something is blocked.
    """
    if isinstance(key, tuple) and len(key) == 2:
        # Composite (system, strategy) pair lookup. Currently only
        # _RETIRED_SYSTEM_STRATEGY_PAIRS encodes these — return a
        # synthetic record if the pair is in the set.
        if key in _RETIRED_SYSTEM_STRATEGY_PAIRS:
            return {
                "category": "retired-composite",
                "system": key[0],
                "strategy": key[1],
                "evidence": "alpha_engine/strategy_blocklist.py:_RETIRED_SYSTEM_STRATEGY_PAIRS",
                "notes": "See inline comments above _RETIRED_SYSTEM_STRATEGY_PAIRS for full audit trail.",
            }
        return None
    if not key:
        return None
    return _BLOCK_JUSTIFICATIONS.get(str(key).strip())


# ----------------------------------------------------------------------------
# Resurrection workflow
# ----------------------------------------------------------------------------
# A blocklist entry is not a death sentence. If forward data shows a retired
# strategy / poison symbol has genuinely recovered (e.g. underlying token
# fundamentals changed, the toxic signal source was rewritten, the resolver
# noise that produced the original verdict has been fixed), it can come back
# alive — but only through this gated, audit-logged process.
#
# DESIGN GOALS
#   1. Objective: criteria are numeric thresholds, not vibes
#   2. Audit-logged: every resurrection appends to _RESURRECTION_LOG
#      (append-only; never delete — a re-retirement is a NEW log entry, not a
#      mutation of the prior one)
#   3. Reversible: a resurrected entry returns to a "probation" tier with
#      tighter monitoring; if it bleeds again it auto-re-retires
#   4. Reviewer-friendly: future agents see the full life-cycle of any entry
#      via `lifecycle(key)`
#
# CRITERIA — to revive a `retired` strategy, ALL must hold on a NEW window
# disjoint from the window that retired it:
#   - n_new            >= 50 closed picks (sample sufficiency)
#   - wr_new           >= 50.0% (positive directional edge)
#   - pf_new           >= 1.20 (real risk-adjusted edge, not break-even)
#   - sum_pnl_pct_new  >  0    (strictly positive cumulative PnL)
#   - evidence MD path provided (forces a written rehab investigation)
#   - peer_reviewed    True    (at least one independent agent signed off)
#
# CRITERIA — to revive a `poison-symbol` (per asset class):
#   - n_new           >= 25
#   - wr_new          >= 45.0% (poison threshold was <28%, require clear flip)
#   - pf_new          >= 1.10
#   - sum_pnl_pct_new >  0
#   - evidence MD path provided
#
# CRITERIA — to revive a `paper-only` strategy (graduate to live):
#   - This is a separate workflow; see docs/STRATEGY_FACTORY_V1_1_AMENDMENTS.md
#     S0..S4 ladder. evaluate_resurrection_candidate() rejects paper-only
#     promotions with "use Strategy Factory ladder, not resurrection".
#
# CRITERIA — to revive a `retired-composite` (system, strategy) pair:
#   - Same as `retired` PLUS the resurrection MUST cite which leak path was
#     fixed (otherwise the pair will just re-emit the same toxic signal).

RESURRECTION_CRITERIA = {
    "retired": {
        "n_new_min": 50,
        "wr_new_min_pct": 50.0,
        "pf_new_min": 1.20,
        "sum_pnl_pct_min": 0.0,
        "requires_evidence_path": True,
        "requires_peer_review": True,
    },
    "retired-composite": {
        "n_new_min": 50,
        "wr_new_min_pct": 50.0,
        "pf_new_min": 1.20,
        "sum_pnl_pct_min": 0.0,
        "requires_evidence_path": True,
        "requires_peer_review": True,
        "requires_leak_path_fix_citation": True,
    },
    "poison-symbol": {
        "n_new_min": 25,
        "wr_new_min_pct": 45.0,
        "pf_new_min": 1.10,
        "sum_pnl_pct_min": 0.0,
        "requires_evidence_path": True,
        "requires_peer_review": False,
    },
    "paper-only": None,  # use Strategy Factory ladder, not resurrection
}

# Append-only audit log of every resurrection event. Each entry MUST contain:
#   key, category, resurrected_on (ISO date), approver, evidence_path,
#   metrics (the n_new/wr_new/pf_new/sum_pnl_pct_new that justified it),
#   probation_until (ISO date, default = resurrected_on + 30d),
#   re_retirement (None initially; if the entry bleeds in probation,
#   replace with a dict {date, reason, metrics} and add it back to the
#   blocklist set + a new _BLOCK_JUSTIFICATIONS entry).
#
# DO NOT delete entries here. Mutating history hides regressions.
_RESURRECTION_LOG = [
    # Example template (commented — uncomment and fill when first resurrection happens):
    # {
    #   "key": "rsi_bounce",
    #   "category": "retired",
    #   "resurrected_on": "2026-06-01",
    #   "approver": "opencode + mercury2 peer review",
    #   "evidence_path": "reports/rehab_rsi_bounce_2026_06_01.md",
    #   "metrics": {"n_new": 78, "wr_new_pct": 56.4, "pf_new": 1.34, "sum_pnl_pct_new": 12.45},
    #   "probation_until": "2026-07-01",
    #   "leak_path_fix": null,
    #   "re_retirement": null,
    # },
]


def evaluate_resurrection_candidate(key, current_metrics, category=None,
                                    evidence_path=None, peer_reviewed=False,
                                    leak_path_fix_citation=None):
    """Test a blocklist entry against the resurrection criteria for its category.

    Args:
      key: strategy name, "CLASS:SYMBOL" string, or (system, strategy) tuple
      current_metrics: dict with keys n_new, wr_new_pct, pf_new, sum_pnl_pct_new
      category: optional override; otherwise inferred from block_justification(key)
      evidence_path: path to the rehab investigation MD (required for most categories)
      peer_reviewed: whether at least one independent agent signed off
      leak_path_fix_citation: required for retired-composite revivals

    Returns:
      dict with:
        eligible (bool),
        category (str),
        missing_criteria (list of human-readable strings — empty if eligible),
        recommended_action (str — 'resurrect-on-probation', 'reject', or 'use-other-workflow').
    """
    just = block_justification(key)
    cat = category or (just or {}).get("category")
    if cat is None:
        return {
            "eligible": False,
            "category": None,
            "missing_criteria": [f"key {key!r} not found in blocklist"],
            "recommended_action": "reject",
        }

    crit = RESURRECTION_CRITERIA.get(cat)
    if crit is None:
        return {
            "eligible": False,
            "category": cat,
            "missing_criteria": [f"category {cat!r} uses a different workflow"],
            "recommended_action": "use-other-workflow",
        }

    m = current_metrics or {}
    missing = []

    n = m.get("n_new")
    if n is None or n < crit["n_new_min"]:
        missing.append(f"n_new={n} < {crit['n_new_min']}")

    wr = m.get("wr_new_pct")
    if wr is None or wr < crit["wr_new_min_pct"]:
        missing.append(f"wr_new_pct={wr} < {crit['wr_new_min_pct']}")

    pf = m.get("pf_new")
    if pf is None or pf < crit["pf_new_min"]:
        missing.append(f"pf_new={pf} < {crit['pf_new_min']}")

    s = m.get("sum_pnl_pct_new")
    if s is None or s <= crit["sum_pnl_pct_min"]:
        missing.append(f"sum_pnl_pct_new={s} <= {crit['sum_pnl_pct_min']}")

    if crit.get("requires_evidence_path") and not evidence_path:
        missing.append("evidence_path (rehab MD) is required")

    if crit.get("requires_peer_review") and not peer_reviewed:
        missing.append("peer_reviewed=True is required (at least one independent agent)")

    if crit.get("requires_leak_path_fix_citation") and not leak_path_fix_citation:
        missing.append("leak_path_fix_citation is required for retired-composite")

    eligible = not missing
    return {
        "eligible": eligible,
        "category": cat,
        "missing_criteria": missing,
        "recommended_action": "resurrect-on-probation" if eligible else "reject",
    }


def record_resurrection(key, category, approver, evidence_path, metrics,
                        resurrected_on=None, probation_days=30,
                        leak_path_fix=None):
    """Append a resurrection event to _RESURRECTION_LOG.

    Caller is responsible for ALSO removing the key from the relevant
    blocklist set in a separate code change AND updating its
    _BLOCK_JUSTIFICATIONS entry to add a `resurrected_on` field
    (don't delete the original justification — keep the death certificate
    next to the resurrection certificate).

    This function only writes the in-memory log; persistence to a JSON file
    is handled by tools/resurrection_log_writer.py at the call site so a
    library import never silently writes to disk.

    Returns the appended log entry.
    """
    from datetime import datetime, timezone, timedelta
    if resurrected_on is None:
        resurrected_on = datetime.now(timezone.utc).date().isoformat()
    probation_until = (
        datetime.fromisoformat(resurrected_on) + timedelta(days=probation_days)
    ).date().isoformat() if "T" not in resurrected_on else None

    entry = {
        "key": key if not isinstance(key, tuple) else list(key),
        "category": category,
        "resurrected_on": resurrected_on,
        "approver": approver,
        "evidence_path": evidence_path,
        "metrics": dict(metrics or {}),
        "probation_until": probation_until,
        "leak_path_fix": leak_path_fix,
        "re_retirement": None,
    }
    _RESURRECTION_LOG.append(entry)
    return entry


def is_resurrected(key) -> bool:
    """Return True if `key` has an active (non-re-retired) resurrection entry."""
    target = list(key) if isinstance(key, tuple) else key
    for entry in _RESURRECTION_LOG:
        if entry["key"] == target and entry.get("re_retirement") is None:
            return True
    return False


def lifecycle(key):
    """Return the full life-cycle of a blocklist entry: justification +
    resurrection events. Useful for dashboards and audit reports."""
    target = list(key) if isinstance(key, tuple) else key
    return {
        "key": key,
        "justification": block_justification(key),
        "resurrections": [
            e for e in _RESURRECTION_LOG if e["key"] == target
        ],
    }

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
    """Return True if the pick should be blocked.

    Checks (in order):
      1. Strategy name in _RETIRED_STRATEGIES or _PAPER_ONLY_STRATEGIES
      2. (system, strategy) composite pair in _RETIRED_SYSTEM_STRATEGY_PAIRS
      3. Per-class poison symbol in _POISON_SYMBOLS_BY_CLASS
      4. CRYPTO SHORT/SELL direction (zero-edge per 2026-04-27 audit:
         LONG n=1146 sum +156.10 / SHORT n=452 sum +2.64).

    Accepts a pick dict with optional fields:
      'strategy', 'source_system', 'symbol', 'asset_class', 'direction'.
    """
    if not isinstance(pick, dict):
        return False
    strat = str(pick.get("strategy") or "").strip()
    sys_name = str(pick.get("source_system") or "").strip()
    if is_blocked_strategy(strat):
        return True
    if (sys_name, strat) in _RETIRED_SYSTEM_STRATEGY_PAIRS:
        return True
    if is_poison_symbol(pick.get("asset_class"), pick.get("symbol")):
        return True
    cls = _norm_asset_class(pick.get("asset_class"))
    direction = str(pick.get("direction") or "").strip().upper()
    if cls == "CRYPTO" and direction in ("SHORT", "SELL"):
        return True
    return False


def pick_block_reason(pick) -> str:
    """Return the reason a pick is blocked, or ''.

    Possible values:
      'retired', 'paper-only', 'retired-composite',
      'poison-symbol', 'crypto-short-disabled', ''.
    """
    if not isinstance(pick, dict):
        return ""
    strat = str(pick.get("strategy") or "").strip()
    sys_name = str(pick.get("source_system") or "").strip()
    r = block_reason(strat)
    if r:
        return r
    if (sys_name, strat) in _RETIRED_SYSTEM_STRATEGY_PAIRS:
        return "retired-composite"
    if is_poison_symbol(pick.get("asset_class"), pick.get("symbol")):
        return "poison-symbol"
    cls = _norm_asset_class(pick.get("asset_class"))
    direction = str(pick.get("direction") or "").strip().upper()
    if cls == "CRYPTO" and direction in ("SHORT", "SELL"):
        return "crypto-short-disabled"
    return ""
