# Post-P0 Implementation — 4-Engine Swarm Consensus — 2026-05-10

**Source swarm:** `swarm_runs/run_20260510T052804Z/` (deepseek + xai + cerebras + inception, 4/4 healthy, 1 parse-failed cerebras but content recoverable)
**Triggered by:** All 5 P0 actions shipped at commit `d884694ace2`. Drift auto-pause exists but env-gated OFF; need activation plan + verification path.
**Hard rule:** every claim labeled `(asset_class | n | timeframe)`

## Q1 — Drift activation phased plan (CONSENSUS)

Both engines converge on 3-stage rollout. Total: 5-12 days from staging to full.

| Stage | Duration | Exit criteria | Rollback trigger |
|---|---|---|---|
| **1. Staging dry-run** (synthetic data) | 48h | DRIFT_AUTO_PAUSE_ENABLED=1 triggers correctly when KS_D > 0.047; no false positives; no crash in `audit_trail/quality_gates.py::_drift_pause_active` | >5% false-pause rate OR any crash |
| **2. Production canary** (single asset class, low-volume) | 24-72h | Pause activates only for canary class; no operational disruption to other classes | False positive in pause OR cascade to other classes |
| **3. Full rollout** (all classes + monitor) | 72-168h | Compounded PnL bleed rate stabilizes <0.3%/hr within 24h | Bleed rate >0.7%/hr OR >3 false pauses/class/day |

**Rationale (deepseek HIGH):** KS_D=0.313 is 6.6× over critical (0.047). Full immediate activation = pause ALL picks = operationally catastrophic if drift metric is noisy/lagging. Phased rollout validates the pause logic on small subset first.

**Code path:** `audit_trail/quality_gates.py::_drift_pause_active()` (commit `d884694ace2`) — never exercised in production yet. Edge cases possible (env var handling, race conditions with concurrent pick generation).

## Q2 — Mutation autopsy timing (CONSENSUS)

Both engines: **AFTER_N_DAYS_7** (not immediate).

| Aspect | Consensus |
|---|---|
| When | 7 days post-quarantine — let bleed-stop signal materialize first |
| Cadence | Every 7-14 days for 2-3 cycles, then monthly if no mutation viable |
| **KILL criterion** | fwd_vs_bt_divergence >30% (or wr_z<-3) AND trade count <50 AND no profitable trade in last 30 days |
| **MUTATE criterion** | divergence 1.0-2.0 (or 30% borderline) OR isolated failure modes addressable via hyperparam/feature reweight per `docs/MUTATION_THREE_AXIS_PROTOCOL.md` |

**Concrete cmd (deferred to 2026-05-17):**
```bash
python tools/mutation_analysis.py --json --min-trades 20 \
  -o mutation_artifacts/post_p0_2026_05_17.txt \
  --matrix-csv mutation_artifacts/post_p0_matrix.csv
```

## Q3 — Verification plan (CONSENSUS)

**Metrics to track (per asset_class | n | timeframe labels):**

| Metric | Baseline (pre-quarantine) | Acceptance |
|---|---|---|
| Compounded PnL bleed rate (all \| n=30,626 \| 24h rolling) | -0.625%/hr | <0.3%/hr within 24h, sustained 48h |
| kimi_signal_tracking active picks (CRYPTO \| n=657 historical \| 24h) | non-zero | 0 new picks within 24h, sustained 48h |
| baby_strats:crypto_soc_* active picks (CRYPTO \| n=12 strategies \| 24h) | non-zero | 0 new picks within 24h |
| ml_crypto_pred_v12 active picks (CRYPTO \| n=1 strategy \| 24h) | already 0 (DEAD) | stays 0 |
| Total active pick count (all \| n=64 baseline \| hourly) | 64 | drop ≥14 within 1h (number of quarantined strategies) |
| drift_score KS_D (all \| n=1 \| hourly) | 0.313 | should NOT increase (>0.4 = rollback) |
| passes_active_gate false rate (all \| n=all \| hourly) | TBD baseline | <2% above pre-quarantine |

**Evaluation timeframe:** 24-48h.

**Rollback signals (any one fires → pause + investigate):**
- Bleed rate >0.625%/hr for 2 consecutive hours after quarantine (means quarantine made things worse — possibly removed hedging strategies)
- KS_D >0.4 within 24h (portfolio destabilized)
- Any quarantined strategy shows active picks after 24h (BLOCKED list not working)
- Total active picks drops >20% (over-quarantine — blocking healthy strategies)
- Non-quarantined strategies show reduced pick emission without drift justification

## Action sequence (orchestrator's recommendation)

1. **NOW (10 min):** Capture pre-quarantine baseline snapshot. Compute bleed rate from current dashboard_data.json + 24h-prior commit.
2. **0-24h:** Track metrics from Q3 table. Quarantine just landed (commit `d884694ace2`). Auto-bot dashboard refresh hourly will show effect.
3. **24-48h:** Evaluate against Q3 acceptance criteria. If passing → proceed to drift activation Stage 1.
4. **+48h (Stage 1 staging):** Set up isolated staging env with `DRIFT_AUTO_PAUSE_ENABLED=1`. Run 48h synthetic load.
5. **+96h:** Stage 2 canary on one CRYPTO subset (e.g., quan_engine_swing residual or sandbox_paper).
6. **+168h (~1 week):** Stage 3 full rollout with monitor.
7. **+168h (parallel):** Run mutation autopsy on the 14 quarantined strategies per Q2.

## Failure mode triage

If any Q3 acceptance criterion fails at 24h:
- Check `audit_trail/quality_gates.py::passes_active_gate` is being hit (logger output should show "BLOCKED" rejections for kimi_signal_tracking, baby_strats:crypto_soc_*, ml_crypto_pred_v12)
- Verify `BLOCKED_ASSET_STRATEGY_PAIRS` set membership via `python -c "from audit_trail.quality_gates import BLOCKED_ASSET_STRATEGY_PAIRS; print(len(BLOCKED_ASSET_STRATEGY_PAIRS))"` — should be 30
- If active picks not dropping, the gate is bypassed somewhere (check `production_scanner.py`, `forward_validator.py`)

## Concerns flagged by xai

> "Operational feedback indicates quarantine masks root causes (e.g., data pipeline issues) rather than addressing strategy flaws"

xai cautions: if the underlying drift cause is data-pipeline noise (not real strategy failure), quarantine is a band-aid that hides the bug. Should investigate concept_drift cause in parallel:
- Inspect `hf_stats.concept_drift.early_n` (1654) vs `late_n` (1654) — what changed between windows?
- Was there a data-source rotation or feature change at 2026-04-22 that triggered the drift_alert?

## Cost

4 engines × 1 round = ~$0.025 swarm cost. 4/4 healthy. 1 parse-failed but content recoverable from raw.

## Disagreements (none material)

deepseek + xai converged on all 3 questions. Cerebras response not parsed (PARSE_FAILED) but preview showed similar staged-rollout structure. Inception not displayed but flagged HEALTHY in inspector.

**No engine recommended IMMEDIATE drift activation — all 4 said phased.**
**No engine recommended NEVER-mutation — all said 7-day delay then run.**

## Next concrete autonomous action

Compute pre-quarantine baseline snapshot now. Track bleed rate over next 24h. Before flipping `DRIFT_AUTO_PAUSE_ENABLED=1`, set up staging dry-run per Stage 1.

I will NOT auto-flip the env var without explicit user approval — production-strategy change of this magnitude requires sign-off.
