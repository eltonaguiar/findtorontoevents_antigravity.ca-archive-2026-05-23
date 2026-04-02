# Continuous Improvement Report

Generated: 2026-04-02T00:46:41.566584+00:00

## Topline
- Open positions: 63
- Price coverage: 96.83%
- Open average PnL: 10.0336%
- Directional correctness: 49.18%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (9392.6m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (153.6m old)
- [HIGH] PEER_STALE: paper_trading data is stale (37685.7m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on XRPUSDT ({'LONG': 2, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)