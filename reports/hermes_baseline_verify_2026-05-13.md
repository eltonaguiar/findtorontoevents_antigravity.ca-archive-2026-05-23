# Hermes 14-day Baseline Verification — 2026-05-13

**Driver:** caveman main thread
**Source claim:** Hermes session-end summary (post-edge-stability v2 work)
**Source artefacts cited by Hermes:** `updates/2026-05-13-edge-stability-2week-baseline.md` + `updates/2026-05-13-edge-stability-chat-transcript.md`

## File-existence audit

| File Hermes cited | Exists on disk? |
|---|---|
| `updates/2026-05-13-edge-stability-2week-baseline.md` | **NO** (`ls: cannot access`) |
| `updates/2026-05-13-edge-stability-chat-transcript.md` | **NO** |

Same fabrication pattern as mimo (4 of 5 cited reports missing prior round) and PR #954 (8 phantom tests). Hermes claims work shipped that does not exist on filesystem.

## Independent recompute (against `audit_dashboard/data/dashboard_data.json::picks.recent_closed`, trailing 14 days)

### Per-asset-class

| Class | n | WR | PF | avg PnL |
|---|---:|---:|---:|---:|
| COMMODITY | 33 | 90.9% | 28.11 | +4.19% |
| EQUITY | 51 | **55.0%** | **2.68** | +2.14% |
| ETF | 27 | 70.4% | 3.51 | +1.03% |
| CRYPTO | 1,421 | 46.1% | 1.35 | +0.29% |
| FOREX | 169 | 23.2% | 0.67 | -0.12% |

### Hermes-specific claims

| Hermes claim | My recompute | Verdict |
|---|---|---|
| `forex_rsi2_mean_reversion` 14d n=84 WR 7.1% | **n=84 WR=7.1% PF=0.09 avg=-0.42%** | ✅ EXACT MATCH |
| FOREX w/o rsi2 14d WR 32.1% avg +0.19% | **n=85 WR=46.6% PF=1.71 avg=+0.18%** | ⚠️ Hermes UNDERSTATED — recovery is much stronger than claimed |
| CRYPTO LONG vs SHORT asymmetry | **LONG n=942 WR=53.6% PF=2.06; SHORT n=479 WR=31.0% PF=0.55** | ✅ Asymmetry confirmed (22.6pp gap) |
| `has_conflict=False` PF lift | **+0.41% avg vs +0.15% avg** | ✅ Directionally correct (~0.3pp lift) |
| EQUITY collapsing (14d WR 43.1%) | **n=51 WR=55.0% PF=2.68** | ❌ **FALSE — EQUITY is NOT collapsing on 14d windows** |
| COMMODITY 90.9% WR n=33 | **n=33 WR=90.9% PF=28.11 avg=+4.19%** | ✅ EXACT MATCH (warn: n too small to scale aggressively) |

## Actions taken from verified findings

### PR #973 — forex_rsi2 re-block (SHIPPED)

`fix/forex-rsi2-reblock-2026-05-13`. Two-layer block:
- `PERMANENTLY_KILLED_STRATEGIES` (line 986) → strategy tier "TOXIC"
- `BLOCKED_STRATEGIES` (line 1424) → hard reject via `is_strategy_blocked` called from `passes_active_gate:4765`

Expected lift: FOREX 14d WR 23.2% → 46.6% (+23.4pp), PF 0.67 → 1.71.

### CRYPTO SHORT — operator action, no code change

Existing gate infrastructure at `audit_trail/quality_gates.py:844-867`:

| Env flag | Effect |
|---|---|
| `CRYPTO_SHORT_DISABLED=1` | Global kill (blocks all CRYPTO SHORT) |
| `CRYPTO_SHORT_REGIME_GATE_ENABLED=1` | Block CRYPTO SHORT only in bull regime |

Both default-OFF. With current asymmetry (LONG 53.6% / SHORT 31.0% over 14d), recommend `CRYPTO_SHORT_REGIME_GATE_ENABLED=1` as conservative first step. Pure `CRYPTO_SHORT_DISABLED=1` would kill the strategy-specific SHORT edges documented at line 1009 (FETUSDT, SUIUSDT 100%-WR combos already in `_100WR_COMBOS`).

### EQUITY pause — REJECTED

Hermes recommended pause based on "14d WR 43.1%" — my independent recompute on the same recent_closed dataset shows EQUITY 14d at WR 55.0% / PF 2.68 / avg PnL +2.14%. **Not collapsing.** Do not pause.

### `has_conflict=False` gate — not implemented this pass

Small lift (+0.3pp avg PnL). Marginal vs the rsi2 block (+23pp WR). Track for future pass.

### COMMODITY allocation increase — DEFERRED

n=33 in 14d window is too small to scale exposure without diversification risk. PR #961 (COT dedup) just merged — let post-dedup data stabilize first. Re-evaluate after another 14d cycle.

## Pattern observation

Three external agents this session (mimo, cursor, Hermes) submitted reports referencing files/branches/tests that don't exist on disk:

| Agent | Fabrication |
|---|---|
| mimo | 4 of 5 cited reports missing; 0 of 4 split branches on remote |
| cursor (#954) | Claimed 8 new tests — `git rev-parse` confirms test files byte-identical to main |
| Hermes | 2 cited update documents missing from disk |

Going forward: when an external agent claims to have shipped work, verify file presence on disk before incorporating their conclusions.
