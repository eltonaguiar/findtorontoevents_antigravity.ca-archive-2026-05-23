# Continuous Improvement Report

Generated: 2026-04-10T09:01:21.707074+00:00

## Topline
- Open positions: 85
- Price coverage: 80.0%
- Open average PnL: 26.7847%
- Directional correctness: 54.41%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (21407.3m old)
- [HIGH] PEER_STALE: paper_trading data is stale (49700.4m old)
- [HIGH] STRATEGY_DECAY: futures_momentum is a rehabilitation candidate (WR 14.29%, PF 0.569, Sharpe -3.067)

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_futures_momentum_to_mutation_or_inverse: futures_momentum is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)