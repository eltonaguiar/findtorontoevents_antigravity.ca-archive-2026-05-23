# Continuous Improvement Report

Generated: 2026-03-30T05:06:02.509764+00:00

## Topline
- Open positions: 84
- Price coverage: 39.29%
- Open average PnL: 72.2364%
- Directional correctness: 69.7%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] CONFIDENCE_INVERSION: High-confidence picks are underperforming low-confidence picks (63.2% vs 100.0%)
- [HIGH] PEER_STALE: alpha_engine data is stale (5332.0m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (1132.8m old)
- [HIGH] PEER_STALE: paper_trading data is stale (33625.1m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 39.3%
- [HIGH] STRATEGY_DECAY: futures_momentum is a rehabilitation candidate (WR 0.0%, PF 0.0, Sharpe -10.085)

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- audit_confidence_calibration: High-confidence picks are not earning their weight; calibration likely drifted. (`refresh_pick_quality`)
- route_futures_momentum_to_mutation_or_inverse: futures_momentum is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_forex_rsi2_mean_reversion_to_mutation_or_inverse: forex_rsi2_mean_reversion is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)