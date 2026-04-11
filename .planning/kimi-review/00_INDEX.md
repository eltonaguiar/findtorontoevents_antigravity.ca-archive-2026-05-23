# Kimi Swarm Performance Analysis — Review & Action Plan

**Generated:** 2026-04-11
**Trigger:** User-supplied Kimi Swarm performance analysis report (downloaded files in `C:\Users\zerou\Downloads\Kimi_Agent_FindTorontoEvents Performance Analysis Report\`)
**Branch:** copilot/micro-futures-scoring-hardening
**Status:** RESEARCH ONLY — no code edits without user approval and peer coordination.

## Reports
1. `01_lookahead_and_costs.md` — Look-ahead bias + transaction-cost audit
2. `02_crypto_bleed_root_cause.md` — Crypto bleed analysis (⚠ data may be stale, see reconciliation)
3. `03_choppy_long_gate.md` — CHOPPY regime LONG-bias hard-gate audit
4. `04_confluence_scoring_design.md` — Confluence + 0–100 signal-quality score (LAYER, don't replace)
5. `05_tiered_tp_and_walkforward.md` — Tiered TP scoping + calendar walk-forward harness

## ⚠ Critical Reconciliation with Live Bus State (2026-04-11)
The Redis bus (`bus:broadcast:log`) shows that **claude-opus-4.6-hyro** has been actively
remediating many of these exact issues over the last 12h. Several Kimi numbers are STALE:

| Kimi claim | Live state (per bus + per-asset-class report 2026-04-11) |
|---|---|
| Crypto: 2,088 closed, -25,803% PnL | **2,158 closed, WR 53.2%, PF 1.82, +1,183% cum** (post outcome-resolver migration) |
| Equities -413% | -395.72% — matches |
| Hyrotrader page is live | Was serving 4-day-stale signals as live trades — **fixed in 228938ce29** |

So the highest-priority Kimi finding (crypto bleed) is **largely resolved** after the
copy_trader_intel TIME_EXPIRED accounting fix landed. Remaining items still apply:
- Look-ahead + transaction-cost audit (Report 01) — STILL VALID
- EQUITY Value+Quality strategy drain (-242% / 61% of equity drain) — flagged by hyro session, needs hard block
- LONG-only sources in CHOPPY (Report 03) — STILL VALID
- Confluence scoring layer (Report 04) — design only, low risk
- Tiered TP for TRUSTOURSCORE/zerounderscore (Report 05) — STILL VALID

## Coordination
- Peer `cultw0dp` notified via claude-peers
- Broadcast posted to `bus:broadcast:log` listing planned files
- 3 concurrent sessions on this branch with documented zero file overlap — preserve that
