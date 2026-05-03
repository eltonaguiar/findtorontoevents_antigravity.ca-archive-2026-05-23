# B18 — Shadow-mode auto-promotion for zero-closed-history strategies (2026-05-03)

**Queue item:** B18 from `reports/REMAINING_ACTION_ITEMS_2026_04_30.md` (Order 34)  
**Branch:** `feat/b18-shadow-promote-2026-05-03`  
**Risk:** MEDIUM — default-OFF behind `SHADOW_MODE_AUTO_PROMOTE_ENABLED=1`  
**Prereqs:** B16 ✅ (`tools/forward_edge_audit.py` on main)

---

## Problem

Four strategies with ≥10 active_raw emits have **zero closed pick history**:

| Strategy | Raw emits |
|---|---:|
| `enhanced_ml_A_xgboost` | 27 |
| `super signal (strong) via ml_crypto_pred` | 12 |
| `regime_terminal` | 10 |
| `smart_money_consensus` | 4 |

The chicken-and-egg trap: the HC gate requires forward-WR signals to promote a strategy → those signals require closed picks → closed picks require picks getting through the gate. Without an escape hatch, this trap is permanent.

## Solution (v1 scope)

**Shadow-mode auto-promotion**: for any strategy with zero closed history AND ≥10 raw active emits, auto-promote ONE pick per cycle to "shadow active" status. Shadow picks are:
- Visible on `/audit` (tagged `shadow_mode=True`)
- **Excluded from HC** (probation — no HC eligibility until graduated)
- Subject to the existing score > 0 and `_is_pre_score_active_candidate` minimums
- Capped at **5 system-wide** (so the shadow book can't overwhelm active)

**NOT in v1 scope** (B18b follow-up):
- Graduation logic (≥10 closed shadow picks → recompute → promote/demote)
- 10% position sizing (live-trading concern, not relevant to display layer)
- Shadow Probation UI panel in `template.html` (deferred to keep PR small)

## Files changed

| File | Change |
|---|---|
| `audit_trail/quality_gates.py` | New `should_shadow_promote()` pure-function helper + shadow bypass in `passes_active_gate` |
| `audit_trail/dashboard_generator.py` | B18 shadow promotion block after `final_active_picks`; `picks.shadow_probation` payload field |
| `tools/dashboard_hc_rules.py` | HC early-return `False` for `shadow_mode=True` picks |
| `tests/test_shadow_promotion.py` | 13 new tests — all pass |

## Activation

```bash
export SHADOW_MODE_AUTO_PROMOTE_ENABLED=1
# Restart dashboard cron — shadow picks appear in picks.shadow_probation
# and in picks.active (tagged shadow_mode=True)
```

## Multi-AI feedback applied

- `reports/feedback/B18-claude-sonnet-self-review-2026-05-03.md` — consensus delta applied: copy-before-mutate `{**rp, ...}` pattern; key by `source_system` first
- `reports/feedback/B18-codebuff-proxy-self-review-2026-05-03.md` — consensus delta applied: no UI panel in v1; `_is_pre_score_active_candidate` + score > 0 required before promotion; graduation deferred to B18b

## Wire-Up Rule

`should_shadow_promote()` is called directly from `generate()` in `dashboard_generator.py` — production pick-generation path. Wire-Up Rule satisfied (no orphan module).

## Test results

```
13 passed in 1.55s  (tests/test_shadow_promotion.py)
78 passed in 1.31s  (tests/test_quality_gates.py + tests/test_dashboard_hc_rules.py — regression)
```
