# 2026-04-19 — Antigravity strategy integration (ARE_LONG, RC_LONG, SWEEP_SHORT)

## What was broken / missing
The repository had an Antigravity adapter pipeline, but it did not include strategy implementations and scanner wiring for the new engine-style ideas requested from the external scanner design:
- ARE_LONG (accumulation reclaim expansion)
- RC_LONG (recovery continuation)
- SWEEP_SHORT (liquidity sweep rejection short)

## What I changed
1. Added three new baby strategy modules:
   - `baby_strategies/are_engine.py` (`ARELongStrategy`)
   - `baby_strategies/rc_engine.py` (`RCLongStrategy`)
   - `baby_strategies/sweep_engine.py` (`SweepShortStrategy`)

2. Added scanner adapters and registry wiring in `alpha_engine/antigravity_strategies.py`:
   - `ag_are_long`
   - `ag_rc_long`
   - `ag_sweep_short`
   - Exported all three through `ANTIGRAVITY_STRATEGIES`

3. Added strategy-family metadata so routing/gating systems can classify them:
   - `alpha_engine/config.py`
   - `alpha_engine/regime_router.py`

4. Updated strategy catalog docs:
   - `docs/ALL_STRATEGIES.md` (Antigravity section now includes 7 entries)

5. Added focused integration tests:
   - `tests/test_antigravity_new_adapters.py`

## How it was verified
Executed:
- `python3 -m pytest tests/test_antigravity_new_adapters.py -q` → **4 passed**
- `python3 -m pytest tests/test_validation_gate.py tests/test_conviction_stack.py tests/test_risk_policy_loader.py -q` → **64 passed**

Environment notes:
- Installed `pytest` and `pandas` locally in the agent environment to run tests.
