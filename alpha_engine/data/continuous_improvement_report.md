# Continuous Improvement Report

Generated: 2026-04-06T03:48:31.666989+00:00

## Topline
- Open positions: 122
- Price coverage: 76.23%
- Open average PnL: 39.0912%
- Directional correctness: 52.69%
- Regime: BULLISH

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (15334.5m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (49.3m old)
- [HIGH] PEER_STALE: paper_trading data is stale (43627.6m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 76.2%
- [HIGH] STRATEGY_DECAY: forex_rsi2_mean_reversion is a rehabilitation candidate (WR 30.0%, PF 3.647, Sharpe 5.466)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'SHORT': 5, 'LONG': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_forex_rsi2_mean_reversion_to_mutation_or_inverse: forex_rsi2_mean_reversion is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)