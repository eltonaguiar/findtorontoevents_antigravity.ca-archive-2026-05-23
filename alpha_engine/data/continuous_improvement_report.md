# Continuous Improvement Report

Generated: 2026-04-17T15:25:31.486580+00:00

## Topline
- Open positions: 113
- Price coverage: 97.35%
- Open average PnL: 52.0103%
- Directional correctness: 70.91%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] CONFIDENCE_INVERSION: High-confidence picks are underperforming low-confidence picks (73.9% vs 100.0%)
- [HIGH] PEER_STALE: alpha_engine data is stale (31871.5m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (243.0m old)
- [HIGH] PEER_STALE: paper_trading data is stale (60164.6m old)
- [HIGH] STRATEGY_DECAY: forex_rsi2_mean_reversion is a rehabilitation candidate (WR 25.0%, PF 2.161, Sharpe 2.699)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 6, 'SHORT': 4})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_forex_rsi2_mean_reversion_to_mutation_or_inverse: forex_rsi2_mean_reversion is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)