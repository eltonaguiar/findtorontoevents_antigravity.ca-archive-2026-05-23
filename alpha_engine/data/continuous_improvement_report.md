# Continuous Improvement Report

Generated: 2026-03-31T12:32:11.951440+00:00

## Topline
- Open positions: 96
- Price coverage: 46.88%
- Open average PnL: 10.1905%
- Directional correctness: 51.11%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (7218.2m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (1265.9m old)
- [HIGH] PEER_STALE: paper_trading data is stale (35511.2m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 46.9%
- [HIGH] STRATEGY_DECAY: forex_rsi2_mean_reversion is a rehabilitation candidate (WR 0.0%, PF 99.99, Sharpe 0.0)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BNBUSDT ({'LONG': 2, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_forex_rsi2_mean_reversion_to_mutation_or_inverse: forex_rsi2_mean_reversion is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are ml_enhanced_RENDERUSDT_1h_D_ensemble_stack. Bias new risk toward proven survivors.