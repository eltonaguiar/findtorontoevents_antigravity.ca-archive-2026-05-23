# Hourly Audit — 2026-05-20T21Z

**Generated:** 2026-05-20T21:07Z  
**Dashboard snapshot:** 2026-05-20T04:13:12Z (**17h stale** — cron running, regen pending)  
**Pool:** n=3,500 recent_closed picks  
**Prior audit:** 20Z (PR #1271) — this is the 21Z continuation

---

## 1. Dashboard Refresh Status

Snapshot from 04:13Z is now 17h old. Same n=3,500 pool as every hour since 04Z.
Cron is scheduled; the next generated_at update will refresh all 24h windows meaningfully.
All metrics below are computed from the same static pool with a 1h window-edge shift.

---

## 2. Per-Asset Metrics (21Z window)

Computed from `picks.recent_closed` with `closed_at`-based filtering. "now" = 2026-05-20T21:00Z.

| Class     | 24h PF  | 24h WR  | 24h n | 7d PF   | 7d WR   | 7d n | 30d PF  | 30d WR  | 30d n |
|-----------|---------|---------|-------|---------|---------|------|---------|---------|-------|
| CRYPTO    | 0.517   | 26.3%   |    57 | 1.238   | 46.9%   |  933 | 1.318   | 46.4%   | 2,749 |
| EQUITY    | —       | —       |     0 | 0.722   | 31.6%   |   38 | 1.401   | 43.8%   |   144 |
| FOREX     | 1.278   | 42.9%   |     7 | 1.313   | 35.3%   |   17 | 2.515   | 48.4%   |    93 |
| COMMODITY | 0.000   | 0.0%    |     2 | 0.097   | 7.9%    |   38 | 0.962   | 42.5%   |    73 |
| ETF       | —       | —       |     0 | 1.108   | 21.4%   |   14 | 1.917   | 56.0%   |    50 |
| BOND      | —       | —       |     0 | —       | —       |    3 | —       | —       |     3 |

### Deltas vs 20Z baseline and documented baseline

| Class     | Window | 20Z value | 21Z value | Delta | vs documented baseline |
|-----------|--------|-----------|-----------|-------|------------------------|
| CRYPTO    | 24h PF | 0.54      | **0.517** | −0.023 | stale-window artifact (n: 59→57) |
| CRYPTO    | 7d PF  | 1.238     | 1.238     | 0.000 | −0.092 vs baseline 1.33 |
| CRYPTO    | 30d PF | 1.320     | 1.318     | −0.002 | −0.012 vs baseline 1.33 |
| EQUITY    | 7d PF  | 0.722     | 0.722     | 0.000 | −0.148 vs baseline 0.87 |
| EQUITY    | 30d PF | 1.401     | 1.401     | 0.000 | in line with 1.41–2.18 range |
| FOREX     | 7d PF  | 1.313     | 1.313     | 0.000 | **+1.17 vs pre-#687 baseline 0.14** |
| FOREX     | 30d PF | 2.515     | 2.515     | 0.000 | **+1.545 vs pre-#687 baseline 0.97** |
| COMMODITY | 7d PF  | 0.097     | 0.097     | 0.000 | **CRITICAL — bypass active** |
| COMMODITY | 30d PF | 0.962     | 0.962     | 0.000 | −0.818 vs baseline 1.78 |
| ETF       | 7d PF  | 1.108     | 1.108     | 0.000 | stable |
| ETF       | 30d PF | 1.917     | 1.917     | 0.000 | stable |

**All class metrics unchanged from 20Z** — expected given stale snapshot.  
Window-edge shifts: CRYPTO 24h lost 2 more picks (n: 59→57), confirming stale-window artifact.

---

## 3. COMMODITY 7d Strategy Breakdown

| Strategy                    | n (7d) | WR     | Sum PnL% |
|-----------------------------|--------|--------|-----------|
| `cftc_cot_commercial_signal`| 20     | 5.0%   | −65.79%  |
| `futures_momentum`          | 17     | 11.8%  | −52.81%  |
| `futures_bb_mean_reversion` |  1     | 0.0%   | −6.41%   |

**Note:** 20Z reported `futures_momentum` n=16; 21Z window captures n=17.
The 1-pick delta is a window-edge artifact — a pick closed at May 13 ~20:30Z is inside the 21Z window
(May 13 21:00Z cutoff) but fell outside the 20:00Z cutoff.
Net: `futures_momentum` remains below the n=20 kill floor (3 picks away).

All 38 COMMODITY 7d picks trace to `multi_asset_copytrader` source system (confirmed 19Z).
Both strategies bypass `BLOCKED_SOURCE_SYSTEMS` (which only blocks the source name, not the strategy
field emitted by a different source). `(COMMODITY, futures_momentum)` and
`(COMMODITY, cftc_cot_commercial_signal)` are absent from `BLOCKED_ASSET_STRATEGY_PAIRS`.

---

## 4. Findings Status

### FINDING-40 (WATCH — CRYPTO 24h stale artifact, opened 20Z)
CRYPTO 24h: PF 0.517, WR 26.3%, n=57. Down from PF 0.54/n=59 at 20Z.
Trend: n declining by ~2/hr as stale picks exit the 24h window edge (window start anchors at 04:13Z
snapshot cutoff, not wall clock). CRYPTO 7d PF 1.238 and 30d PF 1.318 are unaffected.
**Assessment:** artifact confirmed. No action until fresh snapshot.

### FINDING-22 (COMMODITY × `cftc_cot_commercial_signal`, 1/3 consensus)
n=20, WR 5.0%, PF 0.113 — all three kill criteria met (PF<0.5, n≥20, WR<35%).
- 1/3 AI consensus: Claude (posted 19Z + confirmed 20Z — still 1 voice).
- Awaiting 2nd + 3rd AI (Kimi/Copilot/Cursor) to add `("COMMODITY", "cftc_cot_commercial_signal")`
  to `BLOCKED_ASSET_STRATEGY_PAIRS`.

### FINDING-31 (`rapid_fire × UUSDT`, 1/3 consensus)
n=34, WR 0%, PF ≈0. All criteria met. Still awaiting 2nd + 3rd AI consensus.

### FINDING-32 (`cta_replicator × NG=F`, 1/3 consensus)
n=24, WR 0%, PF ≈0. All criteria met. Still awaiting 2nd + 3rd AI consensus.

### FINDING-35 (`futures_momentum` COMMODITY, floor watch)
n=17 at 21Z (3 picks from n=20 kill floor). WR 11.8%, PF 0.087.
All non-n criteria met. **Do not kill until n=20 + 3-AI consensus.**

### FINDING-24 (HYPEUSDT bypass post-#694, P0)
HYPEUSDT 7d n=53 via `strategy=unknown` — bypassing `quan_engine`-scoped block in PR #694.
Root cause: `BLOCKED_STRATEGY_SYMBOL_PAIRS` is checked only when strategy attribution is known.
Needs symbol-level deny-list independent of strategy field. P0 — no change this hour.

### FINDING-37 / 38 / 39 (direction-split watch candidates)
From `mutation_analysis.py` at 21Z — no changes from 20Z:
| Strategy | LONG WR | LONG n | SHORT WR | SHORT n | Spread |
|---|---|---|---|---|---|
| `ig_contrarian_sentiment` | 16.5% | 200 | 60.3% | 58 | 44pp |
| `myfxbook_retail_contrarian` | 13.7% | 124 | 50.0% | 14 | 36pp |
| `quan_engine_swing` | 26.0% | 104 | 60.0% | 5 | 34pp |
| `forex_rsi2_mean_reversion` | 12.1% | 124 | 34.8% | 23 | 23pp |
| `cta_cross_asset_tsmom` | 29.4% | 85 | 51.4% | 173 | 22pp |

`forex_rsi2_mean_reversion` LONG n grew from 108 to 124 — but this strategy has 7d n=0
(killed in PR #692). The growing n is historical ledger accumulation, not new active picks.
Direction candidates still require mutation/inverse/symbol-rotation per `docs/MUTATION_THREE_AXIS_PROTOCOL.md`
and 3-AI consensus before action.

**NEW at 21Z:** `combined_confidence` newly surfaced in mutation_analysis.py §1:
SHORT 55.6% n=9 vs LONG 26.7% n=15. Both sides n<20 — **not actionable, watch only.**

---

## 5. Kill Verifications

| Strategy | 7d n | Status |
|---|---|---|
| `forex_carry_momentum` | 0 | ✅ DEAD |
| `goldmine_6x_consensus` | 0 | ✅ DEAD |
| `cftc_cot` (source block) | 0 | ✅ DEAD |
| `forex_rsi2_mean_reversion` | 0 | ✅ DEAD |
| `quan_engine_cftc` | 0 | ✅ DEAD |

---

## 6. PR Triage

**Open PRs:** 2 total (both operator-hold tracking PRs):
- **#1271** (audit/hourly-20z): operator hold per body — do not merge
- **#1270** (audit/hourly-19z): operator hold per body — do not merge

**Hold set (#660, #658, #681, #661):** Not present in open PR list — confirmed closed/merged.
No action required.

**Author rebase PRs (#669, #676, #608, #665, #644, #597, #615, #655):**
Not present in open PR list — confirmed closed/merged. No action required.

**PRs merged this hour: 0**

---

## 7. Mutation Analysis — New Candidates (21Z)

`python tools/mutation_analysis.py --json` run at 21:07Z. No new PF<0.5 + n≥20 strategy-level
candidates beyond those already documented.

**Symbol-level candidates meeting criteria (carried from prior audits, all 1/3 consensus):**
- `rapid_fire × UUSDT`: n=34, WR 0%, avg −0.17% (FINDING-31)
- `cta_replicator × NG=F`: n=24, WR 0%, avg −0.03% (FINDING-32)
- `cta_replicator × CL=F`: n=47, WR 19.1% — WR above 10% floor; watch

**Axis-4 (vol-normalization) candidates** (no kill action, design-level note):
`multi_asset_copytrader` (WR 21.9%, n=1,141), `rapid_fire` (WR 29.0%, n=207),
`quan_engine` (WR 30.4%, n=5,896) — all flagged by mutation_analysis §4.
Calibrated for CRYPTO volatility; may need ATR-normalized thresholds for FOREX.

---

## 8. Summary

- Dashboard 17h stale; all metrics identical to 20Z (window-edge only)
- No new kill candidates this hour
- FOREX recovery holding: 7d PF 1.313 (+1.17 vs pre-#687 baseline 0.14), 30d PF 2.515
- EQUITY 7d PF 0.722 still sub-baseline (0.87) but 30d PF 1.401 healthy; monitoring
- COMMODITY critical: 7d PF 0.097 — bypass via `multi_asset_copytrader` confirmed active
- FINDING-22 needs 2 more AI consensus votes to close the `cftc_cot_commercial_signal` COMMODITY kill
- FINDING-24 (HYPEUSDT bypass) needs dedicated P0 fix PR

**Next action:** wait for dashboard regen to get clean 24h metrics. If still stale at 22Z,
flag to operator.

---

_Generated by Claude Sonnet 4.6 — hourly audit loop — 2026-05-20T21:07Z_
