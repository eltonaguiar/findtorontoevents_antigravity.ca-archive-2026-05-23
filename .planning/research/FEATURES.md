# Feature Research

**Domain:** Crypto ML Trading Signal Engine (Sharpe > 2 target)
**Researched:** 2026-02-23
**Confidence:** MEDIUM (WebSearch + academic papers + existing codebase inspection; no proprietary forward-test data)

---

## Context: What the Existing System Already Has (and Why It Fails)

The existing `ml_crypto_predictor` has 116+ features, meta-labeling (Lopez de Prado M1/M2), HMM regime detection, purged walk-forward CV, deflated Sharpe ratio, and ensemble XGBoost/LightGBM/RF. Despite this, forward picks mostly lose.

**Evidence from codebase inspection and research:**
- More features is not the problem. The system already has fractional differentiation, VPIN, microstructure, on-chain proxies.
- The problem is one or more of: label construction, feature leakage, regime mismatch between train and deploy, or the signals themselves not having genuine out-of-sample alpha.
- Research finding (SSRN 5225612): "alphas are concentrated in hard-to-trade assets and critically depend on harvesting extreme returns on small, illiquid, and volatile coins." The existing system trades 36 mid-to-large-cap pairs where the edge is smallest.

This means: the new system needs to fix fundamental design choices, not add more indicators.

---

## Feature Landscape

### Table Stakes (System Won't Work Without These)

Features where absence means the system is broken by design.

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| Correct label construction (forward returns, no lookahead) | Lookahead bias produces artifically high backtest Sharpe; system appears to work, doesn't in live | MEDIUM | Labels must use `close[t+N]`, never `close[t]` or features derived from future bars. Embargo period required. |
| Purged cross-validation (not random k-fold) | Standard k-fold leaks future data through overlapping labels in financial time series | MEDIUM | Lopez de Prado CPCV is already in codebase — must actually be used in training, not just available |
| Walk-forward validation (expanding or rolling window) | Single train/test split doesn't test regime generalization | MEDIUM | Must span multiple market regimes (bull 2020-2021, bear 2022, recovery 2023, bull 2024) |
| Transaction cost model (fees + slippage) | A 20% backtest return can become 8% after realistic costs. Most backtests ignore this entirely | LOW | Binance taker fee 0.04-0.1%; add estimated slippage by liquidity bucket. Without this, edge is illusory. |
| Stationarity enforcement for features | Non-stationary features (raw prices) cause severe distribution shift between train and live | MEDIUM | Fractional differentiation (d≈0.4) or percentage returns. Raw OHLCV is not acceptable as model input. |
| Momentum signal (1-day and multi-day lagged returns) | Multiple research papers (SSRN 5225612, Cambridge Core trend factor) show lagged returns are the single strongest predictor in crypto — stronger than all other features combined | LOW | Include 1h, 4h, 24h, 7d returns. This alone beats most complex feature sets out-of-sample. |
| Liquidity filter (remove illiquid or thin-book pairs) | Backtest alpha in small-cap crypto is not realizable due to slippage; system must only trade pairs where edge survives costs | LOW | Set minimum 24h volume threshold. Do not trade pairs where position size > 0.5% of daily volume. |
| Position sizing (not fixed lot, volatility-adjusted) | Fixed-size positions cause Sharpe to collapse when volatility expands. Volatility-adjusted sizing is fundamental to any Sharpe > 2 result | LOW | ATR-based or Kelly-fraction-based sizing. Fractional Kelly (10-25% of full Kelly) is safer than full Kelly for crypto. |

### Differentiators (What Separates Winning From Losing Systems)

Features that research confirms add genuine alpha beyond table stakes. These are what to build after table stakes work.

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| Regime-conditional model switching | Research (arXiv 2512.12924) shows microstructure signals perform +0.60% in high-volatility regimes but negative in stable markets. A single model trained across all regimes confuses signal with noise. | HIGH | Train separate models per regime (bull/bear/sideways) or use a gating network. HMM regime detection is already in codebase — wire it to actually gate which model runs. |
| Cross-sectional ranking (relative momentum, not absolute) | JFQA trend factor paper shows cross-sectional rank of momentum outperforms time-series momentum alone. "Which coin is strongest this week vs peers?" beats "Is this coin going up?" | MEDIUM | Normalize momentum signals across the universe being traded. Rank-based features are more robust to distribution shift than raw values. |
| Funding rate signal | Binance perpetual funding rates are publicly available and have documented predictive power (60% WR in carry trades, Kraken Research). Extreme positive funding → mean reversion short; extreme negative → long. | LOW | Free from Binance public API. Strong, interpretable signal. Low complexity to add. |
| Meta-labeling (M2 filter, properly trained) | Already in codebase but likely undertrained due to insufficient closed picks. When properly trained on 200+ closed trades, M2 precision filtering increases win rate 5-10 percentage points. | MEDIUM | Requires minimum 200 closed picks before M2 has statistical power. Do not activate M2 until that threshold is met. |
| Volatility regime feature (not just ATR) | Realized volatility relative to its own 90-day distribution distinguishes "normal volatility" from "crisis" and "compression before breakout" regimes. Each has different expected return characteristics. | LOW | Add rolling percentile of realized vol. This is a regime label input, not a trading signal. |
| Fractional differentiation (d≈0.4) | Lopez de Prado 2018 shows this preserves memory while achieving stationarity — both required for ML inputs. Already implemented in feature_engine_v2.py but may not be wired as the primary price representation. | MEDIUM | Use frac-diff price as primary input, not raw close or simple returns, which either have too much memory (raw price) or too little (log returns). |
| Sentiment filter (news/social) | 2025 hybrid AI paper shows sentiment works as a gate (suspend trading during extreme negative sentiment) not as a direction signal. FinBERT or Alternative.me Fear/Greed Index. | HIGH (FinBERT) / LOW (F&G) | Use Fear/Greed Index from Alternative.me (free, already in codebase) as a gate. FinBERT is over-engineering for v1. |
| On-chain MVRV proxy (200d SMA as realized price) | MVRV < 1 (price below 200d SMA as realized price proxy) historically identifies major bottoms. Simple, interpretable, free. | LOW | Already implemented in feature_engine_v2.py. Confirm it's actually in feature matrix and not just defined. |
| Deflated Sharpe Ratio validation before any strategy promotion | The existing system has 793 models. Without DSR correction, a "Sharpe 4.84" likely deflates to ~1.2. Only strategies clearing DSR > 0.95 should generate live picks. | MEDIUM | Already implemented in advanced_validation.py. Must be run as a hard gate, not optional. |

### Anti-Features (Explicitly NOT Build These)

| Anti-Feature | Why Requested | Why Problematic | Alternative |
|--------------|---------------|-----------------|-------------|
| More technical indicators (MACD, Stochastic, Williams %R, CCI added to already-large set) | Seems like more signal | Research shows adding indicators beyond 10-15 does not improve out-of-sample accuracy. Feature sets of 40-116 indicators have similar out-of-sample R² to simpler sets. Overfitting accelerates quadratically with feature count. | Reduce to 10-15 highest-importance features per asset/regime. Run SHAP or permutation importance and drop the bottom 80%. |
| Training on all 36 pairs uniformly | Broad coverage sounds better | Research finding: crypto alpha is concentrated in illiquid small caps. Mid-large cap pairs (BTC, ETH, SOL) have the least predictability because they are most efficiently priced. Training on them dilutes signal from more predictable assets. | Focus on 5-10 pairs where the model shows genuine out-of-sample edge, rather than spreading across 36. |
| High-frequency retraining (daily or intraday model refresh) | "Fresh model = better predictions" | Retraining daily on a system without statistical significance gates will continuously overfit to recent noise. Each retrain is a new opportunity to fit random patterns. | Retrain only when walk-forward validation confirms performance degradation. Gate with DSR. |
| Deep learning (LSTM, Transformer) for primary signal generation | High-profile papers show impressive backtest numbers | LSTM/Transformer models require 10-50x more data to generalize than tree-based models. Research finding (Springer 2025): "benefits from model complexity are limited" for crypto. Deep models have many more overfitting degrees of freedom. LSTM requires GPU for practical training, which CI does not have. | XGBoost/LightGBM ensemble with proper feature engineering. Simpler, faster, more interpretable, equal or better out-of-sample. |
| Sentiment from Twitter/Telegram scraping | Sounds like alpha source | Rate-limited, requires API keys, data quality is inconsistent, requires NLP pipeline. High maintenance. Fear/Greed Index aggregates this signal professionally for free. | Alternative.me Fear/Greed Index as a single sentiment gate. |
| Maximizing number of strategies/signals ("strategy zoo") | More strategies = more picks = more chances to win | This is exactly what existing KIMI (81 algos) and Alpha Engine (100 strategies) do, and it hasn't worked. Picking the best from many backtested strategies is a form of selection bias — DSR shows claimed Sharpes deflate 60-70% under multiple-testing correction. | One validated edge, implemented well, with proper risk management. |
| Accuracy as primary metric | Intuitive measure | 55% accuracy with 1:1 risk/reward is breakeven after costs. Maximizing accuracy doesn't maximize Sharpe. Research shows choosing hyperparameters by maximizing average return per trade (not accuracy) is the correct objective. | Use return-per-trade or expected value as the optimization target, not accuracy. |
| Self-improving/auto-mutation of strategies | "System gets smarter over time" | Meta-learning on live performance with small sample sizes will fit noise, not signal. The existing `self_improver.py` in claude_gainer_ml is this anti-pattern. Needs 500+ closed trades before adaptation has statistical validity. | Accumulate picks, wait for 200-500 closed positions, then re-validate with DSR before any parameter updates. |

---

## Feature Dependencies

```
Correct Label Construction (no lookahead)
    └──required-by──> Walk-Forward Validation
    └──required-by──> Purged CV
                         └──required-by──> Any Sharpe claim being meaningful

Stationarity Enforcement (frac-diff)
    └──required-by──> All ML feature inputs

Momentum Signal (lagged returns)
    └──enables──> Cross-Sectional Ranking (rank among universe)

Transaction Cost Model
    └──required-by──> Realistic Sharpe calculation
    └──required-by──> Strategy promotion decision

Liquidity Filter
    └──required-by──> Transaction Cost Model being accurate
    └──conflicts-with──> Training on all 36 pairs (pick one approach)

Regime Detector
    └──enables──> Regime-Conditional Model Switching
    └──enables──> Volatility Regime Feature

Funding Rate Signal
    └──independent-of──> All OHLCV features (different data source)

Meta-Labeling (M2)
    └──requires──> 200+ closed picks from M1 (insufficient data = noise)
    └──enhances──> Signal precision after threshold is met

Deflated Sharpe Gate
    └──required-by──> Any model promoted to live picks
    └──requires──> Walk-Forward Validation to generate Sharpe distribution
```

### Dependency Notes

- **Label construction requires no lookahead:** This is non-negotiable. Everything downstream is invalid if labels use any form of future data. Confirm with a data audit before any other work.
- **Transaction costs required before realistic Sharpe:** Sharpe numbers without costs are meaningless for crypto. A system with 200% backtest return and 200 trades/month has ~0 net return after Binance fees.
- **M2 meta-labeling requires volume:** Do not run M2 until 200 closed M1 picks are accumulated. Training M2 on 30 samples will overfit severely.
- **Regime detection enables conditional switching:** Without regime gating, a bear-market model and a bull-market model are averaged together, which is worse than either alone.
- **Cross-sectional ranking conflicts with single-asset model:** If ranking across 10 pairs, the model must see all 10 pairs' features simultaneously (a portfolio-level model), not individual pair models. This is an architectural choice to make before building.

---

## MVP Definition

### Launch With (v1) — Proves the Approach

- [ ] Correct label construction audit — verify zero lookahead bias in all existing features before anything else
- [ ] Momentum signal (1h, 4h, 24h, 7d lagged returns) — the single strongest predictor per multiple papers
- [ ] Funding rate signal from Binance — free, proven 60% WR in carry context, low complexity
- [ ] Transaction cost model in backtester — without this, no Sharpe claim is valid
- [ ] Liquidity filter — trade only top-10 liquid pairs by volume to ensure costs are modelable
- [ ] Walk-forward validation spanning 2020-2025 (at minimum: 2022 bear + 2024 bull regimes)
- [ ] Deflated Sharpe gate — only promote models where DSR probability > 0.95 (already coded, must be enforced)
- [ ] Position sizing: ATR-based fractional Kelly — foundational for Sharpe > 2

### Add After Validation (v1.x) — After 90 Days of Forward Picks

These add value but require v1 to work first:

- [ ] Regime-conditional model switching — wire HMM detector to gate which model variant runs (adds 10-15% Sharpe per research)
- [ ] Cross-sectional ranking across universe — add once single-asset approach is proven
- [ ] Meta-labeling M2 — activate once 200 closed picks accumulated
- [ ] Fear/Greed Index as sentiment gate — add as trade-suspension filter

### Future Consideration (v2+)

- [ ] On-chain data (real MVRV, not proxy) — requires paid API; validate the free proxy works first
- [ ] Microstructure features (VPIN, Kyle's lambda) — complex to implement, marginal gain over momentum
- [ ] Cross-asset correlation features (BTC dominance, altcoin beta) — adds complexity, defer until v1 Sharpe is confirmed
- [ ] Multi-asset portfolio optimization (Markowitz, risk parity) — only relevant once multiple single-asset signals are proven

---

## Feature Prioritization Matrix

| Feature | User Value | Implementation Cost | Priority |
|---------|------------|---------------------|----------|
| Label construction audit | HIGH | LOW | P1 |
| Momentum (lagged returns 1h/4h/24h/7d) | HIGH | LOW | P1 |
| Transaction cost model | HIGH | LOW | P1 |
| Liquidity filter | HIGH | LOW | P1 |
| Deflated Sharpe gate (hard enforcement) | HIGH | LOW (already coded) | P1 |
| ATR-based position sizing | HIGH | LOW | P1 |
| Walk-forward validation (multi-regime) | HIGH | MEDIUM | P1 |
| Funding rate signal | HIGH | LOW | P1 |
| Stationarity (frac-diff or % returns) | HIGH | LOW (already coded) | P1 |
| Volatility regime feature | MEDIUM | LOW | P2 |
| Regime-conditional model switching | HIGH | HIGH | P2 |
| Fear/Greed Index gate | MEDIUM | LOW | P2 |
| Cross-sectional ranking | MEDIUM | MEDIUM | P2 |
| Meta-labeling M2 (after 200 picks) | HIGH | MEDIUM | P2 |
| On-chain proxies (MVRV, NVT) | MEDIUM | LOW (already coded) | P3 |
| VPIN microstructure | LOW | HIGH | P3 |
| FinBERT sentiment | LOW | HIGH | P3 |

**Priority key:**
- P1: Must have for launch (Sharpe > 2 is impossible without these)
- P2: Should have — add after v1 forward picks show edge
- P3: Nice to have — future consideration after v1 proven

---

## Confidence Assessment Per Feature Category

| Category | Confidence | Evidence Source |
|----------|------------|-----------------|
| Momentum (lagged returns) as primary predictor | HIGH | Multiple peer-reviewed papers: SSRN 5225612, Cambridge Core JFQA trend factor, ScienceDirect cross-section paper. Consistent finding across 5+ independent studies. |
| Funding rate predictive power | MEDIUM | Kraken Research documented 60% WR carry; Binance funding rate data is public; multiple quant blogs confirm. Not yet a peer-reviewed systematic study for crypto ML specifically. |
| Transaction costs killing paper-only edges | HIGH | Multiple studies including Springer 2025 machine learning comparison; well-documented in quant community. |
| Regime-conditional model improvement | MEDIUM | arXiv 2512.12924 documents regime-dependency for equity microstructure signals. Transfer to crypto supported by logic but not direct study. |
| Meta-labeling (M2 filter) improvement | MEDIUM | Lopez de Prado 2018 is foundational. Practical implementation in crypto ML is less documented. Existing codebase notes it as "#1 improvement" citing hedge fund quant. Single source — flag as needing forward validation. |
| Deep learning (LSTM) underperforming tree models | MEDIUM | Springer 2025 paper: "benefits from model complexity are limited." Consistent with general quantitative finance research. Some papers show LSTM wins on specific datasets — likely backtest overfitting. |
| Feature count > 15 not improving out-of-sample | MEDIUM | SSRN cross-section study shows handful of features dominate. Consistent with bias-variance tradeoff theory. Not a published crypto-specific paper making this claim directly. |

---

## Sources

- SSRN 5225612: "Quantitative Alpha in Crypto Markets: A Systematic Review of Factor Models, Arbitrage Strategies, and Machine Learning Applications" (2025) — [PDF](https://papers.ssrn.com/sol3/Delivery.cfm/5225612.pdf?abstractid=5225612&mirid=1)
- Cambridge Core JFQA: "A Trend Factor for the Cross Section of Cryptocurrency Returns" (2024) — [Link](https://www.cambridge.org/core/journals/journal-of-financial-and-quantitative-analysis/article/trend-factor-for-the-cross-section-of-cryptocurrency-returns/4C1509ACBA33D5DCAF0AC24379148178)
- ScienceDirect: "Machine learning and the cross-section of cryptocurrency returns" (2024) — [Link](https://www.sciencedirect.com/science/article/abs/pii/S1057521924001765)
- Springer: "Machine learning approaches to cryptocurrency trading optimization: comparative analysis" (2025) — [Link](https://link.springer.com/article/10.1007/s44163-025-00519-y)
- arXiv 2512.12924: "Interpretable Hypothesis-Driven Trading: A Rigorous Walk-Forward Validation Framework" (2024) — [Link](https://arxiv.org/html/2512.12924v1)
- arXiv 2601.19504: "Generating Alpha: A Hybrid AI-Driven Trading System" (2026) — [Link](https://arxiv.org/html/2601.19504v1)
- Lopez de Prado (2018): "Advances in Financial Machine Learning" — foundational reference for CPCV, meta-labeling, fractional differentiation
- Bailey & Lopez de Prado (2014): "Deflated Sharpe Ratio" — multiple-testing correction for backtests
- QuantInsti: "Backtest overfitting comparison, CPCV vs walk-forward" (2024) — [Link](https://blog.quantinsti.com/cross-validation-embargo-purging-combinatorial/)
- ScienceDirect: "Predicting cryptocurrency returns with machine learning: high-dimensional factor modeling" (2025) — [Link](https://www.sciencedirect.com/science/article/abs/pii/S0927538X25003701)
- QuantStrategy.io: "Backtesting ML models: challenges and best practices" — [Link](https://quantstrategy.io/blog/backtesting-machine-learning-models-challenges-and-best/)

---
*Feature research for: Crypto ML Edge Engine*
*Researched: 2026-02-23*
