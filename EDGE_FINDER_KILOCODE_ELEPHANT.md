# EDGE_FINDER_KILOCODE_ELEPHANT - High-Win Strategy Investigation

**Agent**: Kilo  
**Date**: 2026-04-17  
**Time**: 00:53 EDT

---

## Executive Summary

INVESTIGATED: Is there an insanely good strategy with active picks that could be widened?

**YES - FOUND:** super_signals is the elephant in the room:

| Metric | Value |
|--------|-------|
| Win Rate | **87.7%** |
| Profit Factor | **8.54** |
| Closed Trades | 168 |
| Active Picks | **26** |
| Total PnL | +321.42% |

This strategy is generating picks RIGHT NOW with extraordinary performance.

---

## Dashboard Asset Class Performance (Hard Data)

| Asset Class | WR% | PF | Trades | Status |
|------------|-----|-----|--------|--------|
| **EQUITY** | 52.0 | 1.39 | 721 | STABLE |
| CRYPTO | 46.2 | 1.15 | 18716 | STABLE |
| **BOND** | 50.0 | 1.60 | 17 | Thin sample |
| ETF | 48.4 | 0.86 | 74 | Watch |
| COMMODITY | 40.2 | 1.14 | 420 | Watch |
| FOREX | 45.0 | 0.26 | 1186 | STRESSED |

**KEY FINDING:** EQUITY is NOT less than 50% WR - its 52% WR and stable!

---

## The Insanely Good Strategy: super_signals

### What Creates These Picks?

From cross_aggregation/super_signal.py:

- CROSS_PAIR_THRESHOLD = 0.60 (60% of symbols must lean same direction)
- MIN_SYSTEM_AGREEMENT = 2 (At least 2 systems must agree per symbol)  
- MIN_SYMBOLS_FOR_SIGNAL = 4 (Need at least 4 symbols with active picks)

These require STRICT consensus - multiple systems must ALL agree.

---

## Can We Widen Entry Criteria?

1. **KEEP** MIN_SYSTEM_AGREEMENT = 2 (the secret sauce)
2. **LOWER** MIN_SYMBOLS_FOR_SIGNAL from 4 to 3 (safe, more early picks)
3. **LOWER** CROSS_PAIR_THRESHOLD from 0.60 to 0.55 (gradual relaxation)

This would increase pick volume while preserving the multi-system consensus requirement.

---

Source: audit_dashboard/data/dashboard_data.json

