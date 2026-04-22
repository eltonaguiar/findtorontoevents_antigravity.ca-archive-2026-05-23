# 2026-04-22 — P0 Fixes Plan (Asset Class Edge Analysis)

**Status:** 📋 **PLAN ONLY — NO CODE CHANGES YET**
**Author:** Buffy (automated edge-analysis follow-up)
**Parent doc:** `updates/2026-04-22-asset-class-edge-analysis.md`
**Branch:** `docs/2026-04-22-p0-fixes-plan`

---

## Context

The parent edge-analysis doc (2026-04-22) identified three P0 recommendations that were **documented but not implemented** in the follow-up session:

1. **Bond signal booster** — boost bond strategies that are producing edge
2. **Minimum pick volume gates** — require a minimum number of closed picks before a strategy's signal flows live
3. **Carry-direction filter for `funding_carry`** — only trade the side consistent with the cross-currency carry

A code-reviewer-lite pass flagged: _"P0 fixes from the analysis .MD are unimplemented: bond signal booster, minimum pick volume gates, and carry-direction filter for funding_carry were documented as recommended but have no corresponding code changes."_

Before implementing, we must check whether any of these are **already covered by recent development** (a lot has shipped since 2026-04-22).

---

## Necessity Assessment (as of 2026-04-22 ~22:00 UTC)

### P0-1: Bond signal booster — ❓ **NEEDS VERIFICATION**

**Evidence already found:**
- `alpha_engine/bond_strategies.py` exists and implements:
  - `bond_yield_momentum`
  - `bond_duration_rotation`
  - `bond_mean_reversion`
  - `bond_connors_rsi2` (Connors & Alvarez R:R 1.2+)
- Individual strategies exist, but **no dedicated "booster"** (score multiplier / priority boost) was found in the file-picker scan.

**Open questions:**
- Is there already a score-boost layer for bonds in `alpha_engine/score_booster.py` or similar?
- What are the current bond WR / avg PnL numbers in the most recent audit dashboard?
- Are bond picks underrepresented in live output (the original concern)?

**Proposed fix (if still needed):**
- Add bond-specific score multiplier (e.g. `×1.15`) in the pick-scoring pipeline, gated by minimum closed-pick validation.
- Path: `alpha_engine/score_booster.py` or a new bond-specific module.

**Necessity verdict:** **UNCONFIRMED** — need to read `score_booster.py` and check recent audit dashboard bond-class stats before deciding.

---

### P0-2: Minimum pick volume gates — ✅ **LIKELY ALREADY COVERED**

**Evidence already found:**
- `alpha_engine/non_crypto_quality_gate.py` — defines probation for non-crypto strategies requiring **50+ trades at 40%+ WR** before exiting paper-trade status.
- `alpha_engine/walk_forward_gate.py` — validation bar of **30+ trades**, 53% WR, positive expectancy before strategy enters the validated list.
- `alpha_engine/data/anti_overfit_registry.json` — master whitelist of validated strategies.
- `alpha_engine/incubator/seed_extractor.py` — `min_closed_picks=5` gate for seed extraction.

**Assessment:**
The infrastructure for minimum-pick-volume gating **already exists** across three layers:
- Walk-forward gate (30 trade floor)
- Non-crypto quality gate (50 trade floor for probation exit)
- Incubator seed extractor (5 trade floor)

**Open question:**
- Are these gates consistently applied **before** picks flow into the live audit trail, or are some strategies bypassing them?

**Necessity verdict:** **LIKELY NOT NEEDED** — existing infrastructure appears sufficient. A **follow-up audit** of which strategies currently bypass these gates is worth doing, but adding another gate layer would be redundant.

---

### P0-3: Carry-direction filter for `funding_carry` — ❓ **NEEDS VERIFICATION**

**Evidence already found:**
- `alpha_engine/config.py` already defines per-pair `carry_yield_diff`:
  - `EUR/USD: -1.75` (short carry)
  - `GBP/USD: +0.25` (slight long carry)
  - `USD/JPY: +4.5` (strong long carry)
  - `AUD/USD: +1.2` (long carry)
- `alpha_engine/funding_rate_arb.py` exists (listed in audit-dashboard push paths) — crypto funding arb, not FX carry.

**Open questions:**
- Does `funding_carry` (crypto?) or `carry_trade` (forex) in `forex_strategies.py` / `forex_smart_picks.py` **enforce direction** based on `carry_yield_diff` sign?
- Are we currently generating both long AND short signals on carry-positive pairs (which would be the bug)?

**Proposed fix (if still needed):**
- In the carry-trade signal generators, add a check:
  ```python
  # Long only when base-quote differential is positive
  if side == "BUY" and carry_yield_diff <= 0:
      return None
  if side == "SELL" and carry_yield_diff >= 0:
      return None
  ```
- Path: `alpha_engine/forex_strategies.py::carry_trade` and `alpha_engine/forex_smart_picks.py::check_carry_trade`.

**Necessity verdict:** **LIKELY STILL NEEDED** — `carry_yield_diff` data exists in config, but the strategies may not consult it for direction filtering. Requires a quick read of the carry strategy implementations to confirm.

---

## Implementation Plan (after credit reset)

### Phase 1 — Verification (cheap, read-only)

| Step | Action | Files to read |
|------|--------|---------------|
| 1.1 | Read `alpha_engine/score_booster.py` | Check for existing bond multiplier |
| 1.2 | Read `alpha_engine/forex_strategies.py::carry_trade` | Check if it consults `carry_yield_diff` |
| 1.3 | Read `alpha_engine/forex_smart_picks.py::check_carry_trade` | Same check |
| 1.4 | Query audit dashboard data | Current bond pick volume & WR |
| 1.5 | Sample recent picks | Confirm no "wrong-direction" carry picks |

### Phase 2 — Blocklist live-scan validation (previously requested)

- Run a manual scan that touches `scan_forex_rsi2_mean_reversion` and `scan_forex_carry_momentum` against recent data.
- Assert that `AUDJPY=X` and `NZDJPY=X` are **skipped** by the blocklist.
- Command (draft):
  ```bash
  python -c "from copy_trader_intel.multi_asset_copytrader_scraper import scan_forex_rsi2_mean_reversion; print(scan_forex_rsi2_mean_reversion())"
  ```
- Expected: no rows for `AUDJPY=X` or `NZDJPY=X` in the output.

### Phase 3 — Implement (only what Phase 1 confirms is missing)

**If P0-1 needed:**
- Add `BOND_SCORE_MULTIPLIER` constant in `alpha_engine/config.py`.
- Apply in scoring pipeline, gated on bond strategy being in the validated registry.

**If P0-2 needed (unlikely):**
- Audit which strategies bypass `non_crypto_quality_gate` and tighten.
- Skip unless Phase 1 reveals a concrete gap.

**If P0-3 needed:**
- Add direction filter in `carry_trade` and `check_carry_trade` using `carry_yield_diff` from `config.FOREX_PAIRS`.
- Use `editor-multi-prompt` agent with 3 strategy prompts to generate candidate implementations.

### Phase 4 — Validate + review

- `py_compile` all modified files.
- Run a focused test: one live scan cycle, confirm pick-count deltas are sensible.
- `code-reviewer-multi-prompt` with prompts: `["correctness of direction filter", "regression risk to existing carry picks", "code style & reuse"]`.
- Commit with `.MD` describing what was actually changed.

---

## Safety / Constraints

- **No `git push`** of any branch containing commits not authored here (per `AGENTS.md` safety rule).
- Fresh branch `docs/2026-04-22-p0-fixes-plan` used for this plan doc.
- Each implemented fix ships with its own follow-up `.MD` per AGENTS.md "Document Every Fix" mandate.
- No running `check_active_picks.py` or `smart_picks_engine.py` automatically (AGENTS.md rule).

---

## Credit-budget note

At the time of this writing, the weekly credit limit was at **12% remaining** with a **~1h 32min** reset window. Rather than burn remaining credits on verification + implementation, this plan is committed so the work can resume cleanly after reset.

**Resume command:** Check out `docs/2026-04-22-p0-fixes-plan`, re-read this file, and execute Phase 1 verification steps in parallel.

---

## TL;DR

| P0 | Status | Likely action post-reset |
|----|--------|--------------------------|
| Bond signal booster | ❓ Unverified | Read `score_booster.py`; implement multiplier if missing |
| Min pick volume gates | ✅ Likely already covered | Skip unless gap audit shows bypass |
| Carry-direction filter | ❓ Likely needed | Read carry strategies; add direction filter using existing `carry_yield_diff` data |

Plus: **validate blocklist with a live scan** to prove `AUDJPY=X` / `NZDJPY=X` are filtered end-to-end.
