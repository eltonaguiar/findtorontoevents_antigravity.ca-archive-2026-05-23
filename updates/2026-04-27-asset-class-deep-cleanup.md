# Asset-Class Deep Cleanup — 2026-04-27

**Branch:** `fix/asset-class-deep-cleanup-2026-04-27`
**Author:** opencode (claude-opus-4.7)
**Base:** `main` @ `1cd5e6fd5a` (2026-04-27 20:20 -0400)
**Payload audited:** `audit_trail/data/dashboard_payload.json` `generated_at = 2026-04-28T00:09:18Z` (1.8h fresh, well under 12h hard-abort)

---

## What broke / what this PR changes

### Problem
Per-asset-class audit (recompute from `picks.recent_closed`, n=3500) found four CRYPTO strategies with negative-EV proven on n>=30 and PF<0.80 still emitting live picks, plus per-class poison symbols with WR<28% and n>=10, plus a CRYPTO direction asymmetry (LONG sum +156.10 vs SHORT sum +2.64 on n=452 — SHORT contributes ~zero edge). These bleed cleanly identifiable alpha that already-existing audit-trail data flags as toxic.

Combined drag in the 3,500-row window:
- `macd_rsi_confluence`: n=172, WR 37.2%, PF 0.79, sum **−49.38%**
- `quan_engine`: n=314, WR 30.3%, PF 0.66, sum **−24.02%**
- `rsi_bounce`: n=32, WR 40.6%, PF 0.64, sum **−21.37%**
- `ensemble`: n=37, WR 27.0%, PF 0.52, sum **−18.74%**
- Poison symbols (CRYPTO/EQUITY/COMMODITY): combined sum ≈ **−122.59%**
- CRYPTO SHORTs: 452 picks contributing ~zero edge with full risk exposure

### Changes
1. **`alpha_engine/strategy_blocklist.py`** — extends central blocklist (single source of truth, enforced at `feed_hygiene.is_valid_active_pick:160`):
   - 4 strategies added to `_RETIRED_STRATEGIES` (with citation comments)
   - new `_POISON_SYMBOLS_BY_CLASS` dict (CRYPTO 6 / EQUITY 1 / COMMODITY 2 symbols)
   - new `_BLOCK_JUSTIFICATIONS` dict — machine-readable metadata (added_on, added_by, category, metrics{n,wr_pct,pf,sum_pnl_pct}, evidence path, notes) for every entry. Future agents (rehab router, dashboard, audit reports) can call `block_justification(key)` instead of grep-ing comments.
   - `is_blocked_pick()` now also enforces poison-symbol gate + CRYPTO-SHORT disable
   - `pick_block_reason()` returns `'poison-symbol'` / `'crypto-short-disabled'` for the new gates

2. **`reports/hedge_fund_performance_roadmap_2026_04_27.md`** — summary doc: tier defs, scorecard, top-3 P0s (resolver fix, ML commit step, CRYPTO retirements), 90-day per-class targets.

3. **`reports/hedge_fund_performance_roadmap_2026_04_27_detailed.md`** — per-class strategy roster, poison symbols, exact config-line changes, copy-trader/replication fallback tickers (DBMF, KMLM, MyFXBook, Hyperliquid HLP, QMOM, etc.), 6-PR one-week sprint sequence.

4. **`reports/asset_class_independent_recompute_2026_04_27_run2.md`** — independent reconciler MD (per the mercury template). Ships in the PR for context, not as a pipeline artifact.

5. **`tools/_validate_blocklist_2026_04_27.py`** — reproducible validation script. Prints would-block counts by reason against the live payload.

## Headline findings

- **EQUITY is the best class** (PF 1.385, only 9% resolver-noise wins). Tier 1 reachable just by dropping JNJ + vol-targeting + SPY 200d regime filter.
- **CRYPTO edge is real but bleeding**. After the 4 retirements + 6 poison-symbol drops + SHORT-disable, projected CRYPTO PF lifts from 1.140 → ~1.30+.
- **FOREX & COMMODITY are unreliable** until the resolver bug at `audit_trail/outcome_resolver.py:384-405` is fixed (63% / 67% noise-win contamination from the 1bp WIN_THRESHOLD + spot-close-on-every-run logic). Out of scope for this PR; tracked in `feedback_noncrypto_resolver_live_close_bug.md`.
- **3 ML bugs already shipped on `main`** in `1cd5e6fd5a`: gatekeeper artifacts now `git add`-ed in `audit-dashboard.yml`, `self_improvement.py` removed, `auto_tuner` module path fixed. Confirmed via `git log --stat`. No re-fix needed.

## Verification

```
$env:PYTHONPATH="."; python tools/_validate_blocklist_2026_04_27.py
```

**Output (against live payload, generated 2026-04-28T00:09:18Z):**

| Reason | Picks blocked |
|---|---:|
| `retired` | 918 |
| `paper-only` | 213 |
| `crypto-short-disabled` | 193 |
| `poison-symbol` | 93 |
| **TOTAL** | **1,417** |

1,417 of 3,500 closed picks (40.5%) would be blocked at emission under the new gates. Spot-checked sample justifications resolve correctly via `block_justification("macd_rsi_confluence")`, `block_justification("CRYPTO:TONUSDT")`, `block_justification("EQUITY:JNJ")`.

`python -c "import py_compile; py_compile.compile('alpha_engine/strategy_blocklist.py', doraise=True)"` → OK.

## Out of scope (deferred to follow-up PRs per the 6-PR roadmap)

- **Resolver bug fix** (PR-A): rewrite `outcome_resolver.py` to close non-crypto positions only at TP/SL hit and raise WIN_THRESHOLD from 1bp to 5bp.
- **EQUITY vol-targeting + SPY-200d regime filter** (PR-C): raise EQUITY PF 1.385 → 1.55+.
- **FOREX/COMMODITY copy-trade fallback wiring** (PR-D): DBMF/KMLM/MyFXBook tickers per detailed roadmap.
- **`ml_ranker.joblib` / `meta_labeler.joblib` artifact production** (PR-E): currently absent; scheduler runs but produces no committed artifact.
- **Walk-forward re-validation of remaining `_PAPER_ONLY_STRATEGIES`** (PR-F): 30+ entries still gated to paper.

## Self-only-changes attestation

Per `AGENTS.md` → "Only Push Your Own Changes": every file in this PR was created or edited in this session. No commits from other authors are included in the branch. Verified via `git log --format='%an %ae' main..HEAD`.
