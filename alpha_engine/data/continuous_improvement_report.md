# Continuous Improvement Report

Generated: 2026-04-02T03:14:29.563986+00:00

## Topline
- Open positions: 90
- Price coverage: 48.89%
- Open average PnL: 21.8078%
- Directional correctness: 61.36%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (9540.5m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (301.4m old)
- [HIGH] PEER_STALE: paper_trading data is stale (37833.5m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 48.9%
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on XRPUSDT ({'LONG': 2, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are futures_momentum. Bias new risk toward proven survivors.