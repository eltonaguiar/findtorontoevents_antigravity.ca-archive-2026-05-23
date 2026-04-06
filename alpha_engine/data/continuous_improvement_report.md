# Continuous Improvement Report

Generated: 2026-04-06T16:53:16.606283+00:00

## Topline
- Open positions: 68
- Price coverage: 98.53%
- Open average PnL: 32.5194%
- Directional correctness: 70.15%
- Regime: BULLISH

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (16119.2m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (204.2m old)
- [HIGH] PEER_STALE: paper_trading data is stale (44412.3m old)
- [HIGH] STRATEGY_DECAY: forex_rsi2_mean_reversion is a rehabilitation candidate (WR 0.0%, PF 0.0, Sharpe -7.099)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 3, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_forex_rsi2_mean_reversion_to_mutation_or_inverse: forex_rsi2_mean_reversion is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_quan_engine_scalp_to_mutation_or_inverse: quan_engine_scalp is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)