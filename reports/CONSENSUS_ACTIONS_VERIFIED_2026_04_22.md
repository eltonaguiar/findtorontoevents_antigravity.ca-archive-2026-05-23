# Consensus Actions — Verified Precision Report

**Date:** 2026-04-22
**Purpose:** Ground-truth verification of the 3 consensus actions from the 13-model per-asset-class review (`reports/PER_ASSET_CLASS_REVIEW_SYNTHESIS_2026_04_22.md`). **All Ollama models hallucinated file paths.** This report cross-checks each recommendation against actual repo state before any code modification.

## Major corrections to the Ollama consensus

### Correction 1: CRYPTO SHORT is LOSING MORE per pick than LONG

The consensus said "invert scalp bias to SHORT." But:

| Direction | n | WON | LOST | WR% | cum PnL% | avg/pick |
|---|---:|---:|---:|---:|---:|---:|
| CRYPTO LONG | 1196 | 359 | 835 | 30.1% | −540.14% | −0.452% |
| CRYPTO SHORT | 463 | 190 | 273 | 41.0% | **−741.55%** | **−1.602%** |

**SHORT has higher WR (41% vs 30%) but each SHORT loses 3.5× more than each LONG.** A blanket LONG→SHORT flip would make things WORSE.

### Correction 2: Active crypto picks are 18, not 141

- Total active CRYPTO: 18 picks (11 LONG + 5 BUY + 1 SHORT + 1 SELL)
- Earlier "141 crypto-concentrated" was stale data from an older cycle.
- **Someone already trimmed the book significantly.** A further cap is lower-priority than I thought.

### Correction 3: Resolver bug is narrower than stated

`alpha_engine/outcome_resolver.py:384-405` is NOT "always close at live spot." It has proper TP/SL touch checks:

```python
if direction == "LONG":
    if tp > 0 and live_price >= tp:
        exit_reason = "TP_HIT_RESOLVED"
        effective_exit = tp  # Uses TP as exit for accuracy
    elif sl > 0 and live_price <= sl:
        exit_reason = "SL_HIT_RESOLVED"
        effective_exit = sl
    else:
        exit_reason = "PRICE_RESOLVED"  # ← THIS is the bug
```

**The real bug is the `else: PRICE_RESOLVED` branch.** When live price is between SL and TP at resolver-run time, the pick closes at that intermediate price (not at SL or TP touch). That's what gemma4-cloud correctly identified: should use `bar.high >= TP` or `bar.low <= SL` checks against the period between entry and now, not a single live-price snapshot.

### Correction 4: `quan_engine_scalp_hybrid_inverse` already exists and works

`alpha_engine/quan_engine_scalp_hybrid_inverse.py` is **already deployed** at SANDBOX sizing (0.25×) per Strategy Lifecycle Policy v1.1 Step 2. Its docstring claims:
- **WR 71.26%, PF 2.890, +50.49% PnL** on M_HYBRID slice (n=414 trades)
- vs parent −83.76% on same 451 entries
- Per-symbol policy:
  - KEEP_LONG: TRXUSDT, TAOUSDT (only 2 symbols where parent wins)
  - INVERT LONG→SHORT: MATIC, SOL, DOT, ICP, ETH, BTC, ETC, RENDER, HYPE (9 chronic-loss symbols)
  - BLOCK: MATICUSDT (117/117 historical losses on parent LONG)
- Execution guards: reject >0.3% slippage, reject >1.5× ATR span

**The question isn't "should we invert scalp?" — it's "should we scale up the hybrid_inverse from 0.25× to production sizing?"**

## Verified consensus-action proposals

### Action 1 — Regime-gate CRYPTO LONGs (revised)

**Original proposal:** "Halt all Crypto LONG signals until HMM regime detection confirms bullish reversal."

**Revised proposal:** Add regime gate to existing gate functions. Candidate locations (verified to exist):

| File | Function | Notes |
|---|---|---|
| `audit_trail/quality_gates.py` | `passes_active_gate()` | Primary gate, likely correct insertion point |
| `alpha_engine/scanner.py` | various enrichment + filter points | Too deep in the pipeline — not the place |
| `alpha_engine/regime_orchestrator.py` | regime detection | Source of current_regime signal |

**Proposed minimal diff** (NOT APPLIED — requires exact line read of `passes_active_gate()` which hasn't been done yet):

```python
# audit_trail/quality_gates.py::passes_active_gate()
from alpha_engine.regime_orchestrator import get_current_regime

def passes_active_gate(pick: dict) -> tuple[bool, str]:
    # ... existing checks ...
    asset_class = pick.get('asset_class', '').upper()
    direction = (pick.get('direction') or '').upper()
    if asset_class == 'CRYPTO' and direction in ('LONG', 'BUY'):
        regime = get_current_regime('BTCUSDT')  # or whatever symbol
        if regime in ('BEARISH_LOW_VOL', 'BEARISH_HIGH_VOL', 'BEAR', 'TRENDING_DOWN'):
            return False, f'crypto_long_in_bearish_regime:{regime}'
    return True, 'passed'
```

**Risk:** Low — reversible flag. Affects ~16 of 18 active CRYPTO picks (the long-side).

**Actual WR impact:** if bearish regime is currently active, gating out the 16 active LONGs saves ~16 × 0.452% = **+7.2% cum PnL/week** (assuming weekly turnover).

**Open question before shipping:** Does `get_current_regime()` return values that map cleanly to bearish states? Need to read `alpha_engine/regime_orchestrator.py` exports.

### Action 2 — Fix `outcome_resolver.py` PRICE_RESOLVED branch (narrowed scope)

**Original proposal:** Use bar extremes (high/low) for TP/SL touch verification instead of live-spot polling.

**Exact location:** `alpha_engine/outcome_resolver.py` around **line 398** (the `else: exit_reason = "PRICE_RESOLVED"` branches, present for both LONG and SHORT).

**Proposed fix approach:**

```python
# Before: closes at intermediate live_price with exit_reason=PRICE_RESOLVED
# After: fetch bar history for [entry_time, now], check if high ever hit TP or low ever hit SL

def _check_tp_sl_touch_from_bars(symbol, entry_time, tp, sl, direction, asset_class):
    '''Return (touch_price, exit_reason) if TP or SL was touched in [entry_time, now], else None.'''
    bars = fetch_bars(symbol, entry_time, now, interval='5m')  # or whatever granularity
    for bar in bars:
        if direction == 'LONG':
            if bar.high >= tp:
                return (tp, 'TP_HIT_CANDLE')
            if bar.low <= sl:
                return (sl, 'SL_HIT_CANDLE')
        else:  # SHORT
            if bar.low <= tp:
                return (tp, 'TP_HIT_CANDLE')
            if bar.high >= sl:
                return (sl, 'SL_HIT_CANDLE')
    return None  # no touch — leave pick active
```

Replace the `else: exit_reason = "PRICE_RESOLVED"` branch with: if touch found, use that; else don't close the pick.

**Risk:** Medium — touches the critical transformation point. Needs careful test coverage.

**Also related:** `PNL_WIN_THRESHOLD = 0.00001` at line 97 — keep as-is for micro-PnL classification; the bar-extreme check is an independent fix.

**Note:** This is PR #301's territory. If PR #301 already addresses this, no action needed.

### Action 3 — Decide fate of `quan_engine_scalp_hybrid_inverse` (REFRAMED)

**Original proposal:** "Flip or regime-gate `quan_engine_scalp` bias."

**Reframed:** `alpha_engine/quan_engine_scalp_hybrid_inverse.py` IS the flip. Decisions needed:

#### A. Scale-up decision
- Currently at SANDBOX 0.25× sizing
- Backtest: WR 71.26%, PF 2.890, +50.49% PnL (per docstring — **unverified**; backtest claim needs independent validation)
- Only 1 active pick in its data file — forward-test hasn't generated meaningful volume yet
- **Recommendation:** Do NOT scale-up blindly. Run a paper-forward-test at 1× sizing for 2 weeks. Only scale beyond 1× after independent validation of the WR/PF claim.

#### B. Per-symbol expansion
- Inverse currently covers 9 chronic-loss symbols. Review whether the parent `quan_engine_scalp` symbol list has NEW chronic losers (>80% loss rate) that should be added to INVERT list.
- File to check: `alpha_engine/crypto_sandbox_policy.py` (referenced in hybrid_inverse docstring).

#### C. Parent retirement decision
- If hybrid_inverse consistently outperforms parent, do we retire parent entirely? Or keep as a control?
- Needs a formal shadow-mode comparison — not a blind kill.

**Risk of action:** Medium-low — hybrid_inverse is already in production at sandbox sizing, so operational risk of scale-up is contained.

## Priority recommendation (revised)

Given these corrections, the revised 3-action playbook:

### 1. **Read `audit_trail/quality_gates.py::passes_active_gate()` full implementation** to confirm Action 1 insertion point — ~10 min read. Then ship the regime gate as a 10-line diff.

### 2. **Wait on PR #301 status** — if it's fixing the resolver `else: PRICE_RESOLVED` branch, nothing to do. Otherwise, prepare the bar-extreme fix as a separate PR.

### 3. **Let `quan_engine_scalp_hybrid_inverse` forward-test organically** — no action needed. Check back in 2 weeks for paper-trade validation. Do NOT scale up until verified.

## What NOT to do

- Do NOT flip `quan_engine_scalp` wholesale — `hybrid_inverse` is already the flip, surgically done.
- Do NOT halt all CRYPTO LONGs — regime-gate them instead. 18 active picks is already manageable.
- Do NOT "replace the resolver with candle-extreme checks" as a blanket fix — only fix the `else: PRICE_RESOLVED` branch specifically.
- Do NOT trust backtest claims in docstrings without independent validation (the hybrid_inverse WR 71.26% / PF 2.890 is **the docstring's own claim** — treat as unverified until reproduced).

## Summary delta vs Ollama consensus

| Original consensus action | Reality check | Revised action |
|---|---|---|
| "Halt all CRYPTO LONG signals" | Active crypto is 18 picks, not 141. Halt is too strong. | Regime-gate CRYPTO LONGs in bearish states only |
| "Invert quan_engine_scalp to SHORT" | Already done as `hybrid_inverse` with per-symbol policy. Blanket SHORT has WORSE per-pick loss (-1.602% vs -0.452%). | Forward-test hybrid_inverse; don't flip wholesale |
| "Fix resolver bar-extreme" | Resolver already has TP/SL touch logic. Bug is narrower — only the `else: PRICE_RESOLVED` branch. | Narrow fix to that branch only |

The consensus was **directionally right but quantitatively wrong** on 3 of 3 actions. All would have caused harm if shipped verbatim.
