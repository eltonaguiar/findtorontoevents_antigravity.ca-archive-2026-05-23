# Continuous Improvement Report

Generated: 2026-04-14T22:57:44.998382+00:00

## Topline
- Open positions: 90
- Price coverage: 62.22%
- Open average PnL: 51.4384%
- Directional correctness: 73.21%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] CONFIDENCE_INVERSION: High-confidence picks are underperforming low-confidence picks (74.2% vs 100.0%)
- [HIGH] PEER_STALE: alpha_engine data is stale (28003.7m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (807.4m old)
- [HIGH] PEER_STALE: paper_trading data is stale (56296.8m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 62.2%
- [HIGH] STRATEGY_DECAY: futures_momentum is a rehabilitation candidate (WR 0.0%, PF 0.0, Sharpe -9.091)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 2, 'SHORT': 3})
- [MEDIUM] REGIME_SHIFT: Regime changed BULLISH -> CHOPPY

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- audit_confidence_calibration: High-confidence picks are not earning their weight; calibration likely drifted. (`refresh_pick_quality`)
- route_futures_momentum_to_mutation_or_inverse: futures_momentum is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)