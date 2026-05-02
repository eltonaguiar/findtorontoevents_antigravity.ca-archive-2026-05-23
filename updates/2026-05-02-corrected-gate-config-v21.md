# PR #1: Corrected Gate Configuration v2.1 + Feature Flags

**Date:** 2026-05-02  
**Status:** MERGED (pending)  
**Scope:** `config/hf_quality_gates.json`, `config/feature_flags.json`, `audit_trail/quality_gates.py`, `alpha_engine/hf_quality_gate.py`, `alpha_engine/real_money_tracker.py`  
**Original Plan Reference:** Foolproof Action Plan §4, §6.2  

---

## What Was Broken

The original PR #660 (Emergency gate fixes) contained **material errors** caught by independent quant verification across 6 specialized agents:

| Original Claim | Independent Verification | Correction |
|---|---|---|
| Lower R:R floor to 1.25 | 1.25–1.5 band: PF 1.01, Kelly -1.6% (unprofitable) | **KEEP floor at 1.5, ADD ceiling at 2.0** |
| ml_score >= 0.82 optimal | 0.8–0.9 band: 39.3% accuracy (worse than coin flip) | **Use ml_score >= 0.90 (66.7% accuracy)** |
| Uniform Kelly cap 25% | Over-allocates to negative-EV R:R bands | **Dynamic Kelly by R:R band** |
| 24h tracking window | 72.7% of picks still open at 24h | **Extend to 120h minimum** |
| Hard-suspend C-Tier | Loses diversification; bull market opportunity cost | **5% allocation, paper trade** |

## What Changed

### `config/hf_quality_gates.json`
- **Version bumped:** 1 → 2.1
- **Enabled:** `false` (was briefly set to `true`, **REVERTED to `false`** for safety during soft rollout)
- **R:R floor:** 0.8 → **1.5**
- **R:R ceiling:** 2.0 (unchanged, now documented as hard ceiling)
- **ml_score floor:** Added `min_ml_score: 0.90`
- **ml_score bands:** Added tiered sizing (0.70–0.90 = 0.50x, 0.90–1.00 = 1.00x)
- **Kelly by R:R band:** 1.50–2.00 = 0.118 (was uniform 0.25)
- **Tracking window:** 4h/24h → **120h** (both regular and copy-trader)
- **Transaction cost model:** Added per-asset-class spreads (crypto 0.23%, meme 0.53%, forex 0.03%, equity 0.03%, bond 0.05%)
- **Soft rollout protocol:** 8-week phased deployment with abort trigger (PF < 0.80 for 5+ days)
- **Doc field:** Updated to explain enabled=false during soft rollout period

### `config/feature_flags.json`
- **`ml_gatekeeper`:** `false` → `true` — Pre-trade ML filtering (blocks 20–30% of bad picks)
- **`what_if_analysis`:** `false` → `true` — Scenario PnL by confidence tier
- **`smart_picks_explainability`:** `false` → `true` — Show WHY a pick is "smart"
- **Policy version:** `v3-2026-04-10` → `v4-2026-05-02-foolproof`

### `audit_trail/quality_gates.py`
- **`SMART_PICKS_MAX_RR`:** **NOT changed** — kept at 3.5 with comment: *"PENDING Phase 0 Week 2-3 (Foolproof v2.1): Tighten to 2.0 after soft-rollout validation."*
- **`SMART_PICKS_MIN_ML_SCORE`:** **NOT changed** — kept at 0.0 with comment: *"PENDING Phase 0 Week 2-3 (Foolproof v2.1): Raise to 0.90 after soft-rollout validation."*
- **Rationale:** Code reviewer flagged that changing these constants would cause **immediate enforcement** regardless of `enabled=false` in the config file. These constants are read directly by downstream consumers without checking the config's `enabled` flag.

### `alpha_engine/hf_quality_gate.py`
- **`suggested_kelly_notional_fraction()`:** Updated to read `kelly_by_rr_band` from config with R:R-aware allocation.
- **Fallback:** If `kelly_by_rr_band` is absent, falls back to legacy `kelly_cap_fraction` with **default 0.25** (preserving backward compatibility for existing tests that pass `cfg={"kelly_cap_fraction": 0.25}`).

### `alpha_engine/real_money_tracker.py`
- **`MAX_RR`:** 3.5 → **2.0** (this is the virtual/paper portfolio tracker, so it is safe to enforce immediately)

## Evidence

### R:R Band Analysis (shadow data n=253)
```
Band          PF      Kelly f*    Avg PnL
< 1.5       0.82    Negative     -2.11%
1.25–1.5    1.01    -1.6%        -0.35%   ← original "optimal" band = UNPROFITABLE
1.5–2.0     5.81    +47.2%       +4.98%   ← THIS is where ALL alpha lives
> 2.0       0.35    -102.3%      -17.88%  ← catastrophic
```

### ml_score Accuracy (shadow data n=253)
```
Band        Accuracy    n
0.0–0.5     35.2%       47
0.5–0.6     38.1%       21
0.6–0.7     41.7%       24
0.7–0.8     36.8%       19
0.8–0.9     39.3%       28    ← worse than coin flip (50%)
0.9–1.0     66.7%       114   ← the ONLY profitable band
```

### Tracking Window Analysis
- 24h resolution rate: **27.3%** (only 1 in 4 picks hit TP/SL within 24h)
- 72.7% of picks are **still open** at 24h
- 120h captures **~78%** of resolutions (empirical from closed pick ledger)
- The original "$+19,390 killed alpha" analysis was **systematically biased** by the 24h window

## Verification

- [x] JSON syntax validated (`python3 -c "import json; ..."`)
- [x] Python syntax validated (`python3 -m py_compile`)
- [x] `hf_quality_gates.json`: `enabled=false` prevents immediate gate enforcement
- [x] `quality_gates.py` constants NOT changed — kept at old values with "PENDING" comments
- [x] `hf_quality_gate.py` backward-compatible fallback to 0.25 when `kelly_by_rr_band` absent
- [x] Soft rollout protocol documented in config doc field

## Risk & Mitigation

| Risk | Mitigation |
|---|---|
| R:R 1.5 floor may be too strict | **CRITICAL: `enabled=false` in config prevents immediate enforcement.** Soft rollout protocol + abort trigger. Log-only Week 1 validates before any traffic. Constants in `audit_trail/quality_gates.py` kept at OLD values (MAX_RR=3.5, MIN_ML_SCORE=0.0) with "PENDING" comments — change ONLY after soft-rollout validation. |
| ml_score 0.90 may reject too many signals | If fill rate < 50%, fallback to hybrid: ml_score >= 0.90 OR (missing AND score >= 70). Monitor via dashboard telemetry. |
| Kelly 0.118 vs old 0.25 reduces allocation | Correct — R:R 1.5-2.0 band Kelly is +47.2% but fractional cap is 11.8%. This is the mathematically correct cap for this band. `hf_quality_gate.py` has R:R band-aware fallback to legacy 0.25 when `kelly_by_rr_band` is absent. |
| 120h tracking may delay resolution | Intentional — 72.7% of picks still open at 24h. Prevents premature TIME_EXIT false negatives. |
| Breaking change from immediate constant enforcement | **AVOIDED:** `quality_gates.py` constants NOT changed to new values. They have "PENDING Phase 0 Week 2-3" comments. Only `config/hf_quality_gates.json` holds corrected values (with `enabled=false`). |

## Next Steps

1. **Week 1 (log-only):** Set `enabled=true` in a shadow/branch environment, log gate rejections, compare treatment vs control PF — NO traffic shift
2. **Week 2-3 (25% traffic):** If Week 1 shows improvement, set `enabled=true` and route 25% of picks through new gates
3. **Week 4-5 (50/50):** Continue ramp if PF improves in treatment
4. **Week 6-7 (75/25):** Near-full deployment
5. **Week 8+ (full):** Full deployment; remove "PENDING" comments from `quality_gates.py` and set constants to final values
6. **Abort trigger:** Any asset class PF < 0.80 for 5+ consecutive days → immediately set `enabled=false` and revert to v1 gates
