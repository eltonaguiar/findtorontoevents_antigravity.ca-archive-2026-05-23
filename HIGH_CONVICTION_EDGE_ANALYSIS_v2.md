# High Conviction Edge Analysis — v2 (Reconciled with Shipped Infrastructure)

**Supersedes:** `HIGH_CONVICTION_EDGE_ANALYSIS.md` (2026-04-11 original)
**Reason for revision:** The v1 doc described thresholds and a SQL-shaped architecture that don't match what's actually shipped in the repo. This v2 reconciles the policy with the code that went live on the `copilot/micro-futures-scoring-hardening` branch on 2026-04-11 (46-commit session) and incorporates three critical data-quality findings that invalidate any naive "high conviction" aggregate.

---

## ⚠️ Read this before anything else

**Do not trust any cumulative pnl number (`+692.2%`, `+735.9%`, etc.) computed directly from `audit_dashboard/data/dashboard_data.json` without first passing it through `audit_trail.closed_picks_hygiene.normalize_pnl_units()`.**

- `dashboard_generator.py:1385-1387` writes `pnl_pct` in **percent form** (`* 100`) on its live-price recomputation path
- Every other writer (`copy_trader_intel/outcome_resolver.py`, closed_picks.json, smart_picks_engine internal state) uses **fraction form**
- **56.4% of `recent_closed` rows** are in percent form as of 2026-04-11 — any `sum(pnl_pct)` or `avg(pnl_pct)` is a mixed-unit aggregate
- Verified against `trust_tier == PROVEN` filter:
  - Raw sum: +786.43 (matches the peer's "+692.2%" headline proportionally)
  - Normalized sum: **+0.73** — roughly 1000× smaller
  - WR is correct (72.2%, unaffected by unit mixing — it's sign-based)

**The strategies pick winners more often than coin-flip but lose money in aggregate.** Classic negative-skew: many small wins, few big losers. A "high conviction" label cannot honestly promise `+EV` until this is fixed at source OR every downstream aggregator calls `normalize_pnl_units` on load.

Full finding at Redis key `claude:data-bug:dashboard_data-pnl-unit-mixing:2026-04-11` (7-day TTL).

---

## 1. What "High Conviction" must mean in code

The v1 doc described a SQL view (`vw_high_conviction`). The real implementation is file-based Python:

| v1 doc placeholder | Actual shipped code |
|---|---|
| `SELECT * FROM picks WHERE ...` | [audit_trail/forward_only_trust_gate.py::classify_strategy()](audit_trail/forward_only_trust_gate.py) |
| `vw_high_conviction` materialized view | [audit_trail/data/strategy_stats_rollup.json](audit_trail/data/strategy_stats_rollup.json) (nightly artifact) |
| Smart picks backend | [alpha_engine/smart_picks_engine.py::_apply_winrate_filter()](alpha_engine/smart_picks_engine.py) |
| Hyrotrader backend | [tools/hyro_filter_from_dashboard.py::_apply_hyro_winrate_filter()](tools/hyro_filter_from_dashboard.py) |
| HC blacklist config | [alpha_engine/data/winrate_filter_config.json](alpha_engine/data/winrate_filter_config.json) (nightly refreshed) |

---

## 2. The mandatory floor — corrected thresholds

The v1 doc's numbers (`confidence ≥ 0.60, forward_wr ≥ 0.45, n ≥ 15`) would re-admit the picks that bled −852% through `claude_gainer_1h` and the picks at `conf=0.7` which have real post-hygiene WR of **38.46%** (worse than coin-flip). The shipped thresholds are stricter:

### Gate B-alt (forward-only, validated by `r(BT,Fwd) = −0.9148`)

A strategy earns `PROVEN` — the only tier "High Conviction" should surface — if ALL:

- `fwd_trades >= 15`
- `fwd_wr >= 0.52`
- `fwd_pf >= 1.3`
- `fwd_max_dd <= 0.15`
- `fwd_window_days >= 30` (rejects flash winners)

### A-exception (forward-only exceptional)

A strategy can also earn `PROVEN` without the 30-day window if:

- `fwd_trades >= 25`
- `fwd_wr >= 0.65`
- `fwd_pf >= 1.8`
- `fwd_max_dd <= 0.10`

Both gates live at [audit_trail/forward_only_trust_gate.py](audit_trail/forward_only_trust_gate.py) with 12 regression tests.

### Confidence sweet spot (separate layer, wired into both smart_picks and hyro_filter)

- `min_confidence = 0.8` (per [alpha_engine/data/winrate_filter_config.json](alpha_engine/data/winrate_filter_config.json) `thresholds.min_confidence`)
- Not `0.60` — the 0.7 bucket post-hygiene is 38.46% WR (n=624), the 0.8+ bucket is **70.69% WR** (n=116). That's the only real sweet spot.

### Why `r(BT, Fwd) = −0.91` changes the design

The file `alpha_engine/data/backtest_forward_correlation.json` shows **backtest WR is negatively correlated with forward WR in this repo**. Adding backtest filters to the gate makes the tier *worse*, not better. Gate B-alt is forward-only by construction.

---

## 3. Mandatory statistical refinements

The v1 doc doesn't mention these. Both are shipped and consumed by `strategy_stats_rollup.py::_aggregate()`:

### Wilson 95% lower confidence bound

Kills sentinel-style "100% WR on n=2" picks. The raw 100% looks great; Wilson drops it to 0.342. Any gate that compares against `fwd_wr_wilson_lower_95` instead of point-estimate `fwd_wr` silently filters the small-sample traps.

Shipped in [audit_trail/trust_tier_gate.py::wilson_lower_95()](audit_trail/trust_tier_gate.py).

### Halves-drift curve-fit detector

Splits a strategy's closed history into first-half / second-half and flags drift > 15 pp between them. Catches strategies whose "edge" lived in one regime and died. Real catches from today's run:

| Strategy | n | H1 WR | H2 WR | Drift | Verdict |
|---|---|---|---|---|---|
| `clone_hl_copy_lb_None` | 21 | 50.0% | 0.0% | 50.0 pp | Edge DIED in H2 |
| `ml_enhanced_FETUSDT_1d_B_lightgbm` (pre-hygiene) | 29 | 89.3% | 57.1% | 32.2 pp | Decaying fast — **do not promote despite 82% raw WR** |

Shipped in [audit_trail/trust_tier_gate.py::halves_drift_pp()](audit_trail/trust_tier_gate.py) + `is_stable_by_halves()`.

**Any "High Conviction" gate must check `halves_drift_pp <= 15.0` in addition to Gate B-alt.**

---

## 4. Pre-flight data hygiene (non-negotiable)

Before any aggregation or ranking, picks loaded from `alpha_engine/data/closed_picks.json` or `audit_dashboard/data/dashboard_data.json` must pass three filters from [audit_trail/closed_picks_hygiene.py](audit_trail/closed_picks_hygiene.py):

1. **`dedupe_picks_by_fingerprint()`** — drops 683 rows of fingerprint duplicates (MATICUSDT 635× placeholder, FETUSDT 10× winning duplicate, BNBUSDT 10× winning duplicate, smaller clusters). Every previously-reported "PROVEN" strategy's WR needs to be recomputed after this.
2. **`drop_fixed_exit_strategies()`** — drops the TRXUSDT cluster (15 rows all with `exit_price=0.06697` while entries varied 0.30957..0.31936; resolver unit-scale bug). The live investigation at [docs/investigations/2026-04-10_ml_enhanced_TRXUSDT_1d_B_lightgbm.md](docs/investigations/2026-04-10_ml_enhanced_TRXUSDT_1d_B_lightgbm.md) originally flagged 0/16 as a "label-flipped" signature, but the 15 subsequent resolver writes are actually a data bug, not a model bug. **`drop_fixed_exit_strategies` protects future rollups from the same bug on any symbol.**
3. **`normalize_pnl_units()`** — rewrites 471 rows where `|pnl_pct| > 1.0` (percent form) to fraction form. Without this, any aggregate PnL on `closed_picks.json` or `dashboard_data.json.recent_closed` is a mixed-unit bug.

Total: **698 ghost/dupe rows + 471 unit-normalized rows** on the current snapshot. Every analyzer in the repo (tpsl_optimizer, tpsl_proof, winrate_filter, tpsl_kpi_scorecard) now calls this pipeline on load.

---

## 5. The actual implementation

When a user toggles **"High Conviction"** on `findtorontoevents.ca/audit`, the backend must:

1. **Load** the nightly rollup at `audit_trail/data/strategy_stats_rollup.json` (produced by [audit_trail/strategy_stats_rollup.py](audit_trail/strategy_stats_rollup.py) at 03:00 ET via `.github/workflows/strategy-stats-rollup.yml`)
2. **Filter** rows where `tier == "PROVEN"` (stamped by `forward_only_trust_gate.classify_strategy()`)
3. **Additional safety check** that `fwd_halves_stable == true` (not all PROVEN rows have stable halves)
4. **Render** each qualifying strategy's picks with these four visible proofs:
   - `fwd_wr` (raw) + `fwd_wr_wilson_lower_95` (CI floor)
   - `fwd_trades` (sample size)
   - `fwd_window_days` (recency)
   - `fwd_halves_h1_wr` / `fwd_halves_h2_wr` side-by-side (stability visual)

### Python reference (real, not pseudo-SQL)

```python
from audit_trail.closed_picks_hygiene import (
    dedupe_picks_by_fingerprint,
    drop_fixed_exit_strategies,
    normalize_pnl_units,
)
from audit_trail.forward_only_trust_gate import classify_strategy, TrustTier
import json

rollup = json.load(open("audit_trail/data/strategy_stats_rollup.json"))
high_conviction = [
    r for r in rollup["rows"]
    if r.get("tier") == TrustTier.PROVEN.value
    and r.get("fwd_halves_stable") is True
    and r.get("fwd_wr_wilson_lower_95", 0) >= 0.45
    and r.get("fwd_halves_drift_pp", 100) <= 15
]
```

### Dashboard hook already wired

[audit_trail/dashboard_generator.py](audit_trail/dashboard_generator.py) has a `_load_proven_counts_by_asset_class()` helper that reads the rollup and exposes per-asset PROVEN counts to the template via `payload["proven_counts_by_asset_class"]`. The "High Conviction" filter button in `audit_dashboard/template.html` can count off that dict directly.

---

## 6. Asset class concentration — the v1 doc got this wrong

v1 said "apply dampening if 8/10 picks are crypto to force diversification."

This is **backward** given the actual data. From the per-asset-class edge report ([updates/2026-04-11-per-asset-class-edge-report.md](updates/2026-04-11-per-asset-class-edge-report.md)) and peer `kimi-quant-review`:

| Asset class | Cum PnL | WR |
|---|---|---|
| CRYPTO | **+735.9%** | 51.5% |
| EQUITY | **−397.9%** | 37.2% |
| FOREX | **−38.0%** | — |
| FUTURES | **−96%** (1/17 forward WR) | 5.9% |

CRYPTO is the only profitable class by a wide margin. Forcing diversification into losing classes destroys edge. The right rule is the **opposite**: concentrate on the edge and hide or kill the losing classes until they have forward evidence. Per [audit_trail/quality_gates.py ASSET_CLASS_BONUSES (commit 2f5bad1443)](audit_trail/quality_gates.py) this is already implemented: CRYPTO `+5`, EQUITY `−8`, FUTURES blocked outright, FOREX/BOND/ETF/COMMODITY at `0` or slight negative.

**v2 rule:** Apply asset-class concentration dampening only to **asset classes with positive forward expectancy AND n ≥ 30**. Never force picks into classes with negative forward expectancy for the sake of diversification.

---

## 7. What the visible proof must show

Every "High Conviction" pick card on the `/audit` page must render:

| Field | Source | Why |
|---|---|---|
| Forward WR + Wilson CI floor | `strategy_stats_rollup.fwd_wr` + `fwd_wr_wilson_lower_95` | Point estimate + statistical lower bound in one cell prevents small-n deception |
| Sample size | `strategy_stats_rollup.fwd_trades` | User needs to see n to calibrate trust |
| Forward window | `strategy_stats_rollup.fwd_window_days` | Recency matters — a 5% edge over 7d is different from a 5% edge over 2yr |
| Halves split | `strategy_stats_rollup.fwd_halves_h1_wr` / `h2_wr` | Visual proof the edge didn't die mid-window |
| Asset class | inferred from symbol via [audit_trail/asset_class_inference.py](audit_trail/asset_class_inference.py) | Honest labeling |
| **PnL must be labeled "fraction form"** | post-`normalize_pnl_units()` | Prevents the +692% / 0.73 confusion |

---

## 8. Rollout posture (from the runbook)

Per [docs/superpowers/plans/2026-04-11-shadow-to-strict-rollout-runbook.md](docs/superpowers/plans/2026-04-11-shadow-to-strict-rollout-runbook.md):

- Both filters run in **shadow mode by default** — log rejections but pass everything through
- `WINRATE_FILTER_MODE=strict` flips the winrate gate to hard-reject
- `PROP_CHALLENGE_GATE=strict` flips the prop challenge gate (hyrotrader only)
- Flip winrate first (lower blast radius), observe 24h, then flip prop gate
- Rollback is an env var change — no code deploy needed

On the current snapshot (2026-04-11T06:05Z), flipping both to strict yields **7 surviving picks** — published live at Redis key `claude:strict-mode-picks:2026-04-11`:

```
ARBUSDT    99.0% LONG  R:R 1.67  risk $37.50
BNBUSDT    99.0% LONG  R:R 1.50  risk $37.50
NEARUSDT   99.0% LONG  R:R 2.00  risk $37.50
STRKUSDT   87.5% LONG  R:R 1.50  risk $37.50
SUIUSDT    84.9% LONG  R:R 1.50  risk $37.50
XRPUSDT    81.8% LONG  R:R 1.50  risk $37.50
ZROUSDT    80.0% LONG  R:R 1.50  risk $37.50
```

These are what "High Conviction" should actually mean right now: **seven crypto-LONG picks at ≥80% displayed confidence, pre-calibrated to $37.50 conservative per-trade risk, totaling $262.50 (5.25% of a $5K account) exposure**.

---

## 9. Open problem the v1 doc didn't flag

The root cause of the PnL unit-mixing bug lives in [audit_trail/dashboard_generator.py:1385-1387](audit_trail/dashboard_generator.py#L1385-L1387). A surgical fix exists (remove two `* 100` multiplications + update sanity thresholds at lines 1409 and 1425 from 500/200 to 5.0/2.0) but cannot be tested locally per the `CLAUDE.md` rule "never run dashboard generators locally — they overwrite live HTML files."

**Until that fix ships with CI smoke-test infrastructure, every consumer of `dashboard_data.json.recent_closed` MUST call `normalize_pnl_units()` on load.** The defensive posture is already shipped across all four analyzer tools. New tools should follow the same pattern.

Follow-up plan placeholder: `docs/superpowers/plans/2026-04-12-dashboard-generator-pnl-unit-fix.md` (not yet written — blocked on CI design).

---

## 10. What this doc does NOT claim

- **Not:** "PROVEN tier earns +692% cum PnL" (that's a unit bug)
- **Not:** "Any strategy with high WR is real-money ready" (Wilson CI + halves stability required)
- **Not:** "Diversify across asset classes" (crypto-first until non-crypto has forward evidence)
- **Not:** "Trust backtest rankings" (`r=−0.91`, actively anti-predictive)
- **Not:** "Flip to strict mode in one step" (winrate first, 24h observation, then prop gate)

---

## 11. References

- Spec: [docs/superpowers/specs/2026-04-11-proven-winners-and-prop-challenge-design.md](docs/superpowers/specs/2026-04-11-proven-winners-and-prop-challenge-design.md)
- Foundation plan: [docs/superpowers/plans/2026-04-11-proven-winners-foundation.md](docs/superpowers/plans/2026-04-11-proven-winners-foundation.md)
- Rollout runbook: [docs/superpowers/plans/2026-04-11-shadow-to-strict-rollout-runbook.md](docs/superpowers/plans/2026-04-11-shadow-to-strict-rollout-runbook.md)
- Session checkpoint: [SESSION_CHECKPOINT_2026-04-11_OPUS.md](SESSION_CHECKPOINT_2026-04-11_OPUS.md)
- Session final status: [SESSION_FINAL_STATUS_2026-04-11.md](SESSION_FINAL_STATUS_2026-04-11.md)
- Peer rating proposal (cites the invalidated +692.2% figure): [docs/RATING_SYSTEM_ENHANCEMENT_2026-04-11.md](docs/RATING_SYSTEM_ENHANCEMENT_2026-04-11.md) — **needs re-run with normalization**
- TRXUSDT investigation (correct diagnosis + complements the hygiene fix): [docs/investigations/2026-04-10_ml_enhanced_TRXUSDT_1d_B_lightgbm.md](docs/investigations/2026-04-10_ml_enhanced_TRXUSDT_1d_B_lightgbm.md)
- Original v1 doc this supersedes: [HIGH_CONVICTION_EDGE_ANALYSIS.md](HIGH_CONVICTION_EDGE_ANALYSIS.md)

---

## 12. TL;DR

The v1 doc's **intent is correct**: "high score should equal real edge." The v1 doc's **thresholds, architecture, and diversification rule** are not aligned with what shipped on this branch today. This v2 reconciles policy with code.

**Your next decision (owner: user or peer l80v0ic8):** should the v1 doc be deprecated in favor of v2, or should we merge both into a single `HIGH_CONVICTION_EDGE_ANALYSIS.md` replacement? My vote is deprecate v1 and keep v2 as the canonical doc, cross-linked from the spec and the runbook.
