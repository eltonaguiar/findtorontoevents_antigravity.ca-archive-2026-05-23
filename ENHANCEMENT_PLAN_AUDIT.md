# Audit Dashboard Enhancement Plan
## findtorontoevents.ca/audit — Post-Resolver-v2 Hardening

**Date:** 2026-05-14  
**Status:** IMPLEMENTATION  
**Author:** Enhancement protocol from Kimi code analysis

---

## Executive Summary

The audit dashboard currently shows **zero asset classes passing real-money thresholds** (DSR>0.95, PBO<0.05, WFE>60%, live-Sharpe>0.5, n≥100). The system has extensive infrastructure but critical gaps exist in enforcement, visibility, and the gate-to-money decision framework.

This plan addresses **7 priority areas** with concrete code changes, ranked by impact on the core question: *"When does an asset class earn the right to deploy real capital?"*

---

## PHASE 1: Critical Infrastructure (Days 1–3)

### 1.1 Wire Anti-Overfit Validator into Quality Gates

**Problem:** `anti_overfit_validator.py` exists but is OPT-IN. The `quality_gates.py` imports it but the wire-up is incomplete — `_anti_overfit_evaluate()` is called with stub fallback that always returns `{dsr: nan, pbo: nan}`. The only gate currently is `passes_smart_gate` which checks min score, min trust, min forward WR — but never validates statistical significance.

**Fix:** Activate the DSR/PBO gates for strategy-level validation.

```python
# In quality_gates.py: passes_smart_gate(), after existing checks:
# Add DSR hard gate: reject strategies with DSR < 0.95 on n>=20 returns
# Add PBO hard gate: reject strategies with PBO >= 0.50
```

**Files changed:**
- `audit_trail/quality_gates.py` — activate `_anti_overfit_reject()` in `passes_smart_gate()`

### 1.2 Protocol State Machine Per Asset Class

**Problem:** The dashboard shows headline PF/WR numbers but doesn't track which *protocol level* each asset class is at. Teams can't tell if COMMODITY is "ready for shadow paper" or "still blocked."

**Solution:** Add a state machine with explicit transitions:

```
BLOCKED → REHAB → OOS_READY → SHADOW → LIVE_MICRO → LIVE_SCALE → KILL
```

**State definitions:**
| State | Criteria |
|-------|----------|
| BLOCKED | DSR<0.5 OR PBO>0.5 OR PF<1.0 OR n<20 |
| REHAB | DSR≥0.5 AND PF>1.0 AND n≥20, failing one gate |
| OOS_READY | DSR≥0.95 AND PBO<0.50 AND PF>1.5 AND n≥50 |
| SHADOW | OOS_READY + 30-day paper pilot with Sharpe>0.7×backtest |
| LIVE_MICRO | Shadow passed + $500 real money, <5% DD, profitable |
| LIVE_SCALE | Micro validated 30 days, decide: scale/kill |
| KILL | Failed any gate irrecoverably |

**Files created:**
- `audit_trail/protocol_state.py` — state machine engine
- `audit_dashboard/data/protocol_state.json` — persisted state per asset class
- `audit_dashboard/index.html` — protocol state display widget

### 1.3 Kill-Switch Status Endpoint

**Problem:** No dashboard widget shows real-time kill-switch status. If a circuit breaker trips on Binance, there's no visual indicator.

**Solution:** Add a JSON status endpoint consumed by the dashboard:

```python
# New file: audit_trail/safety_status.py
# Exposes: get_safety_status() -> dict with:
# - binance_circuit_breaker: OPEN/CLOSED
# - drift_auto_pause: ACTIVE/INACTIVE per asset class
# - geo_block_detected: bool
# - weak_system_blocks: count
# - crypto_short_gate: OPEN/CLOSED
# - last_evaluation: ISO timestamp
```

**Files changed:**
- `audit_trail/safety_status.py` — new file
- `update_audit_dashboard.py` — add safety status widget to HTML

---

## PHASE 2: Signal Integrity (Days 4–7)

### 2.1 ML Score Pipeline Activation

**Problem:** `SMART_PICKS_MIN_ML_SCORE = 0.0` (disabled). The ML score is "not reliably populated upstream." The feature exists in the scoring formula but has no real effect.

**Fix:** Two-pronged approach:
1. Populate `ml_score` in the pick generation pipeline using the existing `lightgbm_ensemble.py` model
2. Raise `SMART_PICKS_MIN_ML_SCORE` to 0.50 gradually (shadow mode first)

**Files changed:**
- `alpha_engine/production_scanner.py` — add `ml_score` field to pick output
- `audit_trail/quality_gates.py` — set `SMART_PICKS_MIN_ML_SCORE = 0.40` (soft start)

### 2.2 Confidence Recalibration

**Problem:** Confidence is inverted for some asset classes. Per the audit: "conf≥0.9 bucket WR 14.4%, conf 0.5-0.6 bucket WR 60.3%." Confidence is an anti-signal.

**Fix:** Apply per-asset-class confidence transformation:
- CRYPTO: Optimal band 0.80–0.90 (penalize outside)
- EQUITY: Optimal band 0.70–0.85 (bipolar — penalize 0.85–0.90 hardest)
- FOREX: Optimal band 0.65–0.80 (low FOREX confidence ceiling)
- COMMODITY: Optimal band 0.60–0.75

```python
# In score_booster.py: add _recalibrate_confidence()
# Per-asset-class piecewise transformation that maps confidence
# to a calibrated score contribution
```

**Files changed:**
- `alpha_engine/score_booster.py` — add confidence recalibration

### 2.3 Slippage Validation Against Live Feeds

**Problem:** No slippage monitoring between backtest assumptions and live fills. A strategy showing PF 2.0 in backtest might be PF 1.2 after slippage.

**Solution:** Add slippage tracking to the dashboard payload:

```python
# New file: audit_trail/slippage_validator.py
# For each closed pick:
# 1. Compare expected fill price (entry ± spread/2) vs actual fill
# 2. Track slippage distribution per strategy
# 3. Flag strategies where avg slippage > 10% of avg PnL
# 4. Apply slippage-adjusted PnL to dashboard
```

**Files changed:**
- `audit_trail/slippage_validator.py` — new file
- `audit_trail/quality_gates.py` — add slippage-aware PF recalculation

---

## PHASE 3: Dashboard Visibility (Days 8–10)

### 3.1 Per-Asset-Class Protocol Level Display

**Problem:** Dashboard shows aggregate stats. No way to see that COMMODITY is at Level 4 (Shadow) while FOREX is at Level 0 (BLOCKED).

**Fix:** Add a protocol level badge per asset class on the dashboard, color-coded:
- 🔴 BLOCKED / 🟡 REHAB / 🟢 OOS_READY / 🔵 SHADOW / 💰 LIVE_MICRO / ⭐ LIVE_SCALE

### 3.2 Consensus Adherence Rate Widget

**Problem:** Multiple AI agents (Claude, Antigravity, Grok, KIMI, Mercury) generate picks. No visibility into consensus or divergence.

**Fix:** Add a consensus meter showing:
- Weighted agreement score across agents
- Per-pick agent breakdown
- Alert when consensus < 60% for any high-score pick

### 3.3 Drift Monitoring Widget

**Problem:** Concept drift detection exists in `quality_gates.py` but has no dashboard visualization.

**Fix:** Add real-time drift status panel showing:
- System-wide KS statistic
- Per-class drift flags
- Payload staleness indicator
- Last evaluation timestamp

---

## PHASE 4: Decision Framework (Days 11–14)

### 4.1 Gate-to-Money Decision Matrix

**Decision matrix per asset class based on current data:**

| Asset Class | Current PF | Current WR | n | DSR | Protocol Level | Decision |
|-------------|-----------|------------|----|-----|----------------|----------|
| EQUITY | 1.42 | 52.8% | 428 | pending | T2 CANDIDATE | **Scale** — meets T2, push to micro real-money |
| CRYPTO | 1.26 | 44.8% | 8162 | mixed | BLOCKED/REHAB | **Mutate** — split MEME, fix confidence, ML-enhanced only |
| ETF | 1.20 | 53.4% | 88 | N/A | SAMPLE-THIN | **Wait** — need n≥100 |
| COMMODITY | 2.08 | 48.7% | 816 | 1.00 | REHAB/SHADOW | **Shadow Paper** — strongest DSR, push to live |
| FOREX | 0.28 | 45.6% | 1249 | 0% survivors | BLOCKED | **Kill & Mutate** — deep-dive gate open |
| BOND | 1.72 | 55.6% | 18 | N/A | SAMPLE-THIN | **Wait** — n<100 |
| FUTURES | — | 6.3% | 17 | N/A | DEAD | **Kill** — 6.3% WR, 76% lost exits |

### 4.2 30-Day Execution Timeline

| Days | Action | Gate |
|------|--------|------|
| 1–3 | Fix resolver gap, activate DSR gates | Quality Gate |
| 4–7 | Wire protocol state machine, run Monkey Test | Level 1 |
| 8–14 | Shadow paper COMMODITY + EQUITY | Level 4 |
| 15–21 | Deploy safety architecture, micro real-money EQUITY ($500) | Level 5 |
| 22–28 | Track live vs paper, apply slippage validation | Level 5–6 |
| 29–30 | Go/No-Go per decision matrix | Level 6 |

---

## Implementation Checklist

- [ ] **P1**: Activate DSR/PBO gates in `quality_gates.py` (prevents overfit strategies from reaching live)
- [ ] **P1**: Add protocol state machine in `audit_trail/protocol_state.py`
- [ ] **P1**: Add safety status endpoint in `audit_trail/safety_status.py`
- [ ] **P2**: ML score pipeline activation in production_scanner.py
- [ ] **P2**: Confidence recalibration in score_booster.py
- [ ] **P2**: Slippage validator in `audit_trail/slippage_validator.py`
- [ ] **P3**: Dashboard widgets for protocol level, consensus, drift
- [ ] **P3**: Per-asset-class decision matrix documentation
- [ ] **P4**: 30-day execution timeline tracking

---

## Risk Factors

1. **Over-relying on backtest DSR** — DSR=1.0000 for COT positioning on n=104 is impressive but still relatively small. Need forward paper validation.
2. **Confidence inversion** — System-wide ML confidence is anti-predictive. This affects ALL scoring, not just crypto. Must recalibrate before any real-money deployment.
3. **Geo-blocking** — Binance API calls fail in CI (HTTP 451). MTF gate and ensemble gate silently degrade. Need fallback regime detection that doesn't depend on Binance.
4. **Resolver v2 residual** — Historical picks before 2026-04-28 still have pre-fix labels. Re-resolve pending. Any analysis using `recent_closed` may be contaminated.
5. **15-minute timeframe overfit** — 33/42 audited strategies on 15m are OVERFIT_LIKELY. Must filter aggressively.