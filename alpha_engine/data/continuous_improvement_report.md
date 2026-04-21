# Continuous Improvement Report

Generated: 2026-04-21T03:12:40.053326+00:00

## Topline
- Open positions: 106
- Price coverage: 95.28%
- Open average PnL: 24.514%
- Directional correctness: 66.34%
- Regime: BULLISH

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (36898.6m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (121.7m old)
- [HIGH] PEER_STALE: paper_trading data is stale (65191.7m old)
- [HIGH] STRATEGY_DECAY: forex_rsi2_mean_reversion is a rehabilitation candidate (WR 14.29%, PF 0.03, Sharpe -7.37)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BNBUSDT ({'LONG': 5, 'SHORT': 3})
- [MEDIUM] REGIME_SHIFT: Regime changed CHOPPY -> BULLISH

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_forex_rsi2_mean_reversion_to_mutation_or_inverse: forex_rsi2_mean_reversion is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)