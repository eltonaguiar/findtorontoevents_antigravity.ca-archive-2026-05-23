# VT Baby Strategy Portfolio Optimization

**Date:** 2026-04-13
**Module:** `alpha_engine/baby_portfolio_optimizer.py`
**Output JSON:** `.tmp-validation-mcp/baby_portfolio_weights.json`
**Scope:** 7 `ag_vt_*` baby strategies shipped in `alpha_engine/antigravity_strategies.py`.

The 4 non-vt strategies (`ag_vwap_rsi_institutional`, `ag_liquidation_cascade_contrarian`, `ag_regime_sentinel_composite`, `ag_rsi_pairs_arbitrage`) are **excluded** from this first pass because they do not have exported daily equity curves. They should be added once backtest artifacts are produced — the optimizer already accepts any `{name: df}` dict, no code change required.

## Methodology

1. Load each strategy's `equity.csv` (vibe-trading mega_v2 / `.tmp-validation-mcp/` artifacts).
2. Inner-join on timestamp → 1,253 overlapping daily observations (2021-04-15 .. 2026-04-10).
3. Compute daily pct returns, sample covariance (annualized ×252), and Pearson correlation.
4. Apply a Ledoit-Wolf-style shrinkage toward a scaled-identity target plus a 1e-6 ridge to guarantee positive-definiteness. Shrinkage intensity α = **0.303** (mild — the empirical covariance is well-conditioned at n=1,253).
5. Run three optimizers and a blended average:
   - **Equal weight** — baseline, 14.29% each.
   - **Risk parity** — inverse-vol divided by per-row correlation sum (redundancy penalty).
   - **MVO max-Sharpe** — SLSQP on annualized mean / shrunk covariance, long-only, 40% cap.
   - **Blended** — 20% equal / 40% risk parity / 40% MVO (hedges MVO concentration against risk-parity over-diversification).

## Correlation matrix (daily returns)

| | gold | dual_ma | rsi2_com | rsi2_etf | rsi2_eq | bb_vol | rsi_ovr |
|---|---|---|---|---|---|---|---|
| **ag_vt_donchian_gold**            |  1.000 |  0.042 |  0.143 |  0.027 |  0.013 |  0.071 | -0.019 |
| **ag_vt_dual_ma_volfilter_etf**    |  0.042 |  1.000 | -0.072 |  0.166 |  0.084 |  0.017 |  0.055 |
| **ag_vt_adx_rsi2_commodity**       |  0.143 | -0.072 |  1.000 |  0.027 |  0.039 |  0.044 |  0.005 |
| **ag_vt_adx_rsi2_etf**             |  0.027 |  0.166 |  0.027 |  1.000 |  0.340 | -0.086 | -0.279 |
| **ag_vt_adx_rsi2_equity**          |  0.013 |  0.084 |  0.039 |  0.340 |  1.000 |  0.030 | -0.119 |
| **ag_vt_bb_volume_mr_etf**         |  0.071 |  0.017 |  0.044 | -0.086 |  0.030 |  1.000 |  0.404 |
| **ag_vt_rsi_etf_overlay**          | -0.019 |  0.055 |  0.005 | -0.279 | -0.119 |  0.404 |  1.000 |

### Diversification highlights

- **Most redundant pair:** `ag_vt_bb_volume_mr_etf` <-> `ag_vt_rsi_etf_overlay` at **ρ = +0.404**. Both are mean-reversion overlays on the same SPY/QQQ/XLK basket — they share a weight budget.
- **Second-most redundant:** `ag_vt_adx_rsi2_etf` <-> `ag_vt_adx_rsi2_equity` at **ρ = +0.340**. Same strategy family across ETF and single-name equity baskets.
- **Most diversifying pair:** `ag_vt_adx_rsi2_etf` <-> `ag_vt_rsi_etf_overlay` at **ρ = -0.279**. Trend-follower vs mean-reverter on the same ETF basket — structurally anti-correlated and a great hedge.
- **Donchian Gold is a clean satellite:** all its off-diagonals are |ρ| ≤ 0.143. Gold trend-following is near-orthogonal to equity/ETF tactics.
- **Commodity diversification works:** `ag_vt_adx_rsi2_commodity` shows near-zero correlation with all three equity/ETF strategies.

The fact that average off-diagonal |ρ| is only ~0.09 is the key finding — these seven strategies are genuinely diversifying and the equal-weight baseline already captures most of the achievable Sharpe.

## Optimizer outputs

| strategy                       | equal  | risk parity | MVO    | **blended** |
|--------------------------------|-------:|------------:|-------:|------------:|
| ag_vt_donchian_gold            | 14.29% | 14.28%      | 24.87% | **18.52%**  |
| ag_vt_dual_ma_volfilter_etf    | 14.29% | 16.05%      | 14.24% | **14.97%**  |
| ag_vt_adx_rsi2_commodity       | 14.29% | 16.84%      | 15.25% | **15.69%**  |
| ag_vt_adx_rsi2_etf             | 14.29% | 16.71%      |  9.68% | **13.41%**  |
| ag_vt_adx_rsi2_equity          | 14.29% | 10.54%      |  9.60% | **10.91%**  |
| ag_vt_bb_volume_mr_etf         | 14.29% | 15.26%      |  4.87% | **10.91%**  |
| ag_vt_rsi_etf_overlay          | 14.29% | 10.32%      | 21.49% | **15.58%**  |

### Annualized portfolio Sharpe

| weighting    | Sharpe |
|--------------|-------:|
| equal        |  1.132 |
| risk parity  |  1.132 |
| MVO          |  **1.217** |
| blended      |  1.192 |

MVO lifts Sharpe by **+0.085 (+7.5%)** vs equal-weight baseline; blended captures +0.060 (+5.3%) while staying closer to equal-weight. Risk parity produces essentially the baseline Sharpe here because the per-strategy vols are already similar — the redundancy penalty mostly reshuffles within clusters.

## Recommendation

**Adopt the `blended` weights** in the audit dashboard and scanner allocator.

Rationale:
- MVO's +7.5% Sharpe uplift is real but concentrated: it pushes 25% into Donchian Gold (~2 picks/yr) and 21% into RSI ETF overlay (~2 picks/yr). That level of concentration into rarely-firing strategies risks substantial tracking error if either strategy simply doesn't trigger for a quarter. Blended caps gold at 18.5% and RSI overlay at 15.6%, preserving most of the diversification benefit.
- Risk parity correctly identifies that `ag_vt_rsi_etf_overlay` and `ag_vt_bb_volume_mr_etf` are the most-correlated pair (ρ=0.404) and shares budget. Blended inherits that correction.
- Equal-weight is a safe prior and keeps the blended result from collapsing if future re-estimations produce noisier covariance.

### Secondary findings worth flagging

- The trend/mean-revert pair on ETFs (`adx_rsi2_etf` vs `rsi_etf_overlay`, ρ = -0.279) is a textbook hedge — deliberately loading both is a cheap volatility reducer even when neither is individually top-Sharpe. This is why MVO keeps both despite their negative correlation.
- `ag_vt_donchian_gold` and `ag_vt_adx_rsi2_commodity` should **not** be treated as one "commodity budget" — ρ is only 0.143, MVO assigns them independent allocations.
- Consider re-running this optimizer monthly — the module is intentionally zero-state and side-effect-free for exactly this purpose.

## Follow-ups

- Add the four non-vt strategies as soon as their equity curves are exported.
- Optional: Black-Litterman prior boosting Donchian Gold / RSI ETF overlay — skeleton not implemented here; would require explicit view vectors + uncertainty.
- CVaR-budgeted variant (risk-analysis skill) — interesting if we want tail-aware sizing instead of variance-based.
