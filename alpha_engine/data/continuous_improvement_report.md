# Continuous Improvement Report

Generated: 2026-04-15T15:20:45.002189+00:00

## Topline
- Open positions: 111
- Price coverage: 97.3%
- Open average PnL: 9.5913%
- Directional correctness: 50.93%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (28986.7m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (47.7m old)
- [HIGH] PEER_STALE: paper_trading data is stale (57279.8m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 6, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are forex_rsi2_mean_reversion. Bias new risk toward proven survivors.