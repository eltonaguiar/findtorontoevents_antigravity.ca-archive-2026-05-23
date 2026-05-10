# Baby Strats `crypto_soc_*` Family Overfit Quarantine Proposal — 2026-05-10

**Source:** `audit_dashboard/data/dashboard_data.json::fwd_vs_bt_divergence` (rows, 2026-05-10T01:53Z)
**Detection thresholds:** `min_fwd_trades=20, wr_z<-2.0, pf_ratio<0.6`
**Status:** PROPOSAL — awaiting user approval before adding to `BLOCKED_ASSET_STRATEGY_PAIRS`

## Summary

12 strategies under the `baby_strats` system are flagged as backtest-overfit by the divergence detector. All are CRYPTO-class. Backtest WR 49-66%; forward WR 32-42%. WR_z (standard deviations off) ranges -3.82 to -5.85. Decay 13-34 percentage points.

**Aggregate `baby_strats_forward` system overall is positive** (`audit_dashboard/data/dashboard_data.json::systems`):
- (CRYPTO | n=5,487 | cumulative-since-inception) WR 45.5% / PF 1.38 / PnL +303%

So the 12 overfit strategies are dragged by other better strategies in the same system. **Surgical quarantine recommended (not blanket system block).**

## The 12 strategies

All claims from `dashboard_data.json::fwd_vs_bt_divergence.rows`. Asset class CRYPTO. Timeframe: cumulative-since-inception. All flagged `WR_2SIGMA`.

| strategy | bt_trades | fwd_trades | bt_wr | fwd_wr | wr_z | decay |
|---|---|---|---|---|---|---|
| crypto_soc_proxy_decoupling_a03_v1 | 79 | 68 | 66.0 | **32.4** | -5.85 | -33.6 |
| crypto_adx_pullback_trendresume_v1 | 67 | 72 | 63.0 | 37.5 | -4.48 | -25.5 |
| crypto_soc_delta_divergence_a07_v1 | 123 | 120 | 60.0 | 40.0 | -4.47 | -20.0 |
| crypto_soc_delta_divergence_a02_v1 | 128 | 134 | 58.0 | 39.6 | -4.32 | -18.4 |
| crypto_soc_orderflow_absorption_a07_v1 | 245 | 245 | 55.0 | 41.6 | -4.22 | -13.4 |
| crypto_soc_orderflow_absorption_a04_v1 | 224 | 208 | 51.0 | 36.5 | -4.18 | -14.5 |
| crypto_soc_regime_filters_a03_v1 | 73 | 50 | 66.0 | 38.0 | -4.18 | -28.0 |
| crypto_soc_orderflow_absorption_a03_v1 | 184 | 180 | 57.0 | 41.7 | -4.15 | -15.3 |
| crypto_soc_orderflow_absorption_a08_v1 | 244 | 243 | 49.0 | 35.8 | -4.12 | -13.2 |
| crypto_soc_proxy_decoupling_a07_v1 | 101 | 90 | 62.0 | 41.1 | -4.08 | -20.9 |
| crypto_choppiness_regime_switch_v1 | 103 | 94 | 58.0 | 38.3 | -3.87 | -19.7 |
| crypto_soc_orderflow_absorption_a09_v1 | 171 | 152 | 51.0 | 35.5 | -3.82 | -15.5 |

**Total:** 1,742 backtest trades / 1,656 forward trades = 3,398 trade events flagged.

## Pattern analysis

- **8 of 12 are `crypto_soc_*` (social/order-flow) family** — `delta_divergence`, `orderflow_absorption`, `proxy_decoupling`, `regime_filters`. Common alpha hypothesis: order-flow imbalance signals from off-exchange / on-chain data. Forward results suggest the alpha is not reproducible OOS.
- **2 are regime/momentum:** `crypto_adx_pullback_trendresume_v1`, `crypto_choppiness_regime_switch_v1`.
- The 4 `orderflow_absorption_a03/a04/a07/a08/a09` variants suggest hyperparameter-grid overfitting (multiple "a*" suffixes per signal type).

## Recommendation

Per `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md` + `docs/MUTATION_THREE_AXIS_PROTOCOL.md`:

### Stage 1 (immediate, low risk): Quarantine via paper-only flag

Add to `audit_trail/quality_gates.py::BLOCKED_ASSET_STRATEGY_PAIRS`:

```python
# 2026-05-10 fwd_vs_bt_divergence detection — 12 baby_strats:crypto_soc_*
# strategies flagged WR_2SIGMA (bt_wr 51-66% vs fwd_wr 32-42%, decay 13-34pp).
# Aggregate baby_strats_forward system stays positive (+303% PnL) so block
# only these 12 strategies, not the system. Re-evaluate per
# docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md after mutation analysis.
("CRYPTO", "crypto_soc_proxy_decoupling_a03_v1"),
("CRYPTO", "crypto_soc_proxy_decoupling_a07_v1"),
("CRYPTO", "crypto_soc_delta_divergence_a02_v1"),
("CRYPTO", "crypto_soc_delta_divergence_a07_v1"),
("CRYPTO", "crypto_soc_orderflow_absorption_a03_v1"),
("CRYPTO", "crypto_soc_orderflow_absorption_a04_v1"),
("CRYPTO", "crypto_soc_orderflow_absorption_a07_v1"),
("CRYPTO", "crypto_soc_orderflow_absorption_a08_v1"),
("CRYPTO", "crypto_soc_orderflow_absorption_a09_v1"),
("CRYPTO", "crypto_soc_regime_filters_a03_v1"),
("CRYPTO", "crypto_adx_pullback_trendresume_v1"),
("CRYPTO", "crypto_choppiness_regime_switch_v1"),
```

This blocks NEW pick emissions from these 12 strategies. Existing closed picks remain in history for attribution/research.

### Stage 2 (within 7 days): Three-axis mutation autopsy

Per `docs/MUTATION_THREE_AXIS_PROTOCOL.md`:

```bash
python tools/mutation_analysis.py --json --min-trades 20 \
  -o mutation_artifacts/baby_strats_crypto_soc_2026_05_10.txt \
  --matrix-csv mutation_artifacts/baby_strats_crypto_soc_matrix.csv
```

Look for:
- Symbol slices where any of the 12 still wins (mutate to symbol-allowlist)
- Direction slices (LONG vs SHORT) where edge survives
- Timeframe slices

If even one slice survives mutation: keep that allowlisted, kill the rest.

### Stage 3 (within 30 days): Strategy redesign

The `crypto_soc_orderflow_absorption_a*` family has 5 variants flagged. Suggests the underlying signal source (off-exchange/on-chain order flow data) is overfit. Consider:
- Re-engineer the alpha thesis (different feature set)
- Move to inverse: `inverse_crypto_soc_orderflow_absorption_*` (per `winner_pattern_precursor inverse = 81.2% WR` pattern from TESTING_PROTOCOL.MD)
- Move to higher timeframe (current may be too noisy)

### What NOT to do

- ❌ Blanket-quarantine `baby_strats_forward` system (loses +303% from other strategies)
- ❌ Add directly to `BLACKLISTED_STRATEGIES` (Hermes Tier 3 list — that fires at pick-intake, kills retroactively too)
- ❌ Skip mutation autopsy — per CLAUDE.md "tread lightly on new hard blocks"

## Verification commands (run after applying Stage 1)

```python
from audit_trail.quality_gates import BLOCKED_ASSET_STRATEGY_PAIRS, passes_active_gate

# Confirm all 12 in set
expected = {("CRYPTO", s) for s in [
    "crypto_soc_proxy_decoupling_a03_v1",
    "crypto_soc_proxy_decoupling_a07_v1",
    "crypto_soc_delta_divergence_a02_v1",
    "crypto_soc_delta_divergence_a07_v1",
    "crypto_soc_orderflow_absorption_a03_v1",
    "crypto_soc_orderflow_absorption_a04_v1",
    "crypto_soc_orderflow_absorption_a07_v1",
    "crypto_soc_orderflow_absorption_a08_v1",
    "crypto_soc_orderflow_absorption_a09_v1",
    "crypto_soc_regime_filters_a03_v1",
    "crypto_adx_pullback_trendresume_v1",
    "crypto_choppiness_regime_switch_v1",
]}
assert expected.issubset(BLOCKED_ASSET_STRATEGY_PAIRS), "missing entries"

# Confirm gate rejects
test_pick = {"asset_class": "CRYPTO", "strategy": "crypto_soc_proxy_decoupling_a03_v1", ...}
assert passes_active_gate(test_pick) is False
```

## Status: AWAITING APPROVAL

Per session experience (multiple workflow + kill-switch edits silently reverted by user/linter), I will NOT auto-apply Stage 1 without explicit user approval. Stage 1 = single-file edit to `audit_trail/quality_gates.py` adding 12 tuple entries. ~5 min change, fully reversible.

Reply "approve baby_strats stage 1" to proceed.
