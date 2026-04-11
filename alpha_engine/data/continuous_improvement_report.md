# Continuous Improvement Report

Generated: 2026-04-11T13:01:10.047257+00:00

## Topline
- Open positions: 114
- Price coverage: 79.82%
- Open average PnL: 84.9746%
- Directional correctness: 46.15%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (23087.1m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (108.7m old)
- [HIGH] PEER_STALE: paper_trading data is stale (51380.2m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 79.8%
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BNBUSDT ({'SHORT': 4, 'LONG': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are ml_enhanced_BNBUSDT_15m_B_lightgbm, ml_enhanced_INJUSDT_1d_B_lightgbm. Bias new risk toward proven survivors.