# Walkforward Analysis: Methodology & Results

**Status:** Primary validation framework — 374 strategies validated, 70.6% avg WR

---

## What is Walkforward Analysis?

Walkforward analysis (WFA) performs repeated in-sample (IS) / out-of-sample (OOS) splits:
- IS period: Train strategy parameters
- OOS period: Test on unseen data
- Repeat across rolling window
- Aggregate OOS results → robust performance estimate

**Why WFA works:** Prevents overfitting, validates on live-like market regimes

---

## Implementation in findtorontoevents

```
alpha_engine/walkforward_engine.py
├── split_data(is_days=90, oos_days=30)
├── optimize_params(is_data)
├── test_oos(oos_data, params)
└── aggregate_oos_results()
```

**Window:** 90d IS / 30d OOS, rolling forward daily

---

## Results Summary (884 total strategies)

| Classification | Count | Avg WR | Avg PF | Mean Trades |
|---------------|-------|--------|--------|-------------|
| Validated (WFA) | 374 | 70.6% | 4.07 | 182 |
| Fear/Greed Variants | 102 | 58.2% | 1.85 | 89 |
| Inverse Mutations | 408 | 74.6% | 44.28 | 45 |
| **Total** | **884** | **~67%** | **~15** | — |

---

## Performance by Asset Class (WFA-validated)

Use `walkforward_results.json` → `strategies` array

```sql
SELECT asset_class,
       COUNT(*) as strategies,
       AVG(wf_is_win_rate) as avg_is_wr,
       AVG(wf_oos_win_rate) as avg_oos_wr,
       AVG(profit_factor) as avg_pf
FROM walkforward_results
WHERE evaluation_method = 'walkforward'
GROUP BY asset_class;
```

**Note:** 0 promotions to production despite 70.6% avg WR → may indicate:
- OOS/IS gap too wide (overfitting still possible)
- Execution slippage not modeled
- Capital allocation bottlenecks

---

## Success Criteria

A strategy must meet **ALL**:
1. OOS WR > 50%
2. OOS PF > 1.5
3. OOS Sharpe > 1.0
4. OOS drawdown < 15%
5. OOS trades ≥ 20 (minimum sample)
6. Stability: WR std-dev < 10% across OOS windows

---

## Known Issues

1. **Zero promotions**: Despite 374 strategies validated at >70% WR in WFA, **0 promoted** to winners_registry in last 6 months ([auto-kill audit](../09-ERROR-AUDIT/auto-kill-success-rate.md))
2. **Pipeline disconnect**: WFA → production pipeline broken
3. **Execution gap**: WFA uses ideal fills; real execution 10-30 bps worse
4. **Regime mismatch**: 90d IS window may not capture bear/bull transitions

---

## Next Steps

- Adjust IS/OOS window ratio (try 60/15 for faster regimes like crypto)
- Add transaction cost model (0.06% + slippage)
- Add regime-stratified walkforward (train on bull, test on bear separately)
- Link results to [[inverse-strategies.md]] for cross-validation
