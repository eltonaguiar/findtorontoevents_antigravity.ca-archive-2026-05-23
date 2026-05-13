# B9 — TradingAgents Adversarial Debate Shadow Wire-In

**Date:** 2026-05-13  
**PR branch:** feat/b9-tradingagents-shadow-wirein-2026-05-13  
**Source item:** `reports/REMAINING_ACTION_ITEMS_2026_04_30.md` row 13 (B9)

## Summary

Wires PR #543's adversarial debate sidecar into the UEPS value-screener emitter
as a 14-day shadow run. **Logs only — no picks are removed.**

## What changed

| File | Change |
|---|---|
| `alpha_engine/long_term_pick_contract.py` | Added `emit_long_term_picks()` — the shadow wiring hook |
| `alpha_engine/value_screener_runner.py` | Import + call `emit_long_term_picks(long_picks)` before `save_active_picks` |
| `tests/test_value_screener_runner.py` | 8 new tests covering flag-off no-op, flag-on stamp, never-removes-picks, exception resilience, and integration call-site |

## Design

Two env flags gate the feature independently:

| Flag | Default | Purpose |
|---|---|---|
| `UEPS_DEBATE_SHADOW` | `0` | Enables the B9 wiring — `emit_long_term_picks` enters active path |
| `UEPS_ADVERSARIAL_ENABLED` | `0` | Controls whether adversarial_debate fires LLM calls |

When `UEPS_DEBATE_SHADOW=1` and `UEPS_ADVERSARIAL_ENABLED=0` (recommended
14-day shadow start): the wiring code runs, `apply_to_picks` is called, but
`apply_to_picks` immediately returns unchanged because the inner flag is off.
This validates the import chain and call-site without spending LLM tokens.

When both flags are `1`: the debate fires, stamps `bull_thesis`, `bear_thesis`,
`adversarial_score`, `adversarial_keep` on each pick. **Picks are NEVER
removed** — the shadow wrapper catches all exceptions and returns the original
list unchanged if the debate module fails.

## Wire-Up Rule compliance

`emit_long_term_picks` is now called by `value_screener_runner.py::run()`,
which is the production UEPS emitter invoked by
`.github/workflows/value_screener_weekly.yml`. This satisfies the Wire-Up
Rule — the module now has a production caller.

## Acceptance criteria met

- [x] `UEPS_DEBATE_SHADOW` unset → zero behavior change (8 passing tests confirm)
- [x] `UEPS_DEBATE_SHADOW=1` → debate fields stamped, no picks removed (tests confirm)
- [x] Exception in debate module → original picks returned (test confirms)
- [x] Integration test confirms `emit_long_term_picks` called exactly once per `run()`

## Shadow run plan

1. Enable `UEPS_DEBATE_SHADOW=1` in `value_screener_weekly.yml` env (no `UEPS_ADVERSARIAL_ENABLED` yet)
2. After 7 days: verify logs show "[B9 shadow] running adversarial debate" lines
3. Enable `UEPS_ADVERSARIAL_ENABLED=1` for actual LLM calls
4. After 14 days: review `adversarial_keep` distribution; if `adversarial_keep=True` fraction > 60%, consider promoting to filter mode (new PR)
