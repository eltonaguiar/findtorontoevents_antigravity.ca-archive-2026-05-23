# Forward-Only Edge Audit — 2026-04-30

**PR:** `feat/forward-edge-audit-2026-04-30`
**Queue item:** B16 — Forward-only edge audit + per-strategy capacity report (daily honest readout)
**Risk:** LOW (read-only analytics; no scoring/gating changes)

## What changed

### New: `tools/forward_edge_audit.py`

Implements the "daily honest readout" the operator requested: *"if I put real money
in there, would I have made a profit?"*

For every strategy with **n ≥ 10** closed picks in
`audit_trail/data/universal_resolved_picks.json`, the tool computes:

| Metric | Description |
|--------|-------------|
| Paper WR | Raw win rate from resolved picks |
| Wilson 95% lb | Lower bound on WR at 95% confidence — catches small-sample inflation |
| Paper ΣPnL | Sum of `pnl_pct` values (paper gross) |
| After-cost ΣPnL | Paper ΣPnL minus class-specific bps per trade (see below) |
| Top-3 concentration | Share of n held by top-3 symbols (flags single-symbol strategies) |
| Picks/week | Observed capacity based on date span |
| Survives | `after_cost_sum > 0 AND wilson_lb_pct ≥ 50%` |

**Transaction cost config:** `tools/data/transaction_costs.json`
- CRYPTO: 30bp, EQUITY: 10bp, FOREX: 8bp, COMMODITY: 15bp, BOND: 5bp, ETF: 10bp

### New: `tools/data/transaction_costs.json`

Operator-tunable per-class basis-point config. Referenced by `forward_edge_audit.py`
and will be reused by B17 (HC button after-cost gating).

### Updated: `audit_trail/dashboard_generator.py`

Added `picks.forward_edge_audit` payload key that loads the artifact JSON:
```python
"forward_edge_audit": _safe_json(ROOT / "tools" / "data" / "forward_edge_audit_latest.json") or {},
```
This wires the tool output into the `/audit` dashboard payload so the B17 panel
can render it without re-computing.

### New: `tests/test_forward_edge_audit.py`

27 unit tests covering:
- Wilson lower bound math (cross-validated range check)
- `profit_factor` edge cases
- `_infer_asset_class` symbol pattern + ss_map precedence
- Cost deduction math (EQUITY 10bp, CRYPTO 30bp)
- Symbol concentration calculation
- Picks/week capacity with 7-day minimum window
- `survives_after_cost` gating logic
- Full CLI `run()` end-to-end with tmp_path
- JSON artifact schema validation

## Empirical findings (2026-04-30 run)

**54 strategies with n≥10. 6 after-cost survivors (all CRYPTO):**

| Strategy | n | WR | Wilson lb | AC ΣPnL | Picks/wk |
|---|---:|---:|---:|---:|---:|
| Multi-Timeframe Trend Alignment | 51 | 82.4% | 69.7% | +116.7% | 23.6 |
| Extreme Fear Contrarian Buy | 65 | 69.2% | 57.2% | +100.4% | 21.3 |
| MeanReversionBB | 111 | 59.5% | 50.2% | +59.5% | 12.6 |
| VWAP Deviation Scalp | 17 | 94.1% | 73.0% | +49.9% | 17.0 |
| AuditEnsemble_LONG | 19 | 89.5% | 68.6% | +46.8% | 15.6 |
| basket_corr_gate_mut | 14 | 92.9% | 68.5% | +25.4% | 14.0 |

**Key honest readout:** Only CRYPTO strategies survive after realistic transaction costs
+ Wilson lower-bound gating on n≥10. EQUITY's `rs-breakout-scout` and
`st_fear_greed_contrarian` both have Wilson lb < 50% at their current sample size —
the edge is real but statistically narrow. This is the B16-motivated answer to
*"would I have made money?"*

## Wire-Up Rule compliance

`picks.forward_edge_audit` in `dashboard_generator.py` is the production caller.
The panel rendering is deferred to B17 (separate PR) with an explicit wiring plan.

## Prereqs

- B12 (source-liveness watchdog) listed as a soft prereq for "stale cache caveat";
  the tool notes in its output that `strategy_promotion_log.json` is absent and
  all picks are treated as forward-tested. No hard dependency.

## Next steps

- B17: HC button audit + after-cost gating — consumes `picks.forward_edge_audit`
  to add `after_cost_net_per_trade` + `wilson_lb_wr` fields to each active pick
  and render the "Honest Readout" panel.
- Add a cron step running `forward_edge_audit.py` before dashboard regen (part of B17).
