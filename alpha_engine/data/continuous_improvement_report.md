# Continuous Improvement Report

Generated: 2026-04-06T13:45:00.637954+00:00

## Topline
- Open positions: 42
- Price coverage: 100.0%
- Open average PnL: 43.5643%
- Directional correctness: 66.67%
- Regime: BULLISH

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (15931.0m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (90.8m old)
- [HIGH] PEER_STALE: paper_trading data is stale (44224.1m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BNBUSDT ({'SHORT': 4, 'LONG': 1})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are forex_rsi2_mean_reversion. Bias new risk toward proven survivors.