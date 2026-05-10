# P5: FOREX Kill-List Policy Swarm Consensus — 2026-05-09

**Run:** `swarm_runs/run_20260510T005925Z/`
**Engines:** deepseek, xai, cerebras, inception (all healthy)
**Question:** Should we re-block `myfxbook_retail_contrarian` + `forex_rsi2_mean_reversion` (Option A), update the test (Option B), or another path?

## Vote tally

| Engine | Recommendation | Confidence | Key reasoning |
|---|---|---|---|
| cerebras | **Option A (re-block)** | HIGH | "Smallest-effort, lowest-risk change that brings the test suite back to green right now... unblock comments are a *temporary* note, not a permanent policy change. Until the resolver fix is proven, the safest stance is to keep the original block-list." |
| inception | **Option A (re-block)** | HIGH | "Safest, fastest-to-recover path that respects the documented 'temporary unblock' while keeping the test-suite green." |
| xai | **Option A** (cautious lean) | MEDIUM | Re-block is "Low effort + High reversibility" but flags Medium risk if resolver fix has actually improved the strategies (unverified). |
| deepseek | **NEEDS_INVESTIGATION first** | HIGH | "We cannot verify [the resolver fix] from the prompt context... critical dependency for any decision." Argues test-as-spec pattern means user wants policy enforced. |

**Consensus: 3/4 lean Option A (re-block).** deepseek dissents only by demanding resolver-fix verification first — but agrees that the user's prior reversion of the test edit is a strong signal AGAINST Option B.

## Path forward (consensus)

### Immediate (5 min, P0 unblock)

**Apply Option A:** uncomment the 2 strategies in `alpha_engine/fx_kill_switch.py:44,46`:

```python
_KNOWN_TOXIC_FOREX_STRATEGIES = frozenset({
    "myfxbook_retail_contrarian",      # Restored 2026-05-09 — pending resolver-fix verification
    "forex_rsi2_mean_reversion",       # Restored 2026-05-09 — pending resolver-fix verification
    "ema_aggressive_prop",
    "stochastic_mean_reversion_forex",
    "forex_stochastic_mr",
    "usd_index_trend_forex",
    "forex_usd_trend",
})
```

This unblocks PR #879 and all other PRs that inherited the test failure.

### Followup (within 7 days)

Per deepseek's caution + CLAUDE.md MAJOR GOAL #1 (mutate-before-kill):

1. **Verify resolver fix outcome.** Inspect `audit_dashboard/data/dashboard_data.json::performance.asset_class_health` for current FOREX numbers. If `myfxbook_retail_contrarian` or `forex_rsi2_mean_reversion` now show PF > 0.9 on clean (post-resolver-v2) data, re-unblock per the original 2026-05-08 intent.
2. **Document the verification gate.** Add a checklist file under `docs/policies/` requiring temp-unblock entries to include: re-evaluation date, owner, acceptance criteria (e.g., "PF > 0.9 on n>=20 post-resolver trades").
3. **Long-term: data-driven kill-list (Option E).** Move `_KNOWN_TOXIC_FOREX_STRATEGIES` to a YAML/JSON config with TTL/effective-date metadata. Test asserts schema, not specific names. Avoids future test/code drift entirely.

## Other 4 failing tests (independent of this fix)

This re-block fixes ONLY `test_hard_coded_list` (1/5 of the test failures). The other 4 are independent:

| Test | Independent fix needed |
|---|---|
| `test_kill_2026_05_02_live_data::test_forex_carry_momentum_in_blocklist` | Add `("FOREX", "forex_carry_momentum")` to `BLOCKED_ASSET_STRATEGY_PAIRS` |
| `test_kill_2026_05_02_live_data::test_forex_carry_momentum_active_gate_rejects` | Same — depends on blocklist above |
| `test_orphan_emitter_wire::test_collect_all_picks_reads_orphan_emitters` | Restore TLT/BOND pick to active universe (data fix, not code) |
| `test_quality_gates::test_smart_gate_uses_strategy_score_overrides_for_proven_non_crypto` | `forex_rsi2_mean_reversion` score override 30 vs current 40 — adjust score map or test expectation |

All 4 follow the same pattern: production drifted from test-as-spec. Same resolution: re-align production to test, OR update tests with explicit policy doc.

## Engine fabrication audit

All 4 engines stayed cautious + flagged what they couldn't verify:
- cerebras: "no evidence resolver fix has been verified" — correct
- inception: "no risk of breaking other code because the frozenset is only used for membership checks" — VERIFIED true (grep confirms only membership reads)
- xai: explicit "unverified in prompt" caveats throughout
- deepseek: most rigorous — refused to recommend without resolver-fix data

**Lesson:** When the question is policy-level (not just code), engines correctly refused to invent facts. Compare with the earlier GHA-fix swarm where engines hypothesized #3 root cause incorrectly because they lacked log access — there, they should have refused similarly.

## Awaiting human decision

**Apply Option A** (re-block) — yes/no?

If yes, I will:
1. Uncomment the 2 lines in `alpha_engine/fx_kill_switch.py`
2. Run `pytest alpha_engine/tests/test_confluence.py tests/test_fx_kill_switch.py -q` to verify green
3. Commit + push to `feat/audit-dashboard-enhancements-hermes-2026-05-09`
4. PR #879 CI re-runs; expect 2 more failures resolved (down to 3 of 7)

If no, deferring to strategy owner. PR #879 stays at 5 pre-existing failures (acknowledged in PR body, not blocking on me).
