# PR Review — `fix/hc-forex-fallback-parity` (2026-04-21)

**Reviewers:** 6 Ollama Cloud models (`gpt-oss:120b`, `deepseek-v3.1:671b`, `deepseek-v3.2`, `qwen3-coder:480b`, `kimi-k2.5`, `glm-4.6`) + `superpowers:code-reviewer` subagent = 7 independent reviews.

## Verdict: APPROVE_WITH_NITS (7/7 consensus)

- 5/7 flagged nits worth addressing before/after merge
- 2/7 plain APPROVE (deepseek-v3.1, qwen3-coder)
- 0 REQUEST_CHANGES, 0 BLOCKs
- The core fix — updating 2 stale fallback literals in `evaluate_hc_gates_1_to_9` from 60→55 and 60→40 — is **correct, surgical, and restores parity** with `_EMBEDDED_DEFAULTS`, `config/hc_gate_params.json`, and the JS mirror

## The one MAJOR finding (code-reviewer subagent only; no Ollama model caught this)

**There is a 4th Python mirror the PR does not address: `tools/hc_gates_python.py`.**

It has its own `HC_GATE_PARAMS_EMBEDDED` (lines 18-41) and its own `evaluate_hc_gates_1_to_9`-shaped fallbacks at lines 315/330/340.

- Its FOREX values are already correct (55/40/50)
- **But its other embedded defaults DRIFT from the canonical contract** — e.g., `trustScoreMinCrypto: 6` vs canonical `4`; `forwardWRMinPctCrypto: 45` vs `40`; `scoreFloorCrypto: 55` vs `45`; `forwardWRMinPctEquity: 55` vs `50`; `scoreFloorEquity: 50` vs `45`

The PR's stated goal ("align Python fallback with embedded defaults, config contract, and JS") is **incomplete** while this sibling mirror diverges.

**Action:** either (a) follow-up parity commit for `tools/hc_gates_python.py` including CRYPTO/EQUITY alignment and adding it to `tools/validate_dashboard_parity.py`, or (b) delete the file if it's dead code (the grep-hit ambiguity is itself a parity hazard).

### Follow-up verification (2026-04-21, post-review)

Confirmed `hc_gates_python.py` is **live code**, not dead. Imported by:
- `.github/workflows/hc-parity.yml` (weekly Monday 15:00 UTC CI + PR trigger on `hc_filter.js`/`hc_gates_python.py` changes)
- `tools/hc_parity_test.py` (the parity test itself)
- `audit_trail/feed_membership.py`
- `tools/audit_data_health_pipeline.py`

The file's purpose (per its docstring) is to be a **Python port of `audit_dashboard/hc_filter.js`** — a parity mirror for the JS implementation, distinct from `dashboard_hc_rules.py` (which is the general Python HC API). `validate_dashboard_parity.py` does **NOT** cover it by name (grep confirmed).

Concrete drift table (hc_gates_python.py `HC_GATE_PARAMS_EMBEDDED` vs canonical `config/hc_gate_params.json` + `dashboard_hc_rules.py._EMBEDDED_DEFAULTS` + `hc_filter.js HC_GATE_PARAMS_EMBEDDED`):

| Key | `hc_gates_python.py` | Canonical | Delta |
|---|---:|---:|---:|
| `trustScoreMinCrypto` | **6** | 4 | +2 (stricter, blocks more CRYPTO) |
| `forwardWRMinPctCrypto` | **45** | 40 | +5pp (stricter) |
| `forwardWRMinPctEquity` | **55** | 50 | +5pp (stricter) |
| `scoreFloorCrypto` | **55** | 45 | +10 (stricter) |
| `scoreFloorEquity` | **50** | 45 | +5 (stricter) |
| `scoreFloorForex` | 40 | 40 | 0 ✓ |
| `forwardWRMinPctForex` | 55 | 55 | 0 ✓ |
| `forexRelaxedWRMinPct` | 50 | 50 | 0 ✓ |

FOREX is clean. CRYPTO/EQUITY defaults are stricter — so if the parity CI runs with an empty `params` dict (or one missing CRYPTO/EQUITY keys), it would show JS passing picks that the Python port rejects. That would either make `hc-parity.yml` fail, or fail to catch the drift depending on how the test is structured. Next step for the peer: look at `tools/hc_parity_test.py` to see whether it always loads the full canonical config (masking the drift) or uses a bare `HC_GATE_PARAMS_EMBEDDED` check (which would have already flagged this).

**Concrete 3-line patch for the follow-up commit:**

```python
# tools/hc_gates_python.py:22-37 — align to 2026-04-14 calibration
    "trustScoreMinCrypto": 4,      # was 6
    "forwardWRMinPctCrypto": 40,   # was 45
    "forwardWRMinPctEquity": 50,   # was 55
    "scoreFloorCrypto": 45,        # was 55
    "scoreFloorEquity": 45,        # was 50
```

And add to `tools/validate_dashboard_parity.py`: a case that asserts `hc_gates_python.HC_GATE_PARAMS_EMBEDDED` equals the union of the JS embedded dict + a known set of keys, so this drift class can never recur silently.

## MINOR nits (≥2 reviewers each)

| # | Finding | Supporters |
|---|---|---|
| 1 | Regression test pops **both** FOREX keys simultaneously — doesn't catch partial drift (only one key missing, the other present). Split into two tests. | gpt-oss:120b, kimi-k2.5, deepseek-v3.2, qwen3-coder, code-reviewer |
| 2 | No observability. If FOREX HC volume spikes, operators can't distinguish "real edge captured" from "config bug causing silent fallback." Add `hc_gate_fallback_used{asset, key}` metric or log line. | gpt-oss:120b, deepseek-v3.2, kimi-k2.5, glm-4.6 |
| 3 | `forexRelaxedWRMinPct: 50` was added to JSON in parent but the child's test doesn't validate its fallback. The auto-relax branch at line 267 still has a hardcoded `50` literal in the same drift class. | gpt-oss:120b, kimi-k2.5 |
| 4 | 5th mirror: `audit_dashboard/template.html:11447-11490` has inline `|| 55 / || 50 / || 40` fallbacks (and generated `audit_dashboard/index.html`). Currently matches but is another drift vector. | code-reviewer, kimi-k2.5 |
| 5 | Stale documentation in `docs/` and `reports/` references the old 60/60 FOREX floors. | gpt-oss:120b, deepseek-v3.1, qwen3-coder, deepseek-v3.2, glm-4.6 |

## NITS (solo calls, worth a look)

- **code-reviewer:** `trust_score=8` in tests (used to bypass Gate 2's `scoreCompoundFloor`) needs a one-line comment; future simplifiers will break Gate 2 isolation otherwise
- **deepseek-v3.2:** Test name `test_forex_fallback_defaults_match_embedded_contract` is misleading — it tests fallback behavior, not the embedded contract itself. Rename to `test_forex_fallback_values_on_missing_keys` or similar
- **gpt-oss:120b:** New `updates/2026-04-21-hc-forex-fallback-parity-hardening.md` is not linked from any doc index — discovery hazard

## Specific agreements with the parent commit's calibration direction

Every reviewer that commented on the data-calibration piece (code-reviewer, deepseek-v3.2, glm-4.6) noted that the 40/55 FOREX thresholds are **consistent with the independent `non_crypto_consensus` WR=51.7% finding** from my forensic audit (`reports/NON_CRYPTO_CONSENSUS_INVESTIGATION_2026_04_21.md`). The 60/60 clamp was suppressing real positive-edge picks; the new 40/55 band preserves them while keeping a sensible floor. Calibration direction = correct.

## Summary for PR author

**Ready to merge for stated scope.** Before merge or immediately after, please:

1. **[MAJOR]** Either align `tools/hc_gates_python.py`'s non-FOREX defaults with the canonical contract (and add it to `validate_dashboard_parity.py`), or delete it if dead
2. **[MINOR]** Split the new regression test into two — one per key — to catch partial drift; add a `forexRelaxedWRMinPct` coverage case while you're in there
3. **[MINOR]** Add one fallback-triggered log/metric line so an operational volume spike is debuggable
4. **[NIT]** Add a comment explaining why `trust_score=8` in the tests (Gate 2 bypass)
5. **[NIT]** Consider renaming the new test for accuracy
6. **[NIT]** Update stale doc refs to 60/60 FOREX in `docs/` and `reports/`

Non-blocking. Full model responses archived in `reports/_pr_review_responses_2026_04_21/`.
