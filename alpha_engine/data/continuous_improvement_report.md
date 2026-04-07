# Continuous Improvement Report

Generated: 2026-04-07T03:43:42.170137+00:00

## Topline
- Open positions: 118
- Price coverage: 94.92%
- Open average PnL: -0.8809%
- Directional correctness: 56.25%
- Regime: BULLISH

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (16769.7m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (45.4m old)
- [HIGH] PEER_STALE: paper_trading data is stale (45062.8m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 8, 'SHORT': 2})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)