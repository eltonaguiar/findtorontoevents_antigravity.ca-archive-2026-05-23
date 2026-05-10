# Red-Team Verification of Production-Readiness Reports — 2026-05-10

**Method:** `fabrication-red-team` subagent independently verified load-bearing claims across 6 reports against `audit_dashboard/data/dashboard_data.json` (fresh `2026-05-10T04:03Z` snapshot).
**Subagent run:** ~112s, 15 tool uses, 48k tokens.

## Verification matrix

| Claim | Source report | Verdict | Evidence |
|---|---|---|---|
| A. 6 systems pass Tier-2 filter (PF≥1.5, WR≥50, MDD≤20, n≥100) | All 6 reports | ✅ **VERIFIED** | aggregated_picks, claude_gainer_st, copy_trader_intel, multi_asset_cot, signal_validation, ml_crypto_pred_v12 |
| B. kimi_signal_tracking PF 0.26 / n=657 / -955 PnL% / WR 33% | All 6 | ✅ **VERIFIED** | exact match (-954.85 actual ≈ -955) |
| C. 12 baby_strats overfit | overfit proposal | ✅ **VERIFIED** | 12 rows, all wr_z<-2 + fwd_trades≥20 |
| D. Walk-forward FOREX oos_sharpe -3.85 | money_maker_ready | ⚠ **DOWNGRADED** | actual -3.743 (off 0.107); CORRECTED report has -3.74 (accurate) |
| E. multi_asset_cot PF 19.19 / n=130 / COMMODITY | All 6 | ✅ **VERIFIED** | exact match |
| F. drift_alert TRUE since 2026-04-22, KS_D=0.31 | All 6 | ✅ **VERIFIED** | hf_stats.generated_at = 2026-04-22T22:25Z, drift_alert=True |
| G. ml_crypto_pred_v12 last_signal 2026-02-22 | All 6 | ✅ **VERIFIED** | exact ISO timestamp matched |
| H. Smart Picks tab template.html line 1337 | UI mapping | ✅ **VERIFIED** | data-tab="smartpicks" at line 1337 |

## Metric drift corrections (snapshot dependent)

Reports were generated on 2026-05-09T20:21Z snapshot. Fresh snapshot 2026-05-10T04:03Z (8h newer) shows minor metric drift as more picks closed:

| System | Report value | Fresh value | Δ |
|---|---|---|---|
| claude_gainer_st PF | 7.22 | 6.12 | -15% |
| claude_gainer_st WR | 80.9 | 78.5 | -2.4pp |
| claude_gainer_st n | 3,436 | 3,472 | +36 |
| claude_gainer_st MDD | 11.31 | 13.98 | +2.7pp |
| aggregated_picks PF | 6.61 (some reports 6.84) | 6.42 | wandering |
| aggregated_picks n | 448 (some 440) | 441 | snapshot dependent |
| signal_validation PF | 2.28-2.31 | 2.22 | -3% |

**Net:** 6 systems STILL pass Tier-2 charter. Direction of drift = slight degradation. Not a verdict-changer but worth pinning to a specific snapshot in any production-decision doc.

## Wording precision correction

`reports/baby_strats_overfit_quarantine_proposal_2026_05_10.md` says "12 baby_strats:crypto_soc_*". **Actual breakdown:**
- 10 of 12: `crypto_soc_*` family (orderflow_absorption, delta_divergence, proxy_decoupling, regime_filters)
- 1: `crypto_adx_pullback_trendresume_v1`
- 1: `crypto_choppiness_regime_switch_v1`

**Action:** the proposal already lists all 12 by exact name in the BLOCKED_ASSET_STRATEGY_PAIRS code block — so the BLOCK list is correct. Only the prose summary is loose. Cosmetic fix.

## System-wide bleeding (NEW — flagged on fresh data)

Compounded PnL trend (worsening over 8h):

| Snapshot | total_pnl_pct_compounded_ew |
|---|---|
| 2026-05-09T20:21Z (used in reports) | -90.87% |
| 2026-05-10T04:03Z (fresh) | **-95.85%** |
| Δ over 8h | **-4.98pp** |

System actively bleeding capital while reports were being written. Confirms P0 urgency: kimi_signal_tracking quarantine + drift auto-pause needed NOW, not "this week".

## Verdict

**6 reports' load-bearing claims = factually grounded.**

Minor improvements:
1. Pin all reports to a specific `generated_at` timestamp + commit the JSON snapshot alongside (or use a hash) so metrics are reproducible
2. Correct `baby_strats_overfit_quarantine_proposal` prose: "12 strategies (10 crypto_soc_* + crypto_adx_pullback + crypto_choppiness_regime_switch)"
3. Update `money_maker_ready_2026-05-10T05Z.md` Step 2 walk-forward FOREX value -3.85 → -3.74

Not changes to verdicts — just precision improvements.

## Red-team subagent note

The subagent independently re-pulled `audit_dashboard/data/dashboard_data.json` and verified by recomputing filters from raw fields. Did NOT trust prose summaries.

This level of verification should be standard before any real-money decision is made on the strength of these reports.

## Recommended next autonomous actions (post-verification)

| # | Action | Reason | Risk |
|---|---|---|---|
| 1 | Apply corrections above (3 minor) to source reports | precision | LOW |
| 2 | Pin reports to commit SHA `fa3f9b04d01` (origin/main fresh) for snapshot reference | reproducibility | LOW |
| 3 | NOW execute P0: quarantine kimi_signal_tracking via investigation gate | bleeding accelerating | MED (production strategy change) |
| 4 | NOW execute P0: drift-alert pause logic | KS D=0.31 unaddressed 18 days | MED (touches risk path) |
| 5 | Follow-up red-team on Hermes peer's POC outputs (VectorBT, Riskfolio-Lib) when committed | same fabrication discipline | LOW |
