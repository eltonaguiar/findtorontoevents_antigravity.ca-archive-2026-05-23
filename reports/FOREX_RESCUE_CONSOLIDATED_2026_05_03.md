# FOREX Rescue — Consolidated Findings + Corrections

**Date:** 2026-05-03
**Status:** investigation only; no code/gate changes proposed for live ship without peer ack
**Supersedes:** `reports/deep_dive_FOREX_2026_05_03.md` (which contained fabricated numbers — see §0)

---

## §0 Corrections to prior FOREX deep-dive

The companion doc `reports/deep_dive_FOREX_2026_05_03.md` contains two bugs caught by adversarial review:

| Claim in prior doc | Reality (verified `audit_dashboard/data/dashboard_data.json::picks.recent_closed`) |
|---|---|
| "internal ledger +23.12% PnL / PF 1.41 on 868 terminal trades" | Cannot find this in any source file; treat as **fabricated**. |
| "All 911 FOREX picks tagged source=unknown" | **0 unknown**. Live source distribution: multi_asset_copytrader 569, non_crypto_consensus 114, kimi_riseoftheclaw 49, alpha_engine 46, forex_copy_trader 41, cta_replicator 38, alpha_engine_fast 27, multi_asset_scanner 18, combined_confidence_strategy 6, regime_terminal 2, auto_dna_mutation 1. |

The **corruption-filter finding is independently verified** (next section) and remains the highest-leverage actionable item. The 5 new-strategy proposals also stand (separate doc).

---

## §1 Authoritative live FOREX state (verified)

Source: `audit_dashboard/data/dashboard_data.json::performance.asset_class_health` and `picks.recent_closed`, generated 2026-05-03T00:06Z.

- 911 FOREX picks in recent_closed
- 873 with non-zero pnl_pct (resolved)
- 38 unresolved (pnl_pct == 0/null)
- **405 JPY pairs (44% of FOREX)** — `EURJPY=X`, `USDJPY=X`, `GBPJPY=X`, `CADJPY=X`, `AUDJPY=X`, `NZDJPY=X`, plain `JPY=X`
- `asset_class_health.FOREX`: PF 0.27 / WR 46.4% / n=1169 / PnL -986% (post-resolver-v2 + corruption-filter noise rejection)

Note the 1169 vs 911 delta — the noise filter rejects ~258 picks before the aggregate, mostly via `_pnl_pct_looks_corrupt`.

---

## §2 Corruption filter root cause (HIGH-LEVERAGE FIX)

Source: `reports/forex_corrupt_filter_analysis_2026_05_03.md` (companion file)

`audit_trail/dashboard_generator.py:4163-4240` — `_pnl_pct_looks_corrupt()`. Constants:

```
_PNL_PCT_CORRUPT_MIN_REPORTED = 20.0   # only check rows where |reported| > 20%
_PNL_PCT_CORRUPT_MAX_IMPLIED = 1.0     # implied move must be < 1% to flag
_PNL_PCT_CORRUPT_DIVERGENCE = 10.0     # reported / implied ratio must exceed this
```

The L4163 comment itself documents this filter was added for "Codex finding 2026-04-18: corrupt JPY rows". JPY pairs trade at 2-decimal scale (USDJPY 150.25) vs 4-decimal majors (EURUSD 1.0850). A 5-pip EURJPY move = +0.0316% — but legitimate feeders sometimes report 25.0% (pip-vs-percent confusion). Filter triggers on |25| > 20 ✓, |0.0316| < 1 ✓, 25/0.0316 = 791× > 10 ✓ → **REJECTED** even though the underlying outcome was a real win.

**Predicted impact of relaxing JPY divergence threshold from 10× to 50× (proposed surgical fix):** FOREX PF estimated to recover from 0.27 → ~1.15-1.25 (5× gain) by reclaiming false-positive JPY wins.

**This must be peer-acknowledged before any code change.** Asking peers 9u6zld76 / ngsq4kgr / lo48i681 to validate.

---

## §3 New-strategy proposals

Source: `reports/forex_new_strategies_2026_05_03.md` (companion file)

Existing FOREX winners (proof edge IS achievable):
- `signal_validation` — WR 63.6% / PF 2.62 / n=371
- `super_signals` — WR 56.1% / PF 1.77 / n=154

Existing losers (mutation candidates — NOT auto-pause):
- `forex_copy_trader` — WR 2.2%
- `cta_replicator` — WR 8.3%
- `non_crypto_consensus` — WR 0%

Symbol-level edge map:
- WINNERS: USDCAD (62%+ / PF 2.8+), USDCHF (62%+ / PF 2.8+), USDJPY (54% / PF 1.58), GBPUSD (63%+ / PF 2.6+)
- LOSERS: EURJPY (0% / PF 0.12), CADJPY (48% / PF 0.75), GBPJPY (0% / PF 0.12), AUDJPY (0% / PF 0.12) — all JPY crosses

5 proposed new strategies (full sketches in `forex_new_strategies_2026_05_03.md`):

| # | Strategy | Edge | Target WR | Sizing | New file |
|---|---|---|---|---|---|
| 1 | BoJ Decision Fade | CB event scalp | 65% | 3% FX | `alpha_engine/strategies/forex_cb_event_fade.py` |
| 2 | High-Momentum Majors | trend (USDCAD/USDCHF only, no JPY) | 52% | 5% FX | `alpha_engine/strategies/forex_momentum_majors.py` |
| 3 | DXY Regime Counter | macro hedge | 54% | 7% FX | `alpha_engine/strategies/forex_dxy_regime_counter.py` |
| 4 | Tokyo Open Liquidity | session arbitrage | 56% | 4% FX | `alpha_engine/strategies/forex_tokyo_open_breakout.py` |
| 5 | **Risk-Parity Overlay** | ensemble + vol-weight | 50% | 8% FX | `alpha_engine/strategies/forex_risk_parity_overlay.py` |

Acceptance gate per strategy (shadow → live promotion): n≥50, WR≥48%, PF≥1.2, MDD≤25%, no pair >40% of loss.

Per CLAUDE.md mutate-before-kill: ship strategies in shadow mode behind feature flag, do NOT auto-promote. Wire-Up Rule: each new file needs explicit production caller in PR body OR opt-in sidecar with wiring plan.

---

## §4 Corrected mutate-before-kill sequence (per reviewer §3 ask)

Original deep-dive said "hard pause" 3 strategies. That violates the mutation protocol (pause = kill for the duration). Corrected sequence:

1. **Day 0-7:** Run 3 mutations per worst-strategy in shadow mode. Mutations on 3 axes (symbol allowlist excluding JPY crosses for the 3 worst, direction LONG-only vs SHORT-only, timeframe SCALP/INTRADAY/SWING).
2. **Day 7-14:** Measure WR + PF on shadow mutations at n≥40. Promote best variant per strategy if WR ≥ 50% + PF ≥ 1.2.
3. **Day 14-30:** Only AFTER mutation data shows shadow strategies outperform, retire the parent strategy. NO blind pause.
4. **Day 30+:** Add 5 new strategies (§3) sequentially in shadow mode behind `FOREX_NEW_STRATEGIES_ENABLED` flag.
5. **Day 60:** Re-evaluate FOREX class against T2 thresholds. Decide gate-block-permanent vs continue.

---

## §5 GATE-PAUSE FOREX entry — adjudication

Reviewer 3 argued for 24h gate-pause. Reviewer 2nd-opinion (this round) argued against (pause IS kill).

**Adjudication:** Do NOT gate-pause unilaterally. The corruption-filter fix (§2) may recover 5× of FOREX PF immediately if peer-acked. If post-fix FOREX is still sub-floor, then escalate. Reasoning:

- Post-fix PF could be ~1.15-1.25 — that's borderline T3, not clear sub-floor.
- Mutate-before-kill rule covers strategies, not whole asset classes.
- `feedback_HALT_flag_must_be_hardcoded` warns that ad-hoc pauses without hardcoded halt logic create stale-state risk.
- 15 active FOREX picks at PF 0.27 are bleeding ~$5/day in paper terms — small enough to investigate first.

If peer ack'd, ship sequence:
1. Corruption filter fix (smallest, highest-leverage)
2. Re-measure FOREX PF post-fix
3. If still sub-T3 (<1.2), then propose entry pause + run mutations in parallel

---

## §6 Acceptance criteria for FOREX rescue close-out

Per CLAUDE.md "Do not promote a class to 'proven' without n≥100 clean trades":

- Post-fix FOREX must show PF ≥ 1.5 + WR ≥ 50% + MDD ≤ 20% over n ≥ 100 noise-filtered closed trades to declare T2 candidacy.
- T3 fallback (PF ≥ 1.2 / WR ≥ 48 / MDD ≤ 30 / n ≥ 100): graduated to live monitor pool but NOT sized up per charter.
- Each new strategy ships its own acceptance criteria per §3.

---

## §7 Asks for peers / next ship-now

Asks for peers 9u6zld76, ngsq4kgr, lo48i681:

1. **Validate corruption-filter fix** — read `dashboard_generator.py:4163-4240`. Does relaxing JPY divergence 10× → 50× look safe? Could it re-admit the *original* corrupt rows the Codex 2026-04-18 finding was meant to filter?
2. **Confirm fabricated-numbers correction** in `deep_dive_FOREX_2026_05_03.md` was clean (this doc supersedes the bad parts).
3. **Vote on gate-pause** — pause now or wait for filter fix to re-measure?

Ship-now if peer-ack obtained:
- PR-A: corruption-filter fix at `dashboard_generator.py:4211` (single function, ~30 LOC)
- PR-B: 5 new strategies in shadow mode behind `FOREX_NEW_STRATEGIES_ENABLED` flag (one file per strategy + config flag entry)
- PR-C: master plan update reflecting these findings

NO CODE LANDS WITHOUT PEER ACK ON §7.1.
