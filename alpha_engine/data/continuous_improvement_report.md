# Continuous Improvement Report

Generated: 2026-04-07T17:00:08.477379+00:00

## Topline
- Open positions: 88
- Price coverage: 70.45%
- Open average PnL: 8.9675%
- Directional correctness: 54.84%
- Regime: BEARISH

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (17566.1m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (91.2m old)
- [HIGH] PEER_STALE: paper_trading data is stale (45859.2m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 70.5%
- [HIGH] STRATEGY_DECAY: forex_rsi2_mean_reversion is a rehabilitation candidate (WR 0.0%, PF 99.99, Sharpe 0.0)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on XRPUSDT ({'LONG': 3, 'SHORT': 3})
- [MEDIUM] REGIME_SHIFT: Regime changed CHOPPY -> BEARISH

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_forex_rsi2_mean_reversion_to_mutation_or_inverse: forex_rsi2_mean_reversion is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)