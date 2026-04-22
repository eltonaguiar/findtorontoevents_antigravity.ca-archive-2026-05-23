# FinRL / rl_agent Policy Collision Reconciliation

**Date:** 2026-04-22
**Author:** Claude Opus 4.7 (research-only, no files modified)
**Status:** Proposal — awaiting user verdict

---

## Executive Summary (verdict)

**VERDICT: DUAL_SIDECAR — with explicit, tightened gates.**

1. `alpha_engine/finrl_agent.py` (2026-04-21, 739 lines) is a **cleaner re-implementation of the same class of thing** as `rl_agent/` (gym env + PPO policy over trading env), shipped sidecar-only with zero prod imports.
2. The 2026-03-16 deprecation was justified by *data pollution* in cross-aggregation + *negative Sharpe on all 5 pairs* in `rl_agent/data/training_summary.json` (BTC −4.33, ETH −2.74, SOL −1.61, BNB −1.43, DOGE −2.22; all returns negative). Those failure modes are **not** yet re-addressed.
3. Gemini Antigravity's FinRL revival is consistent with the 5-agent consensus (`ml_integration_report.md:74`) only if we treat RL as **offline portfolio optimization**, never live signals.
4. Killing `finrl_agent.py` is wasteful (tests pass 14/14, code is cleaner). Reviving `rl_agent/` wholesale is worse (known-losing weights shipped in `rl_agent/models/*.npz`).
5. DUAL_SIDECAR preserves both, forbids prod wiring without re-audit, and adds explicit `DUAL.md` so the next agent doesn't re-trigger this collision.

---

## Structural Comparison

| Aspect | `rl_agent/` (OLD, deprecated 2026-03-16) | `alpha_engine/finrl_agent.py` (NEW, 2026-04-21) |
|---|---|---|
| Algorithm family | PPO only (numpy-only, no torch) | PPO/SAC/DQN via stable-baselines3 + rule-based fallback |
| Env class | `CryptoTradingEnv` (trading_env.py, 199 lines) | `TradingEnv` (finrl_agent.py:75-264) |
| Action space | 3 discrete: HOLD/BUY/SELL | 5 discrete: strong_sell / sell / hold / buy / strong_buy |
| Observation | 6-dim vector: [ret_5, ret_20, vol_20, rsi, pos, pnl] | (lookback=20, n_feat+2) tensor with 8 features + pos + unrealized_pnl |
| Reward shaping | pnl − λ·drawdown | pnl − trading_cost − risk_penalty·|position| (Sharpe-aware) |
| Library dep | numpy-only prototype (NO backprop; hand-coded pseudo-gradients in `ppo_agent.py:107-161`) | gymnasium + stable-baselines3 (proper autograd) |
| Agent class | `SimplePPOAgent` (6.4KB, "PROTOTYPE for experimentation") | `RLAgent` + `_TradingEnvGymWrapper` for SB3 |
| Fallback on missing deps | None (crashes) | Graceful: rule-based momentum+RSI agent still runs |
| Test coverage | `tests/test_rl_agent.py` (2.1KB, basic) | `tests/test_finrl_agent.py` (6.3KB, 14 tests incl. gym wrapper) |
| Trained weights present | Yes: 5 `.npz` files, all **negative-Sharpe** | None yet (never trained in prod) |
| Workflow | `.github/workflows/rl-agent-ppo.yml` (`if: false` since 2026-03-16) | No workflow exists |
| Prod imports | Exactly 1: `baby_strategies/rl_adaptive_strategy.py:26` (wrapped in try/except, logs "disabled") | **Zero** prod imports |

**Verdict on cleanliness:** `finrl_agent.py` is materially cleaner — it uses real autograd via SB3 instead of hand-coded numerical gradients, has graceful degradation, better tested, Sharpe-aware reward, and richer action/observation spaces.

**Verdict on class-of-thing:** Same class. Both are PPO-over-custom-gym-env trading agents. `finrl_agent.py` is effectively a from-scratch replacement, not an extension.

---

## Failure Modes from ml_integration_report.md §6 (RL)

Verbatim from `alpha_engine/data/ml_integration_report.md:68-74`:

1. **Production environment blocker:** "requires stable-baselines3 + gym (not installed)" — **`finrl_agent.py` solves this** via graceful SB3 import + rule-based fallback.
2. **GitHub Actions infeasibility:** "training needs millions of steps … impossible in 2 min" — **NOT solved.** `finrl_agent.py` defaults to 50k timesteps (`train_rl_agent` line 623), which is *faster* but still training-heavy for a hosted runner. Inference is fine; training is not a fit.
3. **Research-backed skepticism:** "In live trading, rarely and consistently [profitable]" — **NOT solved.** No change in evidence base.
4. **Correct niche:** "RL excels at portfolio allocation (position sizing), not signal classification" — `finrl_agent.py` still targets per-symbol actions, **not portfolio allocation**. This is the same architectural mismatch.

Plus the **deprecation-specific** failure modes from `rl_agent/DEPRECATED.md`:

5. **Stale picks polluting active dashboard** — caused by `cross_aggregation/aggregator.py` SYSTEM_PATHS entry. Already commented out at line 130 of aggregator.py. **`finrl_agent.py` is not wired into aggregator.py**, so this is pre-emptively avoided.
6. **Cross-aggregation consensus pollution** — same source. Same mitigation.
7. **Training-summary evidence of failure:** `rl_agent/data/training_summary.json` (2026-03-04) shows every pair trained to **negative Sharpe** (best was BNB at −1.43). This is damning evidence the OLD implementation never reached positive expectancy; no re-audit has happened.

---

## Cross-References That Would Need Cleanup

### If DUAL_SIDECAR (recommended)
- Add `alpha_engine/finrl_agent.py` header comment: "SIDECAR ONLY — see reports/FINRL_RL_AGENT_RECONCILIATION_2026_04_22.md"
- Write `rl_agent/DUAL.md` explicitly stating both exist, neither is wired, revival requires revisiting §6 of ml_integration_report.md AND re-training on real data with positive-Sharpe proof.

### If REVIVE_VIA_FINRL (NOT recommended — see "What NOT to do")
Dangling refs that would break or need surgery:
- `cross_aggregation/aggregator.py:129-130` — comment reinstated as active path pointing to NEW finrl output.
- `cross_aggregation/consensus_dashboard.html:192` — description correct-ish, points to "PPO Agent".
- `cross_aggregation/SYSTEM_ARCHITECTURE.md:45,70` — rl_agent_ppo row (currently 1 pick, 100% WR of 1 = noise).
- `audit_dashboard/template.html:2513,2600` — dashboard references "Reinforcement Learning Agent".
- `.github/workflows/rl-agent-ppo.yml:18` — `if: false` → `if: true`, **but** change `python -m rl_agent.train` to call the new agent. Commit/push block at lines 66-77 also needs new paths.
- `baby_strategies/rl_adaptive_strategy.py:26` — `from rl_agent.production_scanner import RLProductionScanner` — `production_scanner.py` is in OLD rl_agent/, not finrl. Would need to port or add shim.
- `audit_trail/backfill.py:885` — `("rl_agent/data/rl_agent.db", "rl_agent_db")` — DB path referenced but directory listing shows no `rl_agent.db` file (ghost reference already).
- `updates/index.html:13075` — doc ref to `python -m rl_agent.train`.

### If KILL_FINRL (NOT recommended — see "What NOT to do")
- Delete `alpha_engine/finrl_agent.py` (739 lines, 26KB)
- Delete `tests/test_finrl_agent.py` (6.3KB, 14 passing tests)
- Update `updates/2026-04-22-eight-integration-modules.md:72-79` (row 7 of integration inventory)
- Update `updates/2026-04-22-integration-roadmap-and-qa-plan.md:26,157`

### If HYBRID
- Port `finrl_agent.py` contents into `rl_agent/finrl_agent.py` (or replace `rl_agent/ppo_agent.py` + `rl_agent/trading_env.py`)
- Delete `alpha_engine/finrl_agent.py` after port verified
- Retract DEPRECATED.md → replace with STATUS.md documenting migration
- Re-enable workflow (but see workflow cross-refs above)

---

## Action List — DUAL_SIDECAR (recommended)

1. **Create `rl_agent/DUAL.md`** with:
   - Pointer to this report.
   - Explicit statement: "Both `rl_agent/` (deprecated, numpy PPO, negative-Sharpe models) and `alpha_engine/finrl_agent.py` (sidecar, SB3-based) coexist. Neither is wired to production."
   - Re-wiring gate: "Do NOT import either into `cross_aggregation/aggregator.py`, scanner, or any scheduler until: (a) re-audit of the 7 failure modes in `reports/FINRL_RL_AGENT_RECONCILIATION_2026_04_22.md`, (b) training run producing positive Sharpe on at least 3 of 5 pairs on held-out data, (c) output schema compatible with `dashboard_data.json`."
2. **Annotate `alpha_engine/finrl_agent.py` module docstring** (line 1-26) with `SIDECAR ONLY` banner + pointer to DUAL.md.
3. **Keep `DEPRECATED.md` as-is** for `rl_agent/`. Add a one-line cross-reference at the bottom: "See `rl_agent/DUAL.md` for the 2026-04-21 `finrl_agent.py` re-implementation status."
4. **Ghost-reference cleanup (low-risk, optional):** `audit_trail/backfill.py:885` references `rl_agent/data/rl_agent.db` which does not exist. Either create empty stub or remove tuple.
5. **Do NOT delete** either tree. Do NOT re-enable `.github/workflows/rl-agent-ppo.yml`. Do NOT wire `finrl_agent.py` into aggregator / scanner / dashboard generator.
6. **Peer coordination:** `set_summary` + broadcast DUAL.md so Gemini Antigravity (who recommended FinRL revival) sees the constraint before issuing a PR.

---

## What NOT to Do (wrong-verdict risks)

### If user picks KILL_FINRL
- Do **not** assume deleting the new file closes the collision. The underlying policy question ("do we want RL?") stays open, and the next agent (Gemini Antigravity already has an open recommendation) will re-introduce a third implementation. Instead, write a one-line policy in `ml_integration_report.md` closing RL permanently.
- Do **not** delete `rl_agent/DEPRECATED.md` — that's the only artifact stating policy.
- Do **not** leave `tests/test_finrl_agent.py` behind; orphan imports will break CI.

### If user picks REVIVE_VIA_FINRL
- Do **not** flip `if: false` → `if: true` on the workflow without first addressing the point that the workflow calls `python -m rl_agent.train`, which refers to the OLD code path. Running the OLD `train.py` will regenerate the known-negative-Sharpe `.npz` weights and repolute cross-aggregation.
- Do **not** delete `rl_agent/` before auditing `baby_strategies/rl_adaptive_strategy.py:26` — it imports from `rl_agent.production_scanner`, which does not exist in `alpha_engine/finrl_agent.py`. You'd break a (currently silently-disabled) strategy loader.
- Do **not** retract DEPRECATED.md until `finrl_agent.py` has at least one real-data training run producing positive Sharpe. Without that, you're retracting a correct policy.
- Do **not** re-add `"rl_agent": "rl_agent/data/active_picks.json"` to `cross_aggregation/aggregator.py:130` — that was the specific mechanism that caused dashboard pollution. The new system should write to a **new** path (e.g., `alpha_engine/data/rl_picks.json`) with a new SYSTEM_PATHS key.

### If user picks HYBRID
- Do **not** port `finrl_agent.py` into `rl_agent/` without deleting the legacy `.npz` models first. Leaving negative-Sharpe weights in `rl_agent/models/` alongside new code invites accidental `load()` calls.
- Do **not** keep both `SimplePPOAgent` (numpy) and `RLAgent` (SB3) in the same package; the numpy version is explicitly marked "PROTOTYPE for experimentation" and lacks real backprop.

### If user picks DUAL_SIDECAR (recommended)
- Do **not** skip the `DUAL.md` artifact. Without it, a third Claude instance will re-trigger this exact collision in 2-3 weeks.
- Do **not** let `finrl_agent.py` gain prod imports silently. Add `py_compile`-level test that greps for `from alpha_engine.finrl_agent` in non-test files and fails CI if found, OR document the gate in DUAL.md and rely on the peer-coordination protocol.

---

## References

- `rl_agent/DEPRECATED.md` (2026-03-16, 906 bytes)
- `alpha_engine/finrl_agent.py` (2026-04-21, 26KB, 739 lines)
- `rl_agent/ppo_agent.py` (6.4KB, `SimplePPOAgent`)
- `rl_agent/trading_env.py` (6.9KB, `CryptoTradingEnv`)
- `rl_agent/trainer.py` (322 bytes, mock-only stub — not real PPO)
- `rl_agent/data/training_summary.json` (negative-Sharpe evidence, 2026-03-04)
- `alpha_engine/data/ml_integration_report.md:68-74` (5-agent RL consensus: "NOT RECOMMENDED NOW")
- `cross_aggregation/aggregator.py:129-130` (clean deprecation comment)
- `.github/workflows/rl-agent-ppo.yml:18` (`if: false` gate)
- `tests/test_finrl_agent.py` (14 passing tests)
- `baby_strategies/rl_adaptive_strategy.py:26` (graceful-fallback consumer of OLD `rl_agent/production_scanner`)
- `updates/2026-04-22-eight-integration-modules.md:72-85` (FinRL ship note, acknowledges bug fixes applied pre-ship)
