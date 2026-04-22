# Code Review: HC FOREX fallback parity hardening

You are a senior engineer doing a pre-merge code review. The PR has 2 related commits. Evaluate surgically: is this ready to merge, or does it introduce risk? Keep your review under 600 words.

## Repo context (important)

This is a multi-strategy trading system where "HC gate" = High-Conviction pick filter. The filter exists in two mirrors:
- **JS path:** `audit_dashboard/hc_filter.js` (runs in browser at dashboard render)
- **Python path:** `tools/dashboard_hc_rules.py` (runs in CI / audit tools)
- **Config:** `config/hc_gate_params.json` (canonical source)

Both mirrors must agree or data consistency breaks. The HC gate does NOT run at paper-trading execution time (verified by grep — zero imports from `paper_trading/` or `alpha_engine/`).

## The PR — commit `4c7e67d438` "Fix FOREX HC fallback parity and add regression guard"

```diff
--- tools/dashboard_hc_rules.py
@@ evaluate_hc_gates_1_to_9():
     fwd_floor_ac = (
         params.get("forwardWRMinPctCrypto", 40) if asset_class == "CRYPTO"
         else params.get("forwardWRMinPctEquity", 50) if asset_class == "EQUITY"
-        else params.get("forwardWRMinPctForex", 60) if asset_class == "FOREX"
+        else params.get("forwardWRMinPctForex", 55) if asset_class == "FOREX"
         else params.get("forwardWRMinPct", 55)
     )
     ...
     score_floor_ac = (
         params.get("scoreFloorCrypto", 45) if asset_class == "CRYPTO"
         else params.get("scoreFloorEquity", 45) if asset_class == "EQUITY"
-        else params.get("scoreFloorForex", 60) if asset_class == "FOREX"
+        else params.get("scoreFloorForex", 40) if asset_class == "FOREX"
         else params.get("scoreCompoundFloor", 50)
     )
```

Plus a new regression test `test_forex_fallback_defaults_match_embedded_contract` that:
- Pops `forwardWRMinPctForex` and `scoreFloorForex` from params
- Asserts that `passes_high_conviction_pick` still passes at WR=0.55 / score=40 and fails at WR=0.54 / score=39

Plus a doc: `updates/2026-04-21-hc-forex-fallback-parity-hardening.md`.

## Parent context — commit `ad81be33a2` "revert FOREX to 40/55 (hybrid calibration)"

Parent set the authoritative defaults in 3 places:
- `config/hc_gate_params.json`: `forwardWRMinPctForex: 55`, `scoreFloorForex: 40`, added `forexRelaxedWRMinPct: 50`
- `audit_dashboard/hc_filter.js`: `HC_GATE_PARAMS_EMBEDDED` updated, function `evaluateHcGates1to9` fallback literals updated
- `tools/dashboard_hc_rules.py` line 27: `_EMBEDDED_DEFAULTS` dict updated

Parent-commit rationale (quoted): "Keep CRYPTO/EQUITY recalibration (data-justified by 3500-pick audit, was unblocking real high-WR picks the old gate rejected). Revert FOREX score floor 60->40, FWD WR 60->55 to restore tested auto-relax behavior for small-sample (fwdN<20) FOREX picks."

**The child commit (`4c7e67d438`) was needed because `evaluate_hc_gates_1_to_9` had its OWN hardcoded fallback literals at lines 258, 271 that were not updated by the parent — parity drift between `_EMBEDDED_DEFAULTS` (updated by parent) and `evaluate_hc_gates_1_to_9` fallback args (still stale 60).**

## Additional context (from my own forensic audit, 2026-04-21)

A 9-model Ollama consensus plus my own closed-trade re-audit found:
- `non_crypto_consensus` (primarily FOREX strategy): reported 0% WR in `.planning/cycle10/results.json` was a unit-mismatch bug. **True WR per `dashboard_data.json.picks.recent_closed[].status` enum is 51.7% (46W/38L/5E), PF ≈1.23.** Reversal documented in `reports/NON_CRYPTO_CONSENSUS_INVESTIGATION_2026_04_21.md`.
- `cta_commodity_momentum_term` (COMMODITY): cycle10 claimed 8.7% WR; true WR is 37.8%. Real issue is 44/46 force-closed (TP/SL calibration wrong for fractional-unit asset classes), not dead strategy.
- Cycle10 aggregator script is **not on disk** — ephemeral prior-agent output. So any future "kill candidate" list that reuses that format will be polluted again.

These numbers are NOT used by this PR, but they inform whether the 55/40 FOREX threshold is sensible. Specifically: the FOREX picks that `non_crypto_consensus` emits with `score ~40-50` are a real positive-edge segment that the old 60/60 gate was destroying. The new 40/55 threshold preserves them.

## Review questions — answer each with specific findings

1. **Correctness:** Do the 4 changed lines (2 in parent, 2 in child) actually restore parity with `_EMBEDDED_DEFAULTS`, config.json, and the JS mirror? Or is there still a fallback path that's stale? Name any other location you'd expect to check.

2. **Test coverage adequacy:** The new `test_forex_fallback_defaults_match_embedded_contract` pops 2 keys and checks 4 boundary cases (WR 0.55 pass, 0.54 fail; score 40 pass, 39 fail). Is this sufficient? What OTHER missing-key scenarios could regress without detection (e.g., partial config with only one of the two keys, nested key typos, runtime config mutation)?

3. **Risk assessment:** What could break? Specifically — are there callers of `evaluate_hc_gates_1_to_9` that rely on the stale 60 defaults implicitly (e.g., tests using empty params and expecting FOREX to be restrictive)? Any stale docs/reports referencing 60/60 that should be updated?

4. **Observability:** If FOREX HC volume spikes after this change, how would an operator distinguish "correct broader gate capturing real edge" from "bad noise now leaking through"? Should the PR add a metrics event or a log line?

5. **Unrelated findings:** Do you see anything ELSE in the diff that wasn't described — any sneaky behavior changes, dead code revival, or test assertion loosening that's not in the commit message?

6. **Merge verdict:** APPROVE / APPROVE_WITH_NITS / REQUEST_CHANGES / BLOCK. One sentence justification, citing the most important concern.

## Output format

```
### Q1 — Correctness
<findings, 2-4 sentences>

### Q2 — Test coverage adequacy
<findings>

### Q3 — Risk assessment
<findings>

### Q4 — Observability
<findings>

### Q5 — Unrelated findings
<findings>

### Verdict: <APPROVE | APPROVE_WITH_NITS | REQUEST_CHANGES | BLOCK>
<one-sentence justification>
```
