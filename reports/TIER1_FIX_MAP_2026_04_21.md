# Tier-1 Fix Map (2026-04-21)

Six production fixes mapping code locations, guard clause templates, and test implications.

---

## Fix 1: Hardcode HALT flag enforcement in execution engine

**Type:** code

**Primary file:** `audit_trail/dashboard_generator.py:12545`  
**Secondary file:** `paper_trading/portfolio_manager.py:116`

**Current behavior:**
Line 12545 in dashboard_generator.py writes performance_alerts but execution layer ignores it.
Line 116-120 in portfolio_manager.py process_picks() entry point has no HALT check.

**Guard clause to add:**
Insert in portfolio_manager.py::process_picks() after line 117:
```
alerts_data = self._load_dashboard_alerts()
if self._has_halt_action(alerts_data):
    logger.warning("HALT: rejecting new entries")
    return events
```

**Tests to update:**
- tests/test_performance_alerts.py
- New integration test mocking dashboard_data.json with action=HALT

**Related workflows (.github/workflows/):**
- paper-trading.yml
- strategy-performance-no-regression.yml

**Risk/notes:**
Dashboard writes performance_alerts but execution layer does not read it. HALT lifetime unclear.

---

## Fix 2: Enforce FW_WR >= 55 AND SCORE >= 50 at execution time

**Type:** code + config

**Primary file:** `paper_trading/portfolio_manager.py:116`

**Current behavior:**
Lines 124-150 load calibration and tier maps but do not enforce FW_WR/SCORE thresholds by account.

**Guard clause to add:**
Insert after line 150 in portfolio_manager.py::process_picks():
```
account_id = self.portfolio_name
if "HIGHFWWRABV55_SCOREABOVE50" in account_id:
    filtered = []
    for pick in picks:
        fw_wr = float(pick.get("forward_wr", 0) or 0)
        if fw_wr > 1: fw_wr = fw_wr / 100
        score = float(pick.get("score", 0) or 0)
        if fw_wr >= 0.55 and score >= 50:
            filtered.append(pick)
    picks = filtered
```

**Tests to update:**
- tests/test_paper_trading_fwwr_score_gate.py

**Related workflows (.github/workflows/):**
- paper-trading.yml

**Risk/notes:**
FW_WR and SCORE fields must be populated upstream. Account-to-filter mapping is ad-hoc.

---

## Fix 3: Kill non_crypto_consensus strategy

**Type:** code

**Primary file:** `alpha_engine/strategy_blocklist.py:149`

**Current behavior:**
Strategy non_crypto_consensus (0% WR, 88 trades) not yet in blocklist.

**Guard clause to add:**
Append to _PAPER_ONLY_STRATEGIES at line 149:
```
"non_crypto_consensus",  # 2026-04-21: 88 trades, 0% WR
```

**Prerequisite:**
docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md exists. BLOCKER: requires docs/strategy_autopsy_non_crypto_consensus.md before hard block.

**Tests to update:**
- tests/test_feed_hygiene_additional_fixes.py
- Verify is_blocked_pick({"strategy": "non_crypto_consensus"}) returns True

**Related workflows (.github/workflows/):**
- prune-strategy-performance.yml

**Risk/notes:**
Strategy referenced in combined_confidence_strategy.py, smart_picks_engine.py, copy_trader_intel/non_crypto_consensus.py. Check if already paper-only in promotion_pipeline first.

---

## Fix 4: Reject claude_gainer_st LONGs on red BTC 4h

**Type:** code

**Primary file:** `audit_trail/quality_gates.py:150-250`

**Current behavior:**
No direction/regime gating for claude_gainer_st LONG on red BTC 4h.

**Guard clause to add:**
Insert in quality_gates.py:
```
btc_regime = get_btc_regime_state()
if (btc_regime["status"] == "red" and 
    "claude_gainer_st" in pick.get("strategy", "").lower() and
    pick.get("direction", "").upper() in ("LONG", "BUY")):
    return False
```

**Tests to update:**
- New: test BTC 4h regime state (mock OHLC, verify SMA + hysteresis)
- Test claude_gainer_st LONG rejection during red regime

**Related workflows (.github/workflows/):**
- Monitor BTC regime in audit dashboard

**Risk/notes:**
BLOCKER: No get_btc_regime_state() function found. Reference file feedback_long_source_bias.md does not exist. Hysteresis/2-bar confirm undefined.

---

## Fix 5: Symbol blocklist: MATICUSDT, UUSDT, ESPUSDT, TRXUSDT, EURJPY, HG=F, AVAXUSDT, ONDOUSDT

**Type:** config

**Primary file:** `alpha_engine/negative_knowledge_registry.py:22-30`

**Current behavior:**
BLOCKED_SYMBOLS dict has TRXUSDT, MATICUSDT, UUSDT. Missing: ESPUSDT, EURJPY, HG=F, AVAXUSDT, ONDOUSDT.

**Guard clause to add:**
Append to BLOCKED_SYMBOLS dict (after line 29):
```
"ESPUSDT": {"wr": 0, "total_pnl": 0, "n": 0},
"EURJPY": {"wr": 0, "total_pnl": 0, "n": 0},
"HG=F": {"wr": 0, "total_pnl": 0, "n": 0},
"AVAXUSDT": {"wr": 0, "total_pnl": 0, "n": 0},
"ONDOUSDT": {"wr": 0, "total_pnl": 0, "n": 0},
```

**Tests to update:**
- tests/test_crypto_altcoin_blocklist.py

**Related workflows (.github/workflows/):**
- fix-crypto-altcoin-blocklist-2026-04-21.yml

**Risk/notes:**
PARTIALLY IMPLEMENTED: MATICUSDT and TRXUSDT already present. Also check copy_trader_intel/non_crypto_consensus.py::_load_quality_blocks().

---

## Fix 6: BTC 4h regime gate for 7 LONG-only sources

**Type:** code

**Primary file:** `alpha_engine/regime_allocator.py`

**Current behavior:**
Source allocation does not gate LONG-only sources (luxalgo, dna_winner, ml_enhanced variants) when BTC 4h is red.

**Guard clause to add:**
Insert in regime_allocator.py or new regime_gating.py:
```
LONG_ONLY_SOURCES = {
    "luxalgo", "luxalgo_confluence",
    "dna_winner_v1", "dna_winner_v2",
    "ml_enhanced_single", "ml_enhanced_v2", "ml_enhanced_v3",
}

def compute_source_weights(regime_state):
    weights = {src: 1.0 for src in ALL_SOURCES}
    if regime_state["btc_4h"] == "red":
        for src in LONG_ONLY_SOURCES:
            weights[src] = 0.0
    return weights
```

**Tests to update:**
- Test source weights: 1.0 green regime, 0.0 LONG-only in red
- Integration test with mock BTC 4h crossing 20-SMA

**Related workflows (.github/workflows/):**
- Monitor regime state in audit dashboard

**Risk/notes:**
BLOCKER: No compute_source_weights() function found. Exact 7 source names not confirmed. Regime infrastructure must be centralized and shared with Fix 4.

---

## Implementation Order

1. Fix 5 (Symbol blocklist): 30 min. Zero dependencies.
2. Fix 3 (Kill non_crypto_consensus): 10 min. Needs docs only.
3. BTC 4h regime infrastructure: 60 min. PREREQUISITE for Fixes 4 & 6.
4. Fix 4 (claude_gainer_st LONG gate): 30 min. Depends on regime.
5. Fix 6 (LONG-only source gating): 45 min. Depends on regime.
6. Fix 1 (HALT enforcement): 40 min. Zero dependencies.
7. Fix 2 (FW_WR/SCORE gate): 35 min. Depends on schema confirmation.

Critical path: Regime (15 min setup) + Fixes 4 & 6 parallel (90 min) = 2.5 hours total.

---

## Blockers

- feedback_long_source_bias.md missing (Fix 4)
- BTC 4h regime detection code not found (Fixes 4, 6)
- Exact 7 source names not confirmed (Fix 6)
- HALT flag schema undocumented (Fix 1)
- Account-to-filter mapping not formalized (Fix 2)
- non_crypto_consensus may already be paper-only (Fix 3)
