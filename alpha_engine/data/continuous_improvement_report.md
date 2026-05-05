# Continuous Improvement Report

Generated: 2026-05-05T19:06:42.141915+00:00

## Topline
- Open positions: 165
- Price coverage: 89.7%
- Open average PnL: 72.9439%
- Directional correctness: 59.46%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (58012.7m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (262.2m old)
- [HIGH] PEER_STALE: paper_trading data is stale (86305.7m old)
- [HIGH] REGIME_SHIFT: Regime changed BULLISH -> CHOPPY while open PnL fell from 77.82% to 72.94%
- [HIGH] STRATEGY_DECAY: ml_enhanced_TRXUSDT is a rehabilitation candidate (WR 0.0%, PF 0.0, Sharpe None)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BNBUSDT ({'LONG': 7, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_ml_enhanced_TRXUSDT_to_mutation_or_inverse: ml_enhanced_TRXUSDT is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_ml_enhanced_JTOUSDT_to_mutation_or_inverse: ml_enhanced_JTOUSDT is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_futures_momentum_to_mutation_or_inverse: futures_momentum is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)