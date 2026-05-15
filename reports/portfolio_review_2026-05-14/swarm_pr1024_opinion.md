# Swarm Second-Opinion — PR #1024 (Hermes symbol-blocks)

- **PR**: https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/pull/1024
- **Branch**: `feat/hermes-symbol-blocks-2026-05-14` @ `01b315092eb`
- **Why we swarmed**: Hermes session had 45+ context compactions; prior phantom-work history (`memory/project_hermes_phantom_work_2026-05-09`).
- **Swarm**: 4-engine paid-API run via `tools/swarm/swarm_run.py --engines cerebras,deepseek,xai,claude`. 4/4 returned. Cost ~$0.14. Output dir: `swarm_runs/pr1024_eval/`.

## Live evidence baseline (computed from `audit_dashboard/data/dashboard_data.json::picks.recent_closed`, n=3500, 2026-05-14)

```
SYMBOL          N    W    L    WR%     PF    PnL_sum   Verdict-from-data
CT=F           39   34    5   87.2  10.94   +155.69    *** WINNER (PF 10.94) — NOT a bleeder ***
AUDJPY=X        8    5    3   62.5   2.45    +2.98     *** WINNER ***
NZDJPY=X        4    2    2   50.0   2.01    +0.79     *** WINNER, n=4 ***
CADJPY=X        4    2    2   50.0   1.70    +0.42     *** WINNER, n=4 ***
GBPJPY=X        5    3    2   60.0   1.29    +0.28     *** NET POSITIVE ***
IWM            19    8   11   42.1   0.49   -11.88     true bleeder, n borderline
GLD            12    4    8   33.3   0.64    -6.33     true bleeder, n=12; held in theswarm
EURJPY=X        8    2    6   25.0   0.24    -2.02     bleeder, n=8
USDJPY=X       13    4    6   30.8   0.78    -0.76     weakly negative, n=13
KC=F            2    0    2    0.0   0.00    -5.91     n=2 — too small
CL=F            4    1    3   25.0   1.03    +0.27     ~breakeven, n=4
SI=F            3    0    3    0.0   0.00    -3.93     n=3
GC=F            3    0    3    0.0   0.00    -1.41     n=3
TRXUSDT         0   recent_closed=0; 2 OPEN in active_raw; 397 refs elsewhere
MATICUSDT       0   recent_closed=0; PR claim "-10,064% PnL" UNVERIFIED at this surface
CENC,GFI,BTU,AGQC,VER,MGM,CHW,OPRA,PLTR,PCRX
                all 0 rows in recent_closed — ZERO evidence basis for permanent block
```

## Per-engine verdict (one paragraph each)

- **cerebras** (4.6s) — MERGE-WITH-FIX. Flags 5 false-positive blocks (CT=F, AUDJPY=X, NZDJPY=X, CADJPY=X, GBPJPY=X). Calls 10 EQUITY blocks "unsupported by data shown" and rejects them outright. Identifies the `seen_ids`/phantom-ack issue in `mysql_trading_sync.py` as a real correctness bug. Calls the `'sandbox'` token an observability regression. Wants stub mutations deleted. Proposes a 6-step staging protocol with audit-table dual-mode logging.

- **deepseek** (10.3s) — MERGE-WITH-FIX. Same 5 false positives + 10 zero-evidence equities. **Disagrees with cerebras on phantom-ack**: says "seen_ids is already populated above the loop" so the `continue` is fine. (Verified: `seen_ids = set()` is per-invocation, line 477; `seen_ids.add(pid)` is at line 482, BEFORE the block at 484 — so cerebras+xai+claude are correct that the blocked pick consumes a within-run dedup slot, but it's a within-run-only effect since `seen_ids` is loop-local.) Recommends distinct `'symbol_blocked'` reject token and delete-the-stubs.

- **xai** (83.0s) — HOLD (the only HOLD verdict). Says the false-positive density, missing n-floor, and observability + phantom-ack questions together exceed merge-with-fix tolerance. Wants the entire block list rebuilt data-driven from `asset_class_health` before any merge. Concedes that a narrowly-scoped MERGE-WITH-FIX is viable if all P0/P1 items above are fixed.

- **claude** (191s) — MERGE-WITH-FIX. Consolidates the other three into an 8-item P0/P1 fix table (see below). Strongest on the `seen_ids` data-integrity diagnosis. Confirms the SQL trigger architecture is sound; the deployment plan + block list are what need fixing.

## Cross-engine consensus table (block each symbol? Y = keep block / N = unblock / `?` = insufficient evidence)

| Symbol | Live PF | n | cerebras | deepseek | xai | claude | Consensus |
|---|---|---|---|---|---|---|---|
| CT=F | 10.94 | 39 | N | N | N | N | **UNBLOCK (4/4)** |
| AUDJPY=X | 2.45 | 8 | N | N | N | N | **UNBLOCK (4/4)** |
| NZDJPY=X | 2.01 | 4 | N | N | N | N | **UNBLOCK (4/4)** |
| CADJPY=X | 1.70 | 4 | N | N | N | N | **UNBLOCK (4/4)** |
| GBPJPY=X | 1.29 | 5 | N | N | N | N | **UNBLOCK (4/4)** |
| IWM | 0.49 | 19 | Y | Y | ? | Y | KEEP block (3/4, borderline) |
| GLD | 0.64 | 12 | Y | Y | ? | Y | KEEP block (3/4, but held in theswarm — see callout) |
| EURJPY=X | 0.24 | 8 | Y | Y | ? | Y | KEEP block (3/4) |
| USDJPY=X | 0.78 | 13 | ? | ? | ? | ? | INSUFFICIENT n |
| KC=F, CL=F, SI=F, GC=F | mixed | 2-4 | ? | ? | ? | ? | INSUFFICIENT n (4/4) |
| TRXUSDT, MATICUSDT | n/a | 0 closed | ? | ? | ? | ? | UNVERIFIED at this surface (4/4) |
| 10 EQUITY symbols | n/a | 0 | N | N | N | N | **UNBLOCK or move to monitor-only (4/4)** |

## Divergence callouts

1. **`seen_ids` phantom-ack** — 3/4 (cerebras, xai, claude) flagged it as a real data-integrity bug; deepseek dismissed it. **Verified on disk**: `seen_ids = set()` is loop-local at line 477 and `.add(pid)` runs at line 482, before the block at line 484. The within-run-dedup slot is consumed but `seen_ids` does NOT persist across invocations, so the impact is bounded to within-run. Still worth fixing for clarity — move `seen_ids.add()` after the block check.
2. **Verdict severity** — 3/4 MERGE-WITH-FIX, 1/4 HOLD (xai). xai's HOLD is conditional and converts to MERGE-WITH-FIX if all P0/P1 are addressed.
3. **GLD callout** — GLD is named in the project's `theswarm` portfolio (per task brief). Blocking GLD permanently locks the system out of a current-held asset class line. Engines did not weigh this; treat as a P1 product concern.

## Final recommendation: **MERGE-WITH-FIX** (3/4 majority, xai conditional)

Required fixes before merge:

| # | Fix | File | Severity |
|---|-----|------|----------|
| 1 | Remove `CT=F` from BLOCKED_COMMODITY (PF 10.94 winner) | `tools/block/symbol_blocker.py` | **P0** |
| 2 | Remove `AUDJPY=X`, `NZDJPY=X`, `CADJPY=X`, `GBPJPY=X` from BLOCKED_FOREX | `tools/block/symbol_blocker.py` | **P0** |
| 3 | Remove 10 EQUITY symbols with n=0 evidence (or move to monitor-only list) | `tools/block/symbol_blocker.py` | P1 |
| 4 | Verify TRXUSDT/MATICUSDT "-10,064% PnL" claim from another surface OR drop the block | `tools/block/symbol_blocker.py` | P1 |
| 5 | Move `seen_ids.add(pid)` AFTER block check (line 482→ after 484) | `alpha_engine/mysql_trading_sync.py` | P1 |
| 6 | Return distinct `'symbol_blocked'` token (not `'sandbox'`) for observability | `signal_aggregator/picks_router.py` | P1 |
| 7 | Delete `mutations/inverse_alpha_engine.py` + `mutations/regime_gate_cta.py` | `mutations/` | P1 |
| 8 | Staging-trigger test with dual-mode logging + rollback runbook before pointing at `ejaguiar1_stocks` | `tools/admin/deploy_mysql_trigger.py` | P1 |
| 9 | Flag GLD product impact (held in `theswarm`) before permanent block | review | P2 |

The two production-gate mechanisms (router-side `_validate_symbol`, MySQL-sync `_is_symbol_blocked`) and the MySQL trigger architecture are sound. The PR's vulnerability is its hand-picked block list, not its plumbing.

---

Artifacts: `swarm_runs/pr1024_eval/{cerebras,deepseek,xai,claude}.json.raw.txt`, `_summary.json`.
