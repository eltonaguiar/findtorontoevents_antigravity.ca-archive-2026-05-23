# 2026-05-02 — Strategy-Improver Insights Review & Per-Class Filter Tightening

**Triggered by:** Faquet "Strategy Improver" insights doc covering crypto / equity / forex / commodity / ETF / bond / futures cohorts on findtorontoevents.ca/audit.

**Full report:** [`reports/STRATEGY_IMPROVER_INSIGHTS_2026_05_02.md`](../reports/STRATEGY_IMPROVER_INSIGHTS_2026_05_02.md)

## What changed

Config-only HC-gate tweaks in `config/hc_gate_params.json` (and the embedded mirror in `audit_dashboard/hc_filter.js`):

| Field | Old | New | Why |
|---|---|---|---|
| `scoreFloorForex` | 45 | 55 | Last-20 forex = 0% WR. Tighten score floor to crypto-equivalent. |
| `forwardWRMinPctForex` | 70 | 75 | Stop the bleed during the resolver-fix window. |
| `forexRelaxedWRMinPct` | 65 | 70 | Remove "small-sample auto-relax" — small-sample forex is the riskiest, not the safest. |
| `scoreFloorCommodity` | 40 | 45 | Last-100 commodity PF declining (0.95). +5 pp on score floor. |
| `scoreFloorETF` | 40 | 35 | ETF Last-100 PF 1.32 (Tier 2 ✓). Lower floor admits more proven cohort. |

## What did NOT change

- Crypto thresholds (already correctly excluding C-tier from HC).
- Equity thresholds (4/30 lowering of `scoreFloorEquity` to 45 captured the 59% WR cohort — *do not undo*).
- Bond/Futures (sample too small for any structural claim).
- `alpha_engine/hedge_fund_quality_gate.py` symbol/strategy ban lists — recommendation-only, needs per-symbol ledger data not present in the insights doc.

## Verification

- `python -c "import json; json.load(open('config/hc_gate_params.json'))"` — valid.
- `node --check audit_dashboard/hc_filter.js` — clean.
- `python -m py_compile alpha_engine/hedge_fund_quality_gate.py` — clean (untouched).

## Follow-up (separate PRs)

1. **Fix `alpha_engine/outcome_resolver.py:97`** — gating fix for forex/commodity (per `reports/action_B_resolver_2026_04_27.md`).
2. **C-tier crypto exclusion in Smart Picks tab** — JS audit of the Smart Picks UI filter.
3. **Wire regime-detector** into the HC gate.
4. **30-day check:** if forex still in the basement, shut down forex publishing entirely.

See `reports/STRATEGY_IMPROVER_INSIGHTS_2026_05_02.md` §6 for the full Top-5 ROI action ranking.
