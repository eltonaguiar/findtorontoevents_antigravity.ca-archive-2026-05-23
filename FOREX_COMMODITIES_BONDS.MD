# FOREX_COMMODITIES_BONDS Performance Remediation Plan

## Executive Summary
This audit addresses the institutional-grade performance gap in non-crypto asset classes. Baseline analysis identified a significant noise floor in Forex (28.9% WR for 'BUY' signals) and toxic strategy leakage in Commodities. The remediation plan focuses on hard-killing negative-EV strategies, normalizing directional labels to eliminate routing confusion, and recalibrating risk parameters using ATR-based logic.

## 1. Forensic Analysis & Baseline
Analysis of `closed_picks.json` and `tools/asset_class_edge_audit.py` revealed:
- **Forex Noise:** 28.9% WR for `BUY` signals vs 54.9% for `LONG`. The discrepancy is traced to `quan_engine_scalp` (n=4709, WR 29.7%) and `non_crypto_consensus` (n=88, WR 0.0%).
- **Commodity Toxicity:** `cftc_cot_commercial_signal` is generating high-frequency signals on blacklisted symbols (CT=F, CL=F) with poor edge.
- **Labeling Inconsistency:** Mixed usage of `BUY`/`LONG` and `SELL`/`SHORT` across `advanced_strategies` and `advanced_quant_strategies` creates data fragmentation in PnL resolution.

## 2. Proposed Remediations

### Phase 1: Hard-Kill Purge (Immediate)
We will enforce the absolute rejection of identified toxic strategies at the generator level to stop the capital bleed.
- **Target:** `quan_engine_scalp`, `non_crypto_consensus`, `cftc_cot_commercial_signal`, `binance_smart_money`.
- **Action:** Add to `GENERATOR_HARD_KILL` in `alpha_engine/scanner.py`.

### Phase 2: Directional Label Normalization
Unified labeling is required for institutional-grade auditability.
- **Target:** `alpha_engine/advanced_strategies.py` and `alpha_engine/advanced_quant_strategies.py`.
- **Action:** Replace all `BUY` string literals with `LONG` and `SELL` with `SHORT` in signal generation logic. Update `_normalize_signal_type` in `scanner.py` to treat `LONG` as the primary key.

### Phase 3: Risk Parameter Recalibration
Adjusting SL/TP parameters to account for the volatility regimes of Tier 2 assets.
- **Target:** `alpha_engine/config.py` -> `CATEGORY_RISK`.
- **Proposed Changes:**
  - **Forex:** Widen SL to 0.8% and TP to 1.5% (done) but add ATR-based adaptive logic via `adaptive_stops.py`.
  - **Commodities:** Implement symbol-specific SL/TP to handle the wider spread of futures vs spot.
  - **Bonds:** Tighten SL to 0.5% and TP to 1.0% to reflect the lower volatility profile of yield-based instruments.

## 3. Implementation Workflow

### [Component] Alpha Engine Core

#### [MODIFY] [scanner.py](file:///e:/findtorontoevents_antigravity.ca/alpha_engine/scanner.py)
- Update `GENERATOR_HARD_KILL` set.
- Refactor `_normalize_signal_type` to prefer `LONG`/`SHORT`.

#### [MODIFY] [config.py](file:///e:/findtorontoevents_antigravity.ca/alpha_engine/config.py)
- Adjust `CATEGORY_RISK` for `forex`, `commodity`, and `bond`.
- Implement `ATR_SENSITIVITY` multipliers.

#### [MODIFY] [advanced_strategies.py](file:///e:/findtorontoevents_antigravity.ca/alpha_engine/advanced_strategies.py)
- Surgical replacement of `BUY` -> `LONG` and `SELL` -> `SHORT`.

#### [MODIFY] [advanced_quant_strategies.py](file:///e:/findtorontoevents_antigravity.ca/alpha_engine/advanced_quant_strategies.py)
- Surgical replacement of `BUY` -> `LONG` and `SELL` -> `SHORT`.

## 4. Verification Plan

### Automated Tests
- Run `tools/asset_class_edge_audit.py` to verify that active_raw signals for blacklisted strategies are zeroed.
- Run `alpha_engine/adaptive_stops.py` to generate a fresh calibration report.
- Verify JSON integrity of `closed_picks.json` using the local diagnostic script.

### Manual Verification
- Review the Audit Dashboard at `https://findtorontoevents.ca/audit/` to confirm that 'UNKNOWN' asset classes are being correctly mapped and that 'BUY' signals are no longer populating for new picks.
