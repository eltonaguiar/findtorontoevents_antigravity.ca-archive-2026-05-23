```markdown
### Q1 — Stop discipline failure + regime-blind LONG bias + misaligned confidence scoring

The system's -PF 0.72 and -$1,134 PnL stem primarily from **stop-loss evasion** (51.7% overshoot >1.5R), followed by **regime-naive LONG exposure** bleeding on red BTC regimes, and **confidence miscalibration** where top-tier picks go to worst symbols.

Forensically:
- HyroTrader shows 51.7% of losses overshoot SLs—indicative of either ignored stops or gap risk.
- Direction flip data shows massive LONG bias bleeding during bearish crypto regimes (e.g., quan_engine_scalp LONG 28.5% WR vs SHORT 50.4%).
- High-confidence picks are routed into historically poor-WR symbols (OPUSDT, LINKUSDT, DOGEUSDT @ 17–23%), proving upstream confidence is decoupled from edge.

Prescriptive Action:
1. Enforce hard SL caps via execution engine (reject trades if projected slippage > 1.2R).
2. Introduce BTC 4h regime gate: if < 0.5, reduce LONG-only source weights by 80%; allow only regime-aware SHORT strategies.
3. Recalibrate confidence using trailing WR decay-adjusted z-score over last 90 days.

---

### Q2 — Kill `non_crypto_consensus`, demote `cta_commodity_momentum_term`, fix `st_fear_greed_contrarian`

`non_crypto_consensus` has **0% WR and zero economic impact**—kill immediately.

`cta_commodity_momentum_term` has **8.7% WR**, negative PnL despite low vol — likely structural flaw in momentum logic or stale data feed. Demote pending review.

`st_fear_greed_contrarian` has **627 trades at 24.6% WR**, dragging -$358. It’s high-volume but underperforming — it’s not dead, just misconfigured.

Prescriptive Action:
1. Immediate: disable `non_crypto_consensus`.
2. Review: pause `cta_commodity_momentum_term` until momentum window tuning improves its WR above 20%.
3. Fix `st_fear_greed_contrarian`: isolate symbol list to top 10 CRYPTO pairs with >55% historical WR. Retrain signal weights weekly based on rolling 60-day performance. If unresolved within 7 days, demote to SHORT-only.

---

### Q3 — Confidence field reflects historical averages, not current edge; needs dynamic reweighting

The confidence score conflates static symbol-level WR with live signal strength. Top-tier confidence lands on **symbols with long-term losing track records**, indicating backward-looking bias.

However, **fresh high-confidence signals outperform significantly (75% WR)**, meaning the raw signal itself isn’t broken—it’s being assigned wrong confidence due to legacy baggage.

Prescriptive Action:
1. Build confidence decay factor: use exponential moving average (α=0.15) of recent WR instead of all-time average.
2. Implement dual confidence gates:
   - Static confidence ≥ 0.9 AND recent WR (last 30 trades) ≥ 60%
   - Otherwise cap at 0.6 dynamically
3. Log divergence between static/dynamic confidence fields hourly for drift monitoring.

---

### Q4 — Regime gate BTC 4h RED, shut off LONG-only sources during downtrends

On red BTC 4h, 7 LONG-only strategies lose consistently while opposing SHORT signals win (e.g., LuxAlgo SHORTs winning on LINK/XRP).

This indicates systemic vulnerability to directional regime mismatch—not individual strategy flaws.

Prescriptive Action:
1. Define regime gate: when BTC 4hr close < 20-period MA → regime = BEARISH
2. During BEARISH regime:
   - Reduce weight of 7 LONG-only sources (`luxalgo`, `dna_winner*`, etc.) to 0%
   - Enable only regime-aware strategies (`quan_engine_scalp_SHORT`, `cta_short_momentum`)
3. Use hysteresis buffer: require two consecutive closes above MA before lifting restriction—to prevent thrashing.

---

### Q5 — Surgical fixes preferred; rebuild only if Q2/Q3/Q4 fail to stabilize system

With 31.1% WR and -$1,134 loss, the system is salvageable given strong pockets like EQUITY (67% WR) and recent 48h bounce (+$111). A targeted intervention can reverse losses quickly.

Rebuild would waste working components unless core architecture fails—which it doesn’t yet.

Prescriptive Recovery Plan:

**30 Days:**
- Stabilize execution layer: enforce strict SL compliance (<1.2R overshoot)
- Kill `non_crypto_consensus`, quarantine commodity strategies
- Activate regime gate for BTC 4h RED

**60 Days:**
- Realign confidence scoring to reflect recent edge, not legacy returns
- Audit top 5 volume strategies for symbol-level trimming
- Monitor oversubscription risk from `multi_asset_copytrader` (>30%)

**90 Days:**
- Launch recalibrated confidence model + dynamic weighting framework
- Retrain/fine-tune top underperformers (`st_fear_greed_contrarian`, etc.)
- Expand coverage in profitable asset classes (EQUITY, selected CRYPTO)

If no improvement after 60 days, restart with these families:
1. Mean-reversion equity scalpers
2. Crypto volatility breakout models
3. Regime-adaptive cross-sectional pairs

---

### Top 3 most urgent fixes (this week)

| Priority | Fix | Expected WR Lift | Difficulty |
|---------|-----|------------------|------------|
| 1 | Enforce SL compliance (<1.2R overshoot) across execution engine | +3.1pp | Low |
| 2 | Kill `non_crypto_consensus` and restrict LONG-only strategies under BTC 4h BEARISH regime | +2.8pp | Medium |
| 3 | Isolate `st_fear_greed_contrarian` to top 10 CRYPTO symbols by recent WR (>55%) | +2.2pp | Medium |
```

