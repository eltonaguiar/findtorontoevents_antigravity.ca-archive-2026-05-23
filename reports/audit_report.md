# Leak-Free Audit Report

- Run time: `2026-03-16 12:07:04 UTC`
- Closed CSV: `antigravity_closed_picks_2026-03-16.csv`
- Active CSV: `antigravity_active_picks_2026-03-16.csv`
- Output directory: `reports`

## Data Integrity

- closed_rows_before_dedupe: `1908`
- closed_rows_after_dedupe: `1114`
- duplicate_rows_removed: `794`
- duplicate_keys_with_repeats: `193`
- trusted_rows_after_filters: `592`
- trusted_train_rows: `473`
- trusted_holdout_rows: `119`

## Model Setup

- features_used: `['strategy_score', 'signal_score', 'consensus_score', 'noconflict_score', 'trust_mult', 'direction_bias_pct', 'insight_mult_pct', 'consensus_mult_pct', 'confluence_num', 'short_in_bull_warning', 'direction_short', 'trust_tier_ord']`
- include_forward_score: `False`
- include_forward_metrics: `False`
- min_trust_tier: `4`
- min_abs_pnl: `0.0`
- OOF AUC (train): `0.6348`
- Holdout AUC: `0.5315`

## Gate Selection

- chosen_threshold: `0.6`
- min_coverage_rows: `40`
- cost_pct_assumption: `0.2`
- exclude_short_warnings: `True`

### Train Gate Performance

- trades: `141` | mean_pnl: `0.7419` | net_mean_pnl: `0.5419` | win_rate: `64.54%`

### Holdout Gate Performance

- No holdout rows passed the selected gate.

### Gate Sweep (Train)

| threshold | trades | mean_pnl | net_mean_pnl | win_rate |
|---:|---:|---:|---:|---:|
| 0.45 | 330 | 0.5865 | 0.3865 | 65.45% |
| 0.46 | 330 | 0.5865 | 0.3865 | 65.45% |
| 0.47 | 330 | 0.5865 | 0.3865 | 65.45% |
| 0.48 | 330 | 0.5865 | 0.3865 | 65.45% |
| 0.49 | 330 | 0.5865 | 0.3865 | 65.45% |
| 0.50 | 329 | 0.5882 | 0.3882 | 65.35% |
| 0.51 | 329 | 0.5882 | 0.3882 | 65.35% |
| 0.52 | 329 | 0.5882 | 0.3882 | 65.35% |
| 0.53 | 328 | 0.6021 | 0.4021 | 65.55% |
| 0.54 | 328 | 0.6021 | 0.4021 | 65.55% |
| 0.55 | 327 | 0.6042 | 0.4042 | 65.75% |
| 0.56 | 326 | 0.6052 | 0.4052 | 65.64% |
| 0.57 | 325 | 0.6103 | 0.4103 | 65.85% |
| 0.58 | 321 | 0.6390 | 0.4390 | 66.36% |
| 0.59 | 264 | 0.6802 | 0.4802 | 65.53% |
| 0.60 | 141 | 0.7419 | 0.5419 | 64.54% |

## Active Picks Summary

- active_rows_total: `502`
- active_gate_pass_rows: `265`
- active_gate_pass_pct: `52.79%`

### Top Active Gate Pass (Top 25 by entry_score)

| Symbol | Direction | System | Strategy | entry_score | Score_num |
|---|---|---|---|---|---|
| BTCUSDT | LONG | battleground | crypto_keltner_compression_expansion_v1 | 1.0000 | 51 |
| BTC-USD | LONG | kimi_live_signals | crypto-bb-squeeze-scout | 1.0000 | 25 |
| BTC-USD | LONG | kimi_live_signals | crypto-fear-reversal-scout | 1.0000 | 25 |
| BTCUSDT | LONG | ai_challenge_kimi_moonshot | williams_r_oversold_recovery | 1.0000 | 5 |
| BTCUSDT | LONG | rapid_fire | ema_stack | 1.0000 | 0 |
| BTCUSDT | LONG | rapid_fire | macd_rsi_confluence | 1.0000 | 11 |
| BTC-USD | LONG | alpha_engine_fast | swing_structure | 1.0000 | 15 |
| BTC-USD | LONG | alpha_engine_fast | options_25delta_skew | 1.0000 | 13 |
| BTCUSDT | LONG | rapid_fire | stochrsi_macd_combo | 1.0000 | 11 |
| BTC-USD | LONG | riseoftheclaw | crypto-fear-reversal-scout | 1.0000 | 25 |
| BTCUSDT | LONG | super_signals | super consensus (alpha_engine, battleground, breakout_b) | 1.0000 | 66 |
| SOL-USD | LONG | kimi_live_signals | bollinger-squeeze | 1.0000 | 35 |
| SOL-USD | LONG | kimi_live_signals | crypto-fear-reversal-scout | 1.0000 | 35 |
| BTCUSDT | LONG | aggregated_picks | AuditEnsemble_LONG | 1.0000 | 77 |
| SOLUSDT | LONG | ai_challenge_kimi_moonshot | williams_r_oversold_recovery | 1.0000 | 5 |
| BTCUSDT | LONG | super_signals | super signal (super) via chatgpt_combined | 1.0000 | 83 |
| SOL-USD | LONG | alpha_engine_fast | exchange_reserve_decline | 1.0000 | 11 |
| SOLUSDT | LONG | rapid_fire | bollinger_squeeze | 1.0000 | 8 |
| SOL-USD | LONG | alpha_engine_fast | day_of_week_effect | 1.0000 | 13 |
| SOLUSDT | LONG | rapid_fire | ema_stack | 1.0000 | 0 |
| SOLUSDT | LONG | rapid_fire | stochrsi_macd_combo | 1.0000 | 11 |
| SOLUSDT | LONG | super_signals | super consensus (alpha_engine, alpha_engine_fast, chatgpt_combined) | 1.0000 | 25 |
| BTCUSDT | LONG | coinglass | coinglass_ratio_momentum | 1.0000 | 18 |
| BTCUSDT | LONG | ai_challenge_grok | keltner_compression_breakout | 1.0000 | 25 |
| BTCUSDT | LONG | incubator_gainer | incubator_gainer_composite | 1.0000 | 18 |

