# B13 — Per-class HMM Regime Detection: Self-Review
**Reviewer:** claude-sonnet-4-6 (loop iteration 2026-05-05)
**Item:** B13 from `reports/REMAINING_ACTION_ITEMS_2026_04_30.md`
**Design spec:** `reports/NEXT_SESSION_P0_DESIGN_SPECS_2026_04_29.md` Item 3
**Date:** 2026-05-05

---

## A. Confirmed Assumptions

1. **File paths correct.** The new sidecar belongs at `alpha_engine/risk/regime_filter.py`.
   Confirmed: the directory exists (`alpha_engine/risk/__init__.py` + `vol_target.py`); no
   `regime_filter.py` yet — clean new-file territory. The hook point in `quality_gates.py`
   is line 4075–4078 (after `_crypto_short_gate_block_reason` call, before `BLOCKED_ACTIVE_TRUST_LABELS`
   check). `passes_active_gate` is at line 4012.

2. **Wire-Up Rule satisfied.** `alpha_engine/risk/regime_filter.py::passes_regime_filter` will be
   called from `audit_trail/quality_gates.passes_active_gate` (production pick-display path).
   The grep test (`grep -rln "from alpha_engine.risk.regime_filter" audit_trail/`) will return
   `audit_trail/quality_gates.py` after the call-site is added. ✅ Wired.

3. **B12 prerequisite is met.** `tools/source_liveness_watchdog.py` merged PR #581 on
   2026-05-01 21:20 UTC. The 7-day soak expires 2026-05-08 21:20 UTC — 3 days from today.
   Code implementation should not start before 2026-05-08 21:20 UTC.

4. **`regime_report.json` format confirmed.** Current content (2026-05-05T03:56):
   `{"regime": "CHOPPY", "btc_rsi": 56.5, "btc_trend": "FLAT", "adx": 15.0, "atr_pct": 1.43,
   "long_confidence": 0.5, "short_confidence": 0.5, ...}`. The `regime` field is present and
   contains CHOPPY/BULL/BEAR/RANGING labels as expected.

5. **`hmm_regime.json` exists and is RICHER.** Generated 2026-05-05T03:44:54, source
   `regime_terminal_hmm_v1`. Contains `aggregate.market_regime = "bull"` +
   `aggregate.crypto_regime = "neutral"` + `per_symbol` map with per-symbol regime labels
   (BTC-USD: Accumulation, ETH-USD: Accumulation, SOL-USD: Strong Bear, XRP-USD: Chop/Neutral,
   ADA-USD: Strong Bear, ...). All symbols are CRYPTO category. The per-symbol data enables
   **per-symbol blocking for CRYPTO** (stronger than aggregate).

6. **Existing `alpha_engine/regime_filter.py`** (at that path, not `risk/`) is a per-symbol
   live-data calculator using ADX+Hurst+BB. It is NOT the same as the new sidecar. The naming
   is confusing but distinct: existing one computes regimes via API calls; new one READS
   the cached outputs.

7. **Existing test files to extend (reuse-existing rule):**
   - `tests/test_regime_direction_gate.py` — covers regime + direction; may have overlap
   - `tests/test_quality_gates.py` — must be run as regression after call-site addition
   - New `tests/test_regime_filter_sidecar.py` is appropriate (different module, different scope)

8. **Risk HIGH is accurate.** With `REGIME_FILTER_LOG_ONLY=1` (default), no picks are actually
   blocked at merge. Blast radius at merge = zero (pure additive). Risk materializes when
   operator sets `LOG_ONLY=0`. The `HIGH` classification is appropriate for the full lifecycle.

---

## B. Surfaced Contradictions / Blockers

1. **"Per-class" with a single BTC regime source is a naming mismatch.** The design spec
   proposes `alpha_engine/risk/regime_filter.py` that reads `regime_report.json` — one BTC
   regime — and applies it to ALL classes via allow-matrices. This is NOT true "per-asset-class
   HMM detection"; it is "BTC-regime-gated per-class filtering." For EQUITY picks, we'd
   be blocking based on BTC's CHOPPY/BULL/BEAR regime, which may be uncorrelated.
   **Recommended delta:** rename the module scope in the PR doc to "regime-filter sidecar
   (BTC proxy for all classes, per-symbol HMM for CRYPTO)" and note the limitation explicitly.
   Long-term: add per-class regime reports (EQUITY via SPY, FOREX via DXY, COMMODITY via GLD).

2. **Per-symbol CRYPTO enrichment is available but not in the spec.** `hmm_regime.json`
   has per-symbol `regime` labels (Accumulation, Strong Bear, Chop/Neutral, etc.) that are
   stronger signals than the aggregate. For a LONG SOL pick, checking `per_symbol["SOL-USD"]
   .regime == "Strong Bear"` is more precise than using the aggregate BTC regime.
   **Recommended delta:** add a `_hmm_per_symbol_regime(pick)` helper that reads
   `hmm_regime.json["per_symbol"]` for CRYPTO picks (symbol format conversion needed:
   "SOLUSDT" → "SOL-USD"). This enhances the sidecar with no extra risk since it's
   still default-OFF.

3. **Namespace collision risk.** `alpha_engine/regime_filter.py` (existing) and
   `alpha_engine/risk/regime_filter.py` (new) differ only by subdirectory. Imports using
   relative paths or misconfigured `__init__.py` in `alpha_engine/risk/` could silently
   resolve to the wrong module. **Recommended delta:** add a distinctive module docstring
   in both files and add `from alpha_engine.risk import regime_filter as risk_regime_filter`
   in the integration test to confirm the correct module is loaded.

4. **`regime_report.json` timestamp vs `hmm_regime.json` timestamp differ by 15 min.**
   `regime_report.json` last_checked: 2026-05-05T03:56:59; `hmm_regime.json` generated_at:
   2026-05-05T03:44:54. They are generated by separate crons. The sidecar should use
   `hmm_regime.json` `generated_at` for freshness checks (not mtime alone) since
   the file may be rewritten with identical data (same mtime, new content).

5. **The design spec's allow-matrix for non-CRYPTO classes is fully permissive** (all True).
   This means the sidecar adds NO filtering for EQUITY/FOREX/COMMODITY/ETF/FUTURES even
   when those class flags are enabled. This is intentional per "don't block FOREX in CHOPPY"
   but makes the per-class enable flags useless for non-CRYPTO at initial deployment.
   **Recommended delta:** document this in the PR body so the operator knows enabling
   `REGIME_FILTER_FOREX_ENABLED=1` is a no-op in v1; actual per-class FOREX matrix will
   come in a future PR once per-class regime data (DXY proxy) is available.

6. **No integration with `passes_smart_gate`.** Line 4892 shows `_crypto_short_gate_block_reason`
   is also called from `passes_smart_gate`. If the regime filter should block SMART picks too,
   the call site needs to be added there as well. Recommend adding only to `passes_active_gate`
   initially (matches B13's stated scope) with a TODO comment pointing to the smart gate.

---

## C. Recommended Deltas

1. **Add `hmm_regime.json` per-symbol lookup for CRYPTO picks** (15-line addition to the
   new sidecar). For `asset_class == "CRYPTO"`, check `hmm_regime["per_symbol"]` first;
   fall back to `regime_report["regime"]` aggregate. Symbol mapping: strip "USD"/"USDT"
   suffix + append "-USD" for the per_symbol key lookup.

2. **Rename PR title to be honest** about scope: "feat(b13): per-class regime filter sidecar
   (BTC proxy + per-symbol CRYPTO HMM)" rather than "per-class HMM regime detection" to
   avoid confusion with a full per-class HMM implementation.

3. **Start with REGIME_FILTER_LOG_ONLY=1 baked in as the default** (not just documented
   but enforced in the code — the default-off pattern means the gate only activates when
   `REGIME_FILTER_ENABLED=1` AND `REGIME_FILTER_<CLASS>_ENABLED=1`, so LOG_ONLY is an
   additional safeguard layer, not the primary guard).

4. **Add namespace safety check** in `tests/test_regime_filter_sidecar.py`:
   `assert regime_filter.__file__` contains `alpha_engine/risk/` to catch wrong-module imports.

5. **Allow-matrix for EQUITY/COMMODITY/ETF/FUTURES should be fully permissive in v1**
   and documented as "intentional placeholder; real matrix requires per-class regime data."

---

## D. Net Verdict

**ready-to-ship after B12 7-day soak (2026-05-08 21:20 UTC)**

The design is sound, well-precedented, and the spec's diff sketch is implementable directly.
The surfaced contradictions (B1–B6 above) are either documentation-only fixes or optional
enhancements (per-symbol CRYPTO HMM from `hmm_regime.json`). None are blockers.

Recommended implementation order for 2026-05-08:
1. Create `alpha_engine/risk/regime_filter.py` (~140 LOC with per-symbol enhancement)
2. Add 5-LOC call site in `audit_trail/quality_gates.py` after line 4078
3. Create `tests/test_regime_filter_sidecar.py` (~150 LOC, 12+ tests)
4. Write `updates/2026-05-08-b13-regime-filter-sidecar.md`
5. Open PR on `feat/b13-regime-filter-sidecar-2026-05-08`
