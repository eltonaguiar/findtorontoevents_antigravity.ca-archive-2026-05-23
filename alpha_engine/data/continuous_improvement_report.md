# Continuous Improvement Report

Generated: 2026-03-25T22:12:33.599982+00:00

## Topline
- Open positions: 65
- Price coverage: 96.92%
- Open average PnL: 47.5272%
- Directional correctness: 66.67%
- Regime: BULLISH

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (144.4m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (1918.1m old)
- [HIGH] PEER_STALE: paper_trading data is stale (27451.6m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 4, 'SHORT': 2})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)