# Round 1 — Production-Readiness Audit Seed

Project: findtorontoevents.ca/audit + /audit/hyrotrader. Repo: eltonaguiar/findtorontoevents_antigravity.ca.

Hard rule: every performance claim labeled (asset_class | n | timeframe).

## Verified data

Source: audit_dashboard/data/dashboard_data.json (post-resolver-v2, hourly auto-refresh).

### Per-class baseline (cumulative-post-resolver-v2)
- COMMODITY: n=393, WR 67.2%, PF 3.97, PnL +644%
- EQUITY: n=438, WR 53.7%, PF 1.58, PnL +386%
- ETF: n=98, WR 59.2%, PF 1.44, PnL +43%
- CRYPTO: n=7,675, WR 48.9%, PF 1.46, PnL +3,658%
- FOREX: n=1,801, WR 41.7%, PF 0.27, PnL -1,141%
- BOND: n=11, WR 54.5%, PF 0.66

### Walk-forward (FRESH, 2026-05-10T01:53Z)
- ETF: 4 folds, oos_wr 76.2%, oos_sharpe 11.41, 100% consistency, +28.8 decay
- EQUITY: 8 folds, oos_wr 63.8%, oos_sharpe 6.43, 75% consistency, +3.7 decay
- CRYPTO: 25 folds, oos_wr 47.7%, oos_sharpe 2.78, 84% consistency, -1.8 decay
- FOREX: 52 folds, oos_wr 41.1%, oos_sharpe -3.74, 48% consistency

### 6 systems verified Tier-2 by full charter (PF>=1.5, WR>=50, MDD<=20, n>=100)
- aggregated_picks (CRYPTO|440|cumul): WR 77.8%, PF 6.84, MDD 14.43%
- claude_gainer_st (CRYPTO|3447|cumul): WR 80.1%, PF 6.80, MDD 11.31%
- copy_trader_intel (COMMODITY+CRYPTO|739): WR 50.0%, PF 1.84, MDD 2.23%
- multi_asset_cot (COMMODITY|130): WR 86.9%, PF 19.19, MDD 17.83%
- signal_validation (CRYPTO+FOREX|501): WR 55.7%, PF 2.31, MDD 13.14%
- ml_crypto_pred_v12 (CRYPTO|123): WR 55.6%, PF 2.53, MDD 11% (STALE 2.5mo, DEAD)

### Top dragger
kimi_signal_tracking (CRYPTO|657|cumul): PF 0.26, -955 PnL%

### Backtest-overfit detector (fwd_vs_bt_divergence.rows)
12 strategies flagged WR_2SIGMA, all baby_strats:crypto_soc_*, bt_wr 51-66% vs fwd_wr 32-42%.

### System-wide
131 systems, 39 active picks, 30,286 closed (8,774 valid), overall WR 42.4%, compounded PnL -78.25%, Sharpe 0.13, MDD 681%, drift_alert TRUE since 2026-04-22 (KS D=0.31).

## Round-1 specific question

What is the SINGLE highest-leverage investigation question this swarm should focus on across rounds 2-10 to determine real-money production-readiness? Pick exactly one focus area:

A. Edge attribution per (system, symbol, asset_class) triple
B. Risk-cap stress test (drift + MDD + position sizing)
C. Walk-forward fold stability across regimes
D. Source-system selection bias (why do 6 systems hit T2 while aggregate is -78%?)
E. Live execution slippage + transaction cost realism
F. UI/filter consistency (does dashboard show what code computes?)
G. External data integration ROI (VectorBT, Riskfolio-Lib, FRED, Kalshi)

Recommend exactly ONE letter + 2-paragraph rationale. Then list 5 sub-questions for rounds 2-10 to chase.

Be concrete. Cite file paths. Don't fabricate numbers.
