# COT Step 1 — Reproducibility Audit (2026-05-12)

**Strategy:** `cot_positioning` + `CT=F` · **Plan:** `reports/cot_paper_pilot_testing_plan_2026-05-12.md`

## Verdict: PASS

| Check | Value | Target | Status |
|---|---|---|---|
| WR | 90/100 = 90.0% | within ±5pp of 90% | ✓ |
| Closed n | 100 | ≥100 | ✓ |
| DSR | 1.0 (re-pulled from anti_overfit_audit.json) | ≥0.95 | ✓ |

## Method

1. Re-read `audit_dashboard/data/anti_overfit_audit.json` → `cot_positioning` entry shows DSR=1.0 unchanged from Agent A 2026-05-11 baseline.
2. Independent SQL against `ejaguiar1_stocks.trading_picks`:
   ```sql
   SELECT status, COUNT(*) FROM trading_picks
    WHERE strategy='cot_positioning' AND symbol='CT=F'
      AND status IN ('WON','LOST','WIN','LOSS','TP_HIT','SL_HIT')
    GROUP BY status
   ```
3. Result: 90 WON + 10 LOST = 100 total. Exact match with Agent A.

## Caveat

Same cron cycle as initial probe — not a true "different session" check. For
stronger guarantee, re-run at a separate cron hour against the freshest
`trading_picks` table.

## Next

Step 2 (data integrity) — verified separately (`reports/cot_step2_data_integrity_2026-05-12.md`).
