# Cycle10 Kill-Candidates Re-Audit (2026-04-21)

Follow-up to `reports/NON_CRYPTO_CONSENSUS_INVESTIGATION_2026_04_21.md`. That report debunked one of three Ollama-consensus kill candidates (`non_crypto_consensus` — real WR 51.7%, not 0%, unit-mismatch artifact). This report re-audits the remaining two and pinpoints the aggregator bug.

## Part A — Re-audit of the other two kill candidates

Ground truth source: `audit_dashboard/data/dashboard_data.json → picks.recent_closed[]` (n=3,500). WR computed via `status=WON / (WON+LOST)` (ignoring EXPIRED). PF from `sum(pos pnl_pct) / |sum(neg pnl_pct)|`.

| Strategy | Cycle10 WR | Cycle10 PF | Cycle10 cum | True WR | True PF | True cum_pnl (sum pct) | Verdict |
|---|---:|---:|---:|---:|---:|---:|---|
| `st_fear_greed_contrarian` | 24.6% | 0.37 | -358.82 | **24.6%** (154/627) | **0.37** | **-358.82%** | **KILL (confirmed) — or demote-to-SHORT** |
| `cta_commodity_momentum_term` | 8.7% | 0.01 | -4.29 | **37.8%** (17/45) | **0.02** | -4.29 (net -0.09% avg) | **LEAVE / HOLD — cycle10 WR is a unit-bug artifact, BUT PF is still ~0 so strategy is marginal** |

### 1. `st_fear_greed_contrarian` — KILL CONFIRMED

Cycle10 is correct on this one. All 627 closed trades are CRYPTO LONG-only (`asset_class: {'CRYPTO': 627}`, `direction: {'LONG': 627}`). CRYPTO `pnl_pct` is stored in **integer-percent units** (range -2.88 to +4.77), so the `pnl_pct > 0.01` cycle10 threshold gives the same 24.6% WR as `pnl_pct > 0` — no unit bug here.

- **Exit reason split:** `EXPIRED: 345, SL_HIT: 260, TP_HIT: 22`. 55% expire (strategy never hits either bar), 41% SL, only 4% TP. Structural mismatch between signal horizon and pick lifecycle.
- **Symbol split (top 10):** ETHUSDT 49, OPUSDT 48, SUIUSDT 48, AVAXUSDT 45, APTUSDT 45, UNIUSDT 43, ADAUSDT 43, SOLUSDT 42, DOGEUSDT 40, LINKUSDT 33 — all altcoins. Overlaps heavily with the `block_candidates_sym` list (OPUSDT 19.4%, SUIUSDT 22.2%, APTUSDT 22.6%, UNIUSDT 29.8%).
- **Direction split:** 100% LONG (624 LONG / 0 SHORT). No SHORT data → cannot invert empirically. Strategy name says "contrarian" but implementation is LONG-only.
- **Mean pnl per trade:** -0.572% (cycle10 value verified). At 627 trades this gives -358.82% cumulative drag, matching cycle10.

**Evidence for KILL:** 24.6% WR + PF 0.37 + 345/627 expiries (never triggers exit logic) + drawn from the same LONG-biased altcoin basket already on the symbol blocklist candidates. The 9-model Ollama consensus here is backed by data, not by polluted metrics.

**Alternative (INVERT/SYMBOL-FILTER):** Since the strategy is 100% LONG, a pure inversion would mean running SHORT-only on the same altcoin basket during "extreme greed" regimes — that's what the strategy *name* implies but the implementation evidently never emitted. Worth a contained mutation spawn (new strategy id, SANDBOX), but the current incarnation must **KILL** immediately.

### 2. `cta_commodity_momentum_term` — UNIT-BUG VICTIM

Cycle10 reports 8.7% WR / PF 0.01 / -$4.29 cum. **All three numbers are wrong for reasons related to unit-mismatch**:

- All 46 picks are COMMODITY LONGs, 45 of them on **SI=F** (silver futures), 1 on GC=F.
- `pnl_pct` is stored as **a fraction** here (e.g., 0.0287 for a +2.87% SI=F move). But one outlier row (`SI=F, entry=75.66, exit=72.465, pnl_pct=-4.2223`) is clearly stored in **integer-percent units** — a second unit-bug within the same strategy's ledger. So commodity itself has **mixed units**.
- True **WR via status field: 37.8%** (17 WON / 28 LOST, 1 EXPIRED) — this is what a human would call the win rate.
- `pnl_pct > 0.01` (the cycle10 threshold) only matches **4 rows** (the max winner is 0.0287, the 5th-best is 0.0093), giving the bogus 8.7%.
- The single -4.22 outlier dominates gross loss: without it, pnl is roughly break-even on a fraction basis. PF is still poor (~0.02 raw) because losers include that ~4% silver SL + the sum of ~25 small force-closes, vs tiny-positive force-closes on the win side.
- Exit reason: **44/46 FORCE_CLOSED**, 1 SL_HIT, 1 EXPIRED. Like `non_crypto_consensus`, TP/SL distances are never reached; picks are timed-out at near-entry price.

**Verdict: LEAVE / monitor.** The strategy is *not* the 8.7% WR / 0.01 PF catastrophe cycle10 paints. It's a ~38% WR marginal-edge strategy bottlenecked by poor exit logic (44/46 force-close), running almost exclusively on silver. The real risk is the single -4.22% SL event on SI=F which consumed ~all forward PnL — suggesting:

1. **Re-calibrate TP/SL distances** to match commodity futures bar volatility (same recommendation as for `non_crypto_consensus` — forex/commodity tick scales are not being respected).
2. **Symbol-concentration caveat:** 45/46 picks on SI=F. If SI=F is on any broader probation/blocklist (cycle10 symbol list shows SI=F at 21.5% WR, n=181), the strategy's universe effectively shrinks to zero.
3. **Not a top-priority kill.** The -$4.29 cum is tiny compared to `st_fear_greed_contrarian`'s -$358.82 or `copy_hl_lb_None`'s -$806.39.

## Part B — Aggregator bug source

### Where the aggregator lives

No currently-on-disk Python file emits `.planning/cycle10/results.json`. The file was created 2026-04-21 16:44:05 by a scratch/in-session script that was **not persisted**:

- `git log --all --oneline -- .planning/cycle10/results.json` returns empty (never committed).
- Grep for `mutation_candidates_strat`, `window_comparison`, `hc_picks_flagged`, `block_candidates_sym` (unique keys in results.json) returns **zero Python matches** repo-wide.
- The sibling file `.planning/cycle10/_analyze_pick_quality.py` (mtime 2026-04-21 19:40:43) is a *later* companion analysis that computes different output shape (per-source solid/bad counts, pick-date analysis) and does **not** produce results.json.
- `.github/workflows/signal-integrator.yml` runs `alpha_engine/isolated_signal_integrator.py` on a cron but writes to `alpha_engine/data/integration_report.json`, not the cycle10 path.

**Conclusion:** The cycle10 aggregator was an ephemeral script in a prior agent's context. The bug and patch below are reconstructed from its output (`results.json`) and from forward-simulating the exact threshold that produces the observed WR values for each strategy.

### Buggy logic (reconstructed)

The aggregator iterates `dashboard_data.json → picks.recent_closed[]`, groups by `strategy`, and for each group computes:

```python
# Reconstructed from results.json output values
wins   = sum(1 for p in group if p.get('pnl_pct', 0) > 0.01)   # <-- BUG: 0.01 threshold
losses = sum(1 for p in group if p.get('pnl_pct', 0) <= 0.01)
wr     = wins / (wins + losses) * 100
gp     = sum(p['pnl_pct'] for p in group if p['pnl_pct'] > 0)
gl     = abs(sum(p['pnl_pct'] for p in group if p['pnl_pct'] <= 0))
pf     = gp / gl if gl > 0 else None
cum_pnl = sum(p.get('pnl_pct', 0) for p in group)  # sums across unit regimes
mean_pnl = cum_pnl / len(group)
```

**Evidence this is the bug:**

| Strategy | Asset | pnl_pct units | n winners `>0` | n winners `>0.01` | WR `>0` | WR `>0.01` | Cycle10 reports |
|---|---|---|---:|---:|---:|---:|---:|
| `non_crypto_consensus` | FOREX | fraction (max 0.0046) | 46 | **0** | 51.7% | **0.0%** | **0.0%** |
| `cta_commodity_momentum_term` | COMMODITY | mostly fraction (max 0.0287) | 17 | **4** | 37.0% | **8.7%** | **8.7%** |
| `st_fear_greed_contrarian` | CRYPTO | integer % (max 4.77) | 154 | 154 | 24.6% | **24.6%** | **24.6%** |

The `>0.01` threshold is invisible on CRYPTO (integer-percent rows step past 0.01 trivially) but catastrophically false on fractional FOREX/COMMODITY. This precisely matches the cycle10 output.

### Proposed minimal patch (3–6 lines)

Replace the pnl-threshold win-test with the **status enum**, which is already normalized across asset classes by the dashboard writer:

```python
# NEW: use status enum (asset-class invariant). Fallback: normalize pnl_pct by class.
def _is_win(p):
    s = (p.get('status') or '').upper()
    if s in ('WON', 'WIN'):   return True
    if s in ('LOST', 'LOSS'): return False
    if s == 'EXPIRED':        return False
    # Fallback for rows without status: normalize pnl_pct to a fraction by asset class
    v = p.get('pnl_pct') or 0.0
    ac = _asset_class(p)                     # CRYPTO/EQUITY → integer %; FOREX/COMMODITY → fraction
    frac = v / 100.0 if ac in ('CRYPTO', 'EQUITY') else v
    return frac > 0.0                        # any positive trade is a win
```

And for `cum_pnl` / `mean_pnl` (unit-safe aggregation):

```python
def _pnl_frac(p):
    v = p.get('pnl_pct') or 0.0
    ac = _asset_class(p)
    return v / 100.0 if ac in ('CRYPTO', 'EQUITY') else v
# ...
cum_pnl_frac  = sum(_pnl_frac(p) for p in group)
mean_pnl_frac = cum_pnl_frac / len(group) if group else 0.0
```

This single change:
- Fixes `non_crypto_consensus` WR from 0.0% → 51.7%
- Fixes `cta_commodity_momentum_term` WR from 8.7% → 37.8%
- Leaves `st_fear_greed_contrarian` at 24.6% (correctly still a kill candidate)
- Eliminates the unit-mixing in `cum_pnl`, which currently silently adds integer-percent crypto pnls to fractional forex/commodity pnls.

## Corrected kill list

From the original Ollama 9-model consensus of **3** strategies to kill:

| Strategy | Original verdict | Re-audit verdict | Action |
|---|---|---|---|
| `non_crypto_consensus` | KILL (9/9) | **LEAVE** — 51.7% WR, +0.83% cum, unit-bug artifact | Reject kill. See `NON_CRYPTO_CONSENSUS_INVESTIGATION_2026_04_21.md`. |
| `st_fear_greed_contrarian` | KILL (9/9) | **KILL** — real 24.6% WR, all-LONG altcoin drag, -$358.82 | **Add to `BLOCKED_SOURCE_SYSTEMS`.** Optional Stage-2 mutation: SHORT-only contrarian on same basket in extreme-greed regimes, SANDBOX only. |
| `cta_commodity_momentum_term` | KILL (indirect — on the "8.7% WR" list) | **LEAVE / calibrate** — true 37.8% WR, marginal-edge, unit-bug inflated the bleed signal | Do NOT kill. Calibrate TP/SL for SI=F bar volatility. Re-evaluate after 30+ more closes. |

**Final corrected kill list: 1 of 3 strategies (33%).** Only `st_fear_greed_contrarian` survives both the unit-bug audit and the structural review.

## Caveats

- `cta_commodity_momentum_term` has a mixed-unit data ledger within its own 46 rows (one row at -4.22 is integer-percent; rest are fractions). This suggests the pick-writing side also has an upstream bug writing inconsistent units to `dashboard_data.json`. Fixing the aggregator without fixing the writer leaves future cycles exposed to similar artifacts.
- `st_fear_greed_contrarian` recent_closed does not have any SHORT rows, so an inversion cannot be backtested directly from ledger data. Any SHORT-variant proposal must go through MUTATION_THREE_AXIS_PROTOCOL with fresh SANDBOX forward testing, not claimed from inverted history.
- Cycle10's `block_candidates_sym` list (OPUSDT, SUIUSDT, APTUSDT, UNIUSDT, AVAXUSDT, DOGEUSDT, ADAUSDT, LINKUSDT) is largely driven by the same LONG-only altcoin signals emitted by `st_fear_greed_contrarian` — killing this one strategy will itself lift those symbols' per-symbol WR numbers and may de-list them automatically. Defer symbol blocklist action until the strategy kill lands and stats refresh.
