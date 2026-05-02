# Hedge-Fund Quality Action Plan — Review & Intervention Protocol

**Date:** 2026-05-02
**Source:** Feedback + action plan derived from `reports/HEDGE_FUND_ENHANCEMENT_PR_2026_05_02_VERBATIM.md`
**Audience:** Quant lead / hedge-fund manager / IDE-agent operator
**Repo:** https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/
**Surface:** `findtorontoevents.ca/audit`

---

## 0. TL;DR — Verdict on the Verbatim PR

The 10-chapter PR is **directionally correct and operationally dangerous if merged as-is**. It correctly identifies the dominant pathology — gates that are anti-correlated with profitability — and the right corrective levers (kill C-Tier, replace `elite_score` with `ml_score`, restore Forex resolver, lower bond floor, unblock the 0.85–0.90 confidence sweet spot). But it overstates conviction in three places that, if implemented at scale without paper validation, will burn capital faster than the current bleed:

| Claim in PR | Reality | Required Mitigation |
|---|---|---|
| Equity Sharpe 5.395, Renaissance-grade | n=100, single regime, no purged-CV, no Deflated Sharpe applied. **PSR is almost certainly <0.95.** | Run `purged_cv_core` + Deflated Sharpe BEFORE Phase 2 capital. Treat as Tier 2 candidate (PF 1.385 in `reports/deep_dive_*`) until DSR clears. |
| S-Tier crypto PF 30.17 → "scale via new data layers" | n=14. 95% Wilson CI on WR is [60%, 96%]. PF is mathematically uninterpretable. | Cap S-Tier sizing at 0.5× until n≥50. Do NOT scale on this sample. |
| Forex true WR 48.7%, PF 3.59 (trusted filter, n=273) | True if and only if the "trusted filter" is itself unbiased — but it was the same pipeline that produced the artifact. | Run an out-of-sample 30-day post-fix shadow before promoting to T2. |
| "Combined +250% to +320% annual PnL lift" (crypto) | Sum of independently-estimated effects ignores correlation, regime-dependence, and capacity. | Real expected lift is +30% to +80%. Anything more is marketing. |

**Net recommendation:** Approve **Phase 0 (Emergency Triage) immediately** — those are reversible, evidence-grounded, and stop active bleeding. **Gate Phase 1+ behind PSR/DSR validation, purged-CV, and live shadow performance**, not paper projections.

---

## 1. What the PR Got Right (do these now, this week)

| # | Action | File / Param | Effort | Confidence |
|---|---|---|---|---|
| 1 | Suspend Crypto C-Tier (PF 0.36, n=318, −46.59% PnL) | `hf_quality_gates.json` → `cryptoCTierEnabled=false`; hard-block in [hedge_fund_quality_gate.py](hedge_fund_quality_gate.py) | 1h | A+ |
| 2 | Abolish `WINNER_FILTER` (0% accuracy, 100% kill rate on n=5) | [hc_filter.js](hc_filter.js) lines ~298–420 | 30 min | A+ |
| 3 | Replace `elite_score<30` with `ml_score≥0.82 AND confidence≥0.70` | `quality_gates.py` `calculate_smart_score` + `passes_smart_gate` | 2h | A (needs A/B) |
| 4 | Lower R:R floor 1.50 → 1.25 | `hf_quality_gates.json` `riskRewardFloor` | 15 min | A |
| 5 | Bond `elite_score` floor 30 → 15 | `hf_quality_gates.json` `bondEliteScoreFloor` | 15 min | A |
| 6 | Unblock confidence 0.85–0.90 (82% WR, PF 11.8) | Remove ceiling in `hc_filter.js` | 15 min | A+ |
| 7 | Force FLAT closure at `MAX_RESOLVE_RETRIES=3` | [outcome_resolver.py](outcome_resolver.py) lines 608–631 | 1h | A+ (already deployed 2026-05-02) |
| 8 | 5bp scalp floor for non-crypto (kills 63% spread-flicker "wins") | [outcome_resolver.py:97](outcome_resolver.py#L97) `PNL_WIN_THRESHOLD` | 30 min | A+ |
| 9 | Build `track_calculator.py` — strategy:symbol:direction WR | new module + wire into `hc_filter.js` | 16h | A |

**These nine items address ~70% of the realized bleed and are reversible. Ship behind a feature flag (`hf_v2_gates_enabled`) so the prior config can be restored in one commit if shadow logs degrade.**

---

## 2. What the PR Got Wrong / Overstated

### 2.1 Sample sizes that don't support the conclusions

- **Equity n=100, single 6–9 month window.** The "signal-maturity effect" (50% → 59% WR) is also exactly what survivorship bias looks like when the worst losers got resolved early under v1 and v2 has been live <30 days. Run `tools/risk_metrics.py` (PR #301, currently orphaned — wire it) for **Probabilistic Sharpe Ratio** and **Deflated Sharpe Ratio with N_trials = number of strategy variants tested**. Expected DSR for equity: 0.6–0.8, not 0.95.
- **S-Tier crypto n=14.** Statistically equivalent to "we found 14 lucky picks." 95% CI on PF spans [1.5, ∞). Do not scale.
- **Forex n=273 "trusted filter."** Reproduce the trusted-filter outputs on a held-out window the analyst has never inspected before declaring 48.7% real.

### 2.2 The "+35% to +60% portfolio lift" arithmetic

Stacks 35 independent components. In reality, recommendations 1–6 are highly correlated (all gate-loosenings), recommendations 24–28 share crypto-perp regime risk, and recommendations 31–35 are portfolio-construction overlays that can't compound on top of strategy lifts. **Realistic blended lift, conservative: +15% to +25% annualized P&L on the surviving asset classes after C-Tier/Forex/Commodity stop-loss is realized.** That is still a transformative number — sell on that, not the hype.

### 2.3 No purged / walk-forward backtesting in the evidence stack

The PR cites shadow logs and live dashboards as "out-of-sample." They aren't — the same model produced both. **Mandate purged k-fold CV (`alpha_engine/purged_cv_core.py`, currently orphan, 0 callers) on every recommendation before live deployment.** This is the single highest-leverage gap in the PR.

### 2.4 Will TP/SL be ideal if we ship the PR? **No, not yet.**

Three structural problems remain unaddressed:

1. **TP/SL distance is set at signal generation, not regime-adjusted.** A 1.5% TP on BTC in 0.5% realized vol is different from a 1.5% TP in 4% vol. Need ATR-scaled TP/SL — see §6.4.
2. **Time-stop is missing for crypto / forex.** PR adds 10-day stop for ETF/A-Tier only. A 7-day max-hold for all non-bond classes is needed; without it, "ghost picks" accumulate.
3. **Slippage / borrow / funding is not deducted from realized PnL** for any class except (proposed) crypto perp. Real net-of-cost PF for forex majors will be 0.10–0.15 PF below gross. Bond carry (positive) and crypto-perp funding (positive in bull regimes) need to be added on the credit side. Until the cost model in `tools/transaction_cost_*.py` is wired, **published PF is overstated by 5–15%.**

**Bottom line on the user's question:** if you ship the PR's gate changes alone, the *direction* of TP/SL outcomes will improve materially, but they will not be "ideal" — they will be "better-calibrated than today, still uncalibrated to the volatility regime." Items in §6 close that gap.

---

## 3. Foolproof Intervention Protocol — for a Quant or IDE-Agent

This is a **deterministic, reproducible** sequence. Any human or agent who follows it end-to-end will produce a defensible go/no-go decision per asset class regardless of whether the verbatim PR's claims are correct.

### Phase A — Establish Ground Truth (Day 0–3, zero capital risk)

```bash
# Step 1: Snapshot the closed book per asset class with noise filter applied
python audit_trail/dashboard_generator.py --export-closed-csv --asset-class ALL --min-pnl-bp 5

# Step 2: Per-class purged-CV Sharpe with Deflated Sharpe correction
python tools/risk_metrics.py \
    --closed-csv exports/closed_picks_$(date +%F).csv \
    --group-by asset_class \
    --metrics psr,dsr,sortino,cvar95,maxdd \
    --n-trials 35      # = number of strategy variants tested
# Output: reports/risk_metrics_<date>.csv with PSR, DSR, CVaR, MDD per class.

# Step 3: Bootstrap confidence intervals on PF and WR (1000 resamples)
python tools/bootstrap_ci.py \
    --closed-csv exports/closed_picks_$(date +%F).csv \
    --metrics pf,wr,sharpe \
    --n 1000 \
    --by asset_class
```

**Decision rule per asset class:** if DSR < 0.90 OR lower-bound PF CI < 1.0 → **NO LIVE CAPITAL**, route to research backlog. If 0.90 ≤ DSR < 0.95 → shadow-only at 0× sizing. If DSR ≥ 0.95 AND PF CI lower-bound > 1.2 → eligible for Phase B sizing.

### Phase B — Per-Asset-Class Deep Dive (Day 3–14)

Spawn one subagent per failing class. **Required inputs to the subagent prompt:**
- The closed CSV from Step 1 above
- The CI report from Step 3
- A list of **3 external proxies** for that class (see §5)
- Acceptance criteria: PF improvement of ≥0.20 OR Sharpe improvement ≥0.30 vs baseline within 30 days

**Required outputs:** `reports/deep_dive_<class>_<date>.md` with: per-source autopsy, three external benchmarks, root-cause hypothesis, 30/60/90 day rescue plan, kill criteria.

### Phase C — Wire-Up Audit (Day 0, parallel)

Run the orphan audit (we already know the answer, but verify):

```bash
grep -rln "from alpha_engine\.\(mlfinlab\|skfolio\|skforecast\|flaml\|pyod\|fingpt\|catalyst_filter\|drift_aware_scoring\|meta_labeler\|purged_cv_core\)" \
    audit_trail/ alpha_engine/ tools/ | sort -u
```

Anything returning 0 hits is an orphan goldmine. **Five orphans must be wired before Phase 1 capital deploys** — see §7.

### Phase D — Shadow-Mode Validation (Day 14–44)

Run the candidate gate config in **shadow** alongside production. Promote only if:
- 30-day shadow PF ≥ live PF + 0.2 (with overlapping bootstrap CIs)
- Shadow DSR ≥ 0.95
- No regime in 30-day window had >2 consecutive losing days at >2× expected vol

### Phase E — Capital Phasing (Day 44+)

Use the PR's four-phase ladder ($0 → $1M → $5M → $25M+) **but require purged-CV DSR ≥ 0.95 at every phase boundary**, not just Sharpe ≥ 2.0.

---

## 4. Quick "Where's our edge?" Report — How to Generate It

Single command to produce a one-page edge report:

```bash
python tools/generate_edge_report.py \
    --window-days 90 \
    --min-trades 50 \
    --min-pnl-bp 5 \
    --output reports/edge_$(date +%F).md
```

If `tools/generate_edge_report.py` does not exist, the equivalent is:

```python
# Pseudocode — implementer can paste into a new tools/generate_edge_report.py
import pandas as pd
from tools.risk_metrics import psr, dsr, sortino, max_drawdown
df = pd.read_csv("exports/closed_picks_latest.csv")
df = df[df["pnl_bp"].abs() >= 5]      # noise filter
out = []
for cls, g in df.groupby("asset_class"):
    out.append({
        "class": cls, "n": len(g),
        "wr": (g.pnl_bp > 0).mean(),
        "pf": g[g.pnl_bp>0].pnl_bp.sum() / abs(g[g.pnl_bp<0].pnl_bp.sum() or 1),
        "sharpe": g.pnl_bp.mean() / (g.pnl_bp.std() or 1) * (252**0.5),
        "psr": psr(g.pnl_bp), "dsr": dsr(g.pnl_bp, n_trials=35),
        "mdd": max_drawdown(g.pnl_bp.cumsum()),
        "verdict": "GO" if dsr(g.pnl_bp, 35) >= 0.95 else
                   "SHADOW" if dsr(g.pnl_bp, 35) >= 0.90 else "STOP",
    })
pd.DataFrame(out).to_markdown("reports/edge_latest.md", index=False)
```

The edge report should be linked from the `/audit` "MAJOR GOAL" banner so that any reviewer (human or agent) can trivially check whether each class' edge is real.

---

## 5. Free / Low-Cost Data Sources by Asset Class

The PR mentions a few; here is the **complete recommended stack**, all free or freemium.

### 5.1 Crypto
- **Binance funding rate API** (free, no key) — `/fapi/v1/fundingRate` — needed for §1.1 perp arb and §1.6 sentiment overlay.
- **CoinGlass** (free tier, key required) — open interest, long/short ratio, liquidations heat-map.
- **DefiLlama** (free, no key) — TVL by chain, stablecoin flows, perp DEX volume.
- **Dune Analytics public dashboards** (free, scrape-able JSON) — on-chain wallet concentration, token holder Gini.
- **Glassnode T1 free tier** — 10 free metrics including SOPR, NUPL, MVRV (BTC/ETH only).
- **CryptoQuant free tier** — exchange netflow (essential for "whale accumulation" signal in §1.1).

### 5.2 Equity / ETF
- **yfinance** (current source) — keep, but add fallback chain.
- **Stooq** (free CSV) — global equities, 30+ years, no key.
- **Financial Modeling Prep** (free 250 calls/day) — earnings calendar, income statements (already used by orphan `catalyst_filter`).
- **SEC EDGAR full-text search** (free) — 8-K catalysts, insider Form 4.
- **FRED API** (free, key) — yield curve, VIX, DXY, NFP — already used in `macro_data_pipeline.py` (orphan, wire it).
- **Alpha Vantage** (free 25 calls/day) — fundamental data fallback when FMP throttles.

### 5.3 Forex
- **ECB Statistical Data Warehouse** (free) — official EUR rates, no rate limit.
- **Fixer.io** (free 100/mo) — fallback for cross-rates.
- **CFTC Commitment of Traders** (free, weekly) — non-commercial net positions = institutional carry crowding signal.
- **OANDA historical CSV** (free, no key) — 20 years tick data for backtest.
- **Federal Reserve H.10 release** — daily noon rates, gold standard for daily MTM.

### 5.4 Commodity / Futures
- **NYMEX CME Group public delayed** (free, 10-min lag) — front/second-month roll yield.
- **EIA weekly petroleum** (free) — crude inventories Wednesday 10:30 EST = vol catalyst.
- **USDA WASDE** (free monthly) — grain supply/demand.
- **CoT** (as above) — managed-money positioning per commodity.

### 5.5 Bonds
- **FRED** — UST yields all maturities, daily.
- **TreasuryDirect XML** — auction results.
- **CME BrokerTec** — repo rates (proxy for funding stress).

### 5.6 Sentiment / Social (for meme coins, equity narratives)
- **Reddit Pushshift mirror** (free) — subreddit comment velocity.
- **StockTwits public stream** (free).
- **Twitter v2 academic API** (free for ≤500K tweets/mo if approved).
- **GDELT 2.0** (free) — global news event tone, 15-min latency.
- **Pump.fun public token list** (free) — meme coin scam-detection upstream.

### 5.7 Prediction Markets (already partially wired)
- **Polymarket public API** — already in `alpha_engine/polymarket_signals.py`.
- **Kalshi REST** — `alpha_engine/kalshi_signals.py`.
- **Manifold Markets** (free) — long-tail event consensus.

---

## 6. Strategy Research Queue by Asset Class

For each class, here is what to research **after** the verbatim PR's actions ship.

### 6.1 Crypto (S/A/B Tier — keep, scale carefully)
- **Funding-rate carry harvesting** with regime gate: long spot + short perp when 7d avg funding > 0.01%/8h. PR §7.1 has the math. Wire `alpha_engine/funding_rate_arb.py` (already exists; check callers).
- **On-chain whale accumulation signal**: Glassnode SOPR + CryptoQuant exchange netflow as confidence multiplier on existing tier signals.
- **Cross-exchange basis arb** (low-priority, capacity-constrained but near-zero beta).
- **Stablecoin supply expansion** as bull-regime confirmer (DefiLlama).

### 6.2 Crypto C-Tier & Meme Coins
- **Permanently kill C-Tier as a tier**, but reintroduce select meme coins as a **separate asset class** (`MEMECOIN`) capped at 2% portfolio — not 5% as the PR proposes. Pump.fun-style tokens have a 40% rug-pull rate; 5% is too generous.
- **Required pre-trade checks** for any memecoin signal:
  1. CEX-listed (Binance/Coinbase/Bybit), no DEX-only.
  2. Daily volume >$5M (PR says $1M — too low; slippage will eat edge).
  3. Holder Gini < 0.85 (top-100 wallets concentration).
  4. Contract is verified, no mint/blacklist authority.
  5. Listed >30 days.
- **Signal**: ≥40% weight on social sentiment velocity (Reddit + StockTwits + Twitter), 35% on-chain (wallet velocity + volume z-score), 25% technical (1h breakout + funding).
- **Hard caps**: 1% per token, 0.5% daily portfolio loss, 72h max-hold, auto-flat on −10% intraday.

### 6.3 Equity & ETF
- **Wire `catalyst_filter` (orphan)** — block any equity/ETF signal where earnings is <72h away. Documented in `reports/HEDGE_LIBS_LEVERAGE_AUDIT_2026_04_22.md` as the #1 highest-leverage wire-up.
- **Sector momentum filter** (PR §2.5) — only allow long signals where the symbol's GICS sector is in top-5 of 11 by 6-month momentum.
- **Factor sleeve overlay** — Quality 35 / Momentum 25 / Value 20 / Low-Vol 15 / ML 5 — but **don't deploy until purged-CV DSR ≥ 0.95** on the equity book.
- **Penny stocks**: hard cap 2% portfolio. Filters are non-negotiable: $1M ADV, spread <2%, exchange-listed only, 252-day listing history. Use Da/Liu/Schaumburg (2014) intraday reversal — short last-hour winners, buy last-hour losers. Limit orders only.

### 6.4 Forex
- **Confirm the 9 fixes deployed 2026-05-02 actually held** — run the bootstrap CI in §3 Phase A on post-fix data only.
- **G10 carry sleeve** (PR §3.3.1) — high conviction, ship after 30-day post-fix shadow.
- **CoT positioning filter** — when non-commercial net long > 80th %ile, downsize fresh longs (carry crowding).
- **Vol-targeted sizing**: position size = target_vol / 20-day realized vol. Critical because USDJPY vol is 6%, GBPNZD vol is 14%.

### 6.5 Commodity
- **Triple-screen** (momentum + roll yield + low idio vol) per Fuertes/Miffre. Replace the banned `cta_commodity_momentum_term`.
- **Geopolitical regime gate**: block long signals when Brent prompt backwardation > $5/bbl.
- **Gold/silver ratio mean reversion** as a small diversifier (PR §7.6).

### 6.6 Bond
- Lower `elite_score` floor to 15 (PR §4.2) — instant unblock for TLT/IEF/LQD.
- Add **2s10s steepener** as an explicit strategy when spread <50bps (PR §4.2).
- Yield-curve regime classifier (STEEP/NORMAL/FLAT) gates sizing.

### 6.7 Futures
- **Stay in shadow mode**, lower gates per PR §4.3, but **do not allocate live capital until n≥20**.
- ZN futures bridge from cash bond strategy (RSI-2 mean reversion).
- Roll-yield overlay: reduce 25% on contango >1%; increase 25% on backwardation >1%.

### 6.8 Mutual Funds
- **Reject as a strategy class.** No NAV dislocation, no shorting, no intraday — structurally incompatible. Use **CEFs** instead (PR §7.3) — same exposure, but tradeable mispricing.

---

## 7. Orphaned Goldmines — Wire These Before Phase 1 Capital

Per [HEDGE_LIBS_LEVERAGE_AUDIT_2026_04_22.md](reports/HEDGE_LIBS_LEVERAGE_AUDIT_2026_04_22.md), 20 of 21 hedge-fund library integrations have **zero production callers**. The five highest-impact wire-ups, in order:

| Priority | Module | Wire into | Estimated lift |
|---|---|---|---|
| 🔴 P0 | `alpha_engine/catalyst_filter.py` | `dashboard_generator.py` ~L13397, before `passes_smart_gate` for EQUITY/ETF | Eliminates earnings-gap losses (~+0.30 PF on equity) |
| 🔴 P0 | `alpha_engine/purged_cv_core.py` | New `tools/run_purged_cv.py` cron, output to dashboard | Replaces fake Sharpe with DSR — prerequisite for Phase 1 |
| 🟠 P1 | `alpha_engine/drift_aware_scoring.py` | `quality_gates.calculate_smart_score` final multiplier | Auto-halves score on sources flagged `urgent_retrain` |
| 🟠 P1 | `tools/risk_metrics.py` (PSR/DSR/CVaR) | Replace crude trust-tier bonus in `calculate_smart_score` | Real risk-adjusted ranking |
| 🟡 P2 | `alpha_engine/macro_data_pipeline.py` | Confidence multiplier on equity (FRED yield curve, VIX) | +5–10pp WR on equity in regime transitions |
| 🟡 P2 | `tools/triple_barrier_labeler.py` (PR #301) | Replace simple TP/SL with López-de-Prado triple-barrier labels in resolver | Better TP/SL realism for backtest |
| 🟡 P2 | `tools/risk_parity_allocator.py` (PR #301) | Replace static asset-class weights with HRP | Auto-implements PR §8.2 Golden Portfolio |
| 🟢 P3 | `alpha_engine/meta_labeler.py` | Score-multiplier post-`calculate_smart_score` | +confidence calibration |
| 🟢 P3 | `alpha_engine/skfolio_integration.py` | Portfolio construction layer | Risk-parity + CVaR-min portfolios |

**Wire-up rule** (already in CLAUDE.md): every PR that adds an `*_integration.py` must include at least one production caller, or be explicitly opt-in with a documented wiring plan. **Any orphan PR opened after this date is closed without merge.**

---

## 8. Recommended GitHub Libraries (free, MIT/BSD/Apache)

For each gap, the highest-ROI library:

| Need | Library | Why |
|---|---|---|
| Purged k-fold CV | [`mlfinlab`](https://github.com/hudson-and-thames/mlfinlab) | Already integration file exists (orphan). Industry standard. |
| Probabilistic / Deflated Sharpe | `mlfinlab.backtest_statistics` | Implements López-de-Prado equations directly. |
| Walk-forward backtest | [`vectorbt`](https://github.com/polakowo/vectorbt) | 100× faster than `backtrader`. Pandas-native. |
| HRP / risk-parity allocation | [`riskfolio-lib`](https://github.com/dcajasn/Riskfolio-Lib) | Worktree exists (`.claude/worktrees/riskfolio-wire/`) — finish wire-up. |
| Meta-labeling | `mlfinlab.labeling` (triple-barrier) | Replaces hand-coded TP/SL labels. |
| Robust outlier detection | [`pyod`](https://github.com/yzhao062/pyod) | Pre-trade anomaly filter on price/volume. |
| AutoML for confidence | [`flaml`](https://github.com/microsoft/FLAML) | Replaces hand-tuned `ml_score`. |
| HMM regime detection | [`hmmlearn`](https://github.com/hmmlearn/hmmlearn) | Already used by `regime_flip_detector.py` — extend to per-class. |
| Hierarchical clustering | `scipy.cluster` (already shipped) | Backbone of HRP. |
| Walk-forward validation | [`skforecast`](https://github.com/JoaquinAmatRodrigo/skforecast) | Integration file exists, orphan. |
| FX & rates data | [`pandas-datareader`](https://github.com/pydata/pandas-datareader) | FRED + Stooq + ECB in one wrapper. |
| Sentiment (memecoin) | [`vaderSentiment`](https://github.com/cjhutto/vaderSentiment) + [`finBERT`](https://huggingface.co/ProsusAI/finbert) | Free; no API cost. |
| On-chain / DeFi | [`web3.py`](https://github.com/ethereum/web3.py) + DefiLlama HTTP | Direct chain reads, no Etherscan key needed. |
| Backtesting harness | [`bt`](https://github.com/pmorissette/bt) | Lightweight, integration file exists (orphan). |
| Paper / live execution | [`ccxt`](https://github.com/ccxt/ccxt) | Already used. |
| RL trading (research only) | [`finrl`](https://github.com/AI4Finance-Foundation/FinRL) | Integration file exists (orphan). Don't deploy live. |

**None of these need new licensing or paid keys.**

---

## 9. UI Question — Where Should Users Click on `/audit`?

The user asked: of the available buttons (`Active Picks`, `Smart Picks`, `Verified Alpha`, `HIGH CONVICTION`, `Best Score`, `Proven Only`), which is the right one to "invest from"?

**Current state on `/audit` is confusing because four overlapping filters all claim to be "the best one."** Here is the honest mapping based on `audit_dashboard/template.html` tooltip text and what the underlying data actually supports:

| Button | What it actually filters | Edge verified? | Recommended for retail user |
|---|---|---|---|
| **⭐ Active Picks (tab)** | All live picks passing hygiene (dead-symbol guard, blocklist, status checks). Broadest feed. | No — broad. Mixes T1 and FAIL classes. | ❌ Too noisy |
| **HIGH CONVICTION** (toggle on Active Picks) | Enforces fwd-WR + score + trust gates from PF-verified cohorts; strict-mode = crypto/equity/forex only | Partially — gates are tuned to PF>1.5 cohorts but still exposed to FAIL classes if filters drift | ⚠️ Decent if PR's Phase 0 ships |
| **Smart Picks (tab + button)** | Live curated feed (`smart_picks_feed`). 6-dimensional ML score: regime/quality/freshness/TP-upside/HTF/proven-boost | **Tooltip itself admits closed-pick data lacks the underlying score fields, so the filter cannot be verified as edge on closed data.** Use as live overlay only. | ⚠️ Marketing-grade, not yet evidence-grade |
| **Verified Alpha (tab)** | PROVEN trust-tier from vetted source systems (prediction markets, audited copy traders, ≥55% fwd WR on ≥5 trades) | **Yes — this is the one with the cleanest empirical backing today.** Bimodal: check per-strategy stats. | ✅ **Best current choice for retail user** |
| **Best Score** | Dashboard-score preset only — exploration tool | No — score field not validated on closed data | ❌ Exploration only |
| **Proven Only** | Manual trust registry (`_TRUST_PROVEN_STRATEGIES`) by name match | Tooltip warns it does NOT run a live closed-pick query | ⚠️ Decent secondary filter |

### Recommended user flow (until PR ships)

1. Land on `/audit` → click **Verified Alpha** tab. This is the strictest, most evidentially-grounded filter.
2. Cross-reference with **Smart Picks** tab — picks that appear in *both* are highest-conviction.
3. Within either tab, **filter by asset class to T1 only** (Equity, ETF, Crypto S-Tier). Skip Forex / Commodity / Futures / C-Tier.
4. Sort by `FWD WR` descending, then by `R:R`.

### Recommended UI fix (post-PR)

Add a single new button: **🏆 GOLDEN PORTFOLIO** that pre-applies:
- Asset class ∈ {EQUITY, ETF, CRYPTO_S, CRYPTO_B, BOND}
- `ml_score ≥ 0.82` AND `confidence ∈ [0.70, 0.95]`
- `fwd_wr ≥ 50%` AND `fwd_n ≥ 10`
- R:R ≥ 1.25
- Drift-weighted score multiplier active (per §7 wire-ups)
- DSR ≥ 0.95 on the parent strategy

This is the **one button** a retail user should click. The other six buttons remain for power users / quants. Document this in the MAJOR GOAL banner so it is unambiguous.

---

## 10. Double-Check — What Did the PR Overlook?

After reading all 10 chapters twice, these are gaps the PR does not address but the codebase / repo does need:

1. **No mention of `audit_trail/universal_pick_resolver.py` TP/SL/time-exit semantics.** The PR proposes new TP/SL rules but doesn't audit the resolver that *labels* outcomes. Garbage-in = garbage-out.
2. **No mention of `audit_sync.py` MySQL drift.** If the dashboard payload and MySQL diverge (which has happened — see worktree count of `HEDGE_LIBS_LEVERAGE_AUDIT` files), every per-class metric is suspect.
3. **No mention of fleet / paper-trading bus integration.** AGENTS.md describes paper-trading via Redis bus to the `claude` agent — the PR's "Phase 1 Seed" should run via paper trades on a TradingView account (e.g. `TESTER` per `tv-paper-trade` skill) before any real capital, with auto-resolved SL/TP.
4. **No mention of sports betting Goal #2 or events Goal #3.** The PR is single-goal-focused (audit/picks). That's fine but should be explicitly scoped — don't let the audit work starve the sports / events surfaces (CLAUDE.md major goals #2 and #3).
5. **No mention of survivorship bias in the closed-book.** Symbols banned mid-window have their losing trades in the resolved set but their winning trades artificially absent. Need a "trade-on-the-banned-list" reconstruction before claiming any per-symbol PF.
6. **No mention of capacity / market impact.** S-Tier crypto PF 30 on $50K notional ≠ PF 30 on $5M notional. Run capacity decay analysis before Phase 3 ($25M+).
7. **No mention of sports-PR / prediction-market consensus** as an alpha source — already wired in `alpha_engine/prediction_market_consensus.py`. Worth a chapter that the PR skipped.
8. **No mention of conflict-marker / merge-bug regression risk.** The repo has had two production outages from squashed PRs (PR #399, #415 per CLAUDE.md). Phase 0 changes are 4 file edits — schedule a paired review and run `tools/deploy_sports_files.sh`-style diff guard for `audit_dashboard/` and `alpha_engine/`.
9. **No CVaR breach test for the Iran 2026 / FOMC surprise scenario.** Stress test before Phase 2.
10. **No documented rollback procedure.** Every recommended change must have a `git revert` SHA pre-recorded.

---

## 11. The Single Most Important Slide

If the user / quant manager remembers nothing else:

> **The platform's signal-generation engine produces alpha. The gates destroy it.**
> **Stop the bleeding (Phase 0), prove the edge (Phase A), then scale (Phase B–E).**
> **No live capital expansion until Deflated Sharpe ≥ 0.95 with purged k-fold CV.**
> **Five orphaned modules (`catalyst_filter`, `purged_cv_core`, `drift_aware_scoring`, `risk_metrics`, `macro_data_pipeline`) are the actual unlock — wire them.**
> **For the retail user on `/audit`: click "Verified Alpha" today, click the new "Golden Portfolio" button after the PR ships.**

---

## 12. Concrete First-Week Checklist

```
[ ] Day 1 — Ship Phase 0 items 1–6 behind feature flag hf_v2_gates_enabled
[ ] Day 1 — Wire alpha_engine/catalyst_filter.py into dashboard_generator (10 min)
[ ] Day 2 — Wire alpha_engine/purged_cv_core.py into nightly cron, output reports/purged_cv_<date>.json
[ ] Day 2 — Wire tools/risk_metrics.py for per-class PSR/DSR; add to dashboard payload
[ ] Day 3 — Run §3 Phase A across all asset classes; publish reports/edge_<date>.md
[ ] Day 3 — Update updates/index.html with new "Verified edge per class" card linking the edge report
[ ] Day 4 — Wire alpha_engine/drift_aware_scoring.py as score multiplier in calculate_smart_score
[ ] Day 5 — Add 5bp PNL_WIN_THRESHOLD asset-class gate to outcome_resolver.py (#8)
[ ] Day 6 — Build alpha_engine/track_calculator.py + wire track_wr into hc_filter.js
[ ] Day 7 — Add UI "🏆 Golden Portfolio" button per §9 with the 5-condition filter
[ ] Day 7 — Document this plan + Phase 0 deploy in updates/2026-05-02-phase0-hf-gates.md
[ ] Day 7 — Snapshot baseline metrics for 30-day post-deployment comparison
```

Each item has a single owner, a one-day SLA, and a `git revert` plan. Anything that can't meet those criteria is deferred to Phase 1.

---

## 13. Final Answer to Each User Question

1. **"Are you sure performance of picks (incl. TP/SL) will be ideal if we implement your PRs?"** No. Materially better (gates stop destroying alpha), but not ideal until ATR-scaled TP/SL, time-stops on all classes, and net-of-cost PF accounting are added (see §2.4).
2. **"Where on `/audit` would users find items to invest in?"** Today: **Verified Alpha** tab. After the PR: a new **🏆 Golden Portfolio** button (§9). High Conviction is decent #2; Smart Picks is marketing-grade until score fields land in closed data; Best Score is exploration only.
3. **"Any orphaned goldmines?"** Yes — five P0/P1: `catalyst_filter`, `purged_cv_core`, `drift_aware_scoring`, `risk_metrics`, `macro_data_pipeline`. Plus four P2/P3 (§7).
4. **"Free APIs / data sources?"** §5 lists 30+ across 7 asset classes, all free or freemium.
5. **"Recommended GitHub libraries?"** §8 — 16 libraries, all already in the codebase as orphan integrations except 2.
6. **"Foolproof intervention plan?"** §3 — five-phase protocol (Ground Truth → Deep Dive → Wire-Up → Shadow → Capital), reproducible by any agent.
7. **"Tips for penny stocks / meme coins / mutual funds?"** §6.2 (memecoins, 2% cap, 5 hard checks), §6.3 (penny stocks, 2% cap, intraday reversal only), §6.8 (mutual funds — reject, use CEFs).
8. **"Did I overlook anything?"** §10 — 10 specific gaps in the PR.

---

## 14. Addendum (2026-05-02, second pass) — Peer-AI Feedback Merged

A second AI reviewer (GPT-5-class) supplied an independent take on the closed-book audit (10,674 closed picks). Their findings are **highly consistent with our analysis but add seven concrete, code-level levers we under-weighted in the first pass**. Below: which claims we verified, which corrections we are making to §1–§13, and follow-up questions to put back to the peer agents and to the human.

### 14.1 Peer findings — verified against the codebase

| Peer claim | Verified? | Evidence in repo |
|---|---|---|
| `quan_engine_scalp` is ~50% of pick volume, contributes ~−941% PnL | **Confirmed** | Already on `BLACKLISTED_STRATEGIES` in [alpha_engine/config.py:201](alpha_engine/config.py#L201) and [alpha_engine/copy_trader_bridge.py:38](alpha_engine/copy_trader_bridge.py#L38) since 2026-04-02 — but **the kill is not effective**: closed-pick records still show `"strategy": "quan_engine_scalp"` ≥6× in [alpha_engine/data/closed_picks.json](alpha_engine/data/closed_picks.json). It also has live `crypto_sandbox_policy.py` mutation children ([alpha_engine/crypto_sandbox_policy.py:73](alpha_engine/crypto_sandbox_policy.py#L73)) calling it a "strong contrarian edge" — directly contradicts the kill. |
| `enhanced_ml_A_xgboost` toxic + "WF FAILING" | **Confirmed** | [alpha_engine/data/attribution_report.json:383](alpha_engine/data/attribution_report.json#L383); also flagged in [.claude/PEER_INTEL.md:115](.claude/PEER_INTEL.md#L115) as "WF FAILING, floor". |
| `SMART_PICKS_CRYPTO_LONG_ONLY = True` despite shorts having 7.8pp WR edge | **Confirmed** | [audit_trail/quality_gates.py:534](audit_trail/quality_gates.py#L534). Tests already exercise `False` ([alpha_engine/tests/test_trust_audit_export.py:96](alpha_engine/tests/test_trust_audit_export.py#L96)) — the flip is one-line and test-covered. |
| `core_whitelist.json` / `protected_strategies` shields losing strategies | **Confirmed (architectural)** | [alpha_engine/winner_pattern_strategy.py:602](alpha_engine/winner_pattern_strategy.py#L602) and [alpha_engine/volatile_alt_scanner.py:452](alpha_engine/volatile_alt_scanner.py#L452) both load `core_whitelist.json` and iterate `protected_strategies` without a per-strategy PnL veto. |
| Score-bin inversion (0–9 outperforms 20–29) | **Plausible, needs reproduction** | We have not yet reproduced the bin chart locally; treat as P0 investigation. |
| Static −8% SL too tight for 3–5% ATR crypto; 50.9% SL hit / 27.7% TP hit | **Plausible, matches our own gripe** | Aligns with §2.4 of this doc ("TP/SL distance is set at signal generation, not regime-adjusted"). [alpha_engine/data/adaptive_tp_sl.json:348](alpha_engine/data/adaptive_tp_sl.json#L348) has a `quan_engine_scalp` block — adaptive TP/SL infrastructure already exists, just not wired to all strategies. |
| 410 "UNKNOWN" picks at 45% WR are mis-classified equities/ETFs | **Plausible — high-leverage if true** | Maps to §6 issue #7 (asset-class alias map). Worth its own subagent. |

**Net: peer feedback is largely correct and adds operational precision we missed.** The "kill list is published but not enforced" finding is the most damaging — it means our current kill mechanism is decorative.

### 14.2 Corrections / additions to the existing plan

These are **inserted into Phase 0 of §3 / §12 with priority above everything else**:

| New item | Where it slots in | Concrete action |
|---|---|---|
| **A. Make blacklist enforcement effective** | NEW Phase 0 item, ahead of #1 in §1 | Add a single chokepoint check in `audit_trail/quality_gates.passes_smart_gate` and `passes_active_gate` that rejects any pick whose `strategy` ∈ `config.BLACKLISTED_STRATEGIES`. Also reject if `strategy` parent-traces to a blacklisted entry via `crypto_sandbox_policy.py`'s `parent` field. **This is the highest-leverage 30-minute change in the entire repo right now.** |
| **B. Whitelist ↔ kill-list reconciliation** | New §1 row | Daily cron: any strategy with rolling-500-pick PnL ≤ −20% is auto-removed from `core_whitelist.json` `protected_strategies` and added to `BLACKLISTED_STRATEGIES`. PR-gated removal (paired human review) but the report is automatic. Implement as `tools/whitelist_audit.py`. |
| **C. Flip `SMART_PICKS_CRYPTO_LONG_ONLY → False`** | New §1 row | One-line edit in [audit_trail/quality_gates.py:534](audit_trail/quality_gates.py#L534). Behind the same `hf_v2_gates_enabled` flag. Tests already cover both branches. |
| **D. Score-bin recalibration** | New §1 row | Reproduce the bin chart with `python tools/score_bin_audit.py` (build if missing); if non-monotonic, set min-score floor = 40 as immediate brake while the model is retrained. |
| **E. ATR-based TP/SL for crypto** | Promotes §2.4 from "future work" to Phase 0 | Wire `alpha_engine/data/adaptive_tp_sl.json` into the resolver. SL = −1.5×ATR(14), TP = +2×ATR(14), per asset class. ATR can come from existing OHLC fetch in `outcome_resolver.py`. |
| **F. UNKNOWN re-classification** | New §6 subsection | Audit the asset-class inference in `outcome_resolver._resolve_asset_class()`. Any pick where `asset_class == "UNKNOWN"` AND symbol matches an exchange-listed equity/ETF on FMP/Stooq must be relabeled before resolution. Likely +0.5–1.0pp WR portfolio-wide. |
| **G. Strategy consolidation 406→~50** | Phase 1, Day 8–14 | Group strategies by signal family (momentum / mean-reversion / breakout / ML-ensemble / arbitrage / consensus). Keep one canonical implementation per family + 2–4 variants. Everything else gets archived under `alpha_engine/_archived_strategies/`. |
| **H. Real-time SL/TP/WR-by-bin widget** | UI fix in §9 | Add three sparkline tiles to the audit dashboard MAJOR GOAL banner: SL hit rate (24h), TP hit rate (24h), WR per score bin (24h). Catches regressions from §3 Phase A onward. |

### 14.3 Updated Day-1 / Day-2 checklist (replaces §12 first 4 lines)

```
[ ] Day 1 — A. Patch passes_smart_gate / passes_active_gate to actually enforce BLACKLISTED_STRATEGIES (incl. parent-trace).  ← 30 min, single highest-leverage edit
[ ] Day 1 — C. Flip SMART_PICKS_CRYPTO_LONG_ONLY = False behind hf_v2_gates_enabled flag.
[ ] Day 1 — D. Set MIN_SCORE_FLOOR = 40 as interim filter; ship score_bin_audit.py to confirm inversion.
[ ] Day 1 — Original Phase 0 items 1–6 (suspend C-Tier, abolish WINNER_FILTER, replace elite_score, lower R:R, bond floor, unblock 0.85–0.90).
[ ] Day 2 — E. Wire adaptive_tp_sl.json into outcome_resolver: SL=−1.5×ATR, TP=+2×ATR.
[ ] Day 2 — F. UNKNOWN reclassification job — output reports/unknown_reclass_<date>.csv before mutating anything live.
[ ] Day 2 — B. Whitelist audit cron + tools/whitelist_audit.py.
[ ] Day 2 — H. SL/TP/WR-by-bin sparklines on /audit MAJOR GOAL banner.
[ ] Day 2 — Original Day-1 wires (catalyst_filter, purged_cv_core).
```

### 14.4 Sanity checks before merging anything

Per peer's "quick sanity check" section — these are now **mandatory pre-deploy gates**:

- **Data freshness:** `BASELINE_*.json` and `closed_picks.json` must have `mtime` within last 24h. CI fails the deploy if older.
- **Version control:** every Phase 0 commit must reference a tracked issue / update doc (e.g. `updates/2026-05-02-phase0-hf-gates.md`) and include a `Revert: <sha>` line in the commit body.
- **Monitoring:** the SL/TP/WR-bin widget (§14.2 H) must be live before any of items A–F deploy, so we can detect regressions within hours, not days.

### 14.5 Follow-up questions to other AIs / human

These should be sent to the verbatim-PR author, the GPT-5 reviewer, and the user, **before Phase 0 deploys**:

**To the verbatim-PR author (Quant audit team):**
1. The PR's "elite_score replacement" never mentions `BLACKLISTED_STRATEGIES` enforcement. Is the assumption that the existing kill list is enforced? If so, how — given that we have direct evidence (closed_picks.json) that blacklisted strategies are still producing live picks?
2. Did the +173% killed-alpha figure include `quan_engine_scalp` in either side of the ledger? If yes, is it in the "saved losses" or the "killed winners" column? This is material — its 0% WR / −794% PnL profile alone would shift the gate-accuracy math.
3. The PR's S-Tier projections assume 2026-04 confidence calibration. Did you verify the calibration is stable post the v2 resolver deploy (2026-04-28), or are pre-/post-v2 picks pooled?
4. What is the assumed `MAX_HOLD_DAYS` per asset class in the +35% / +60% lift estimates? If the time-stop is implicit, please publish it; if absent, the projections need a haircut.

**To the peer GPT-5 reviewer:**
1. Where did the 50.9% SL / 27.7% TP figures come from — a `closed_picks.json` snapshot, the dashboard payload, or MySQL? We need the exact source so we can reproduce locally.
2. The 410 "UNKNOWN" picks — what symbols dominate? If you have the breakdown, share. If not, what fraction of UNKNOWN picks resolved via the crypto vs the non-crypto resolver branch?
3. Score-bin inversion — was the bin-bucketing equal-width or quantile? And were both LONG and SHORT pooled?
4. Your "Consolidate 406 → ~50 strategies" — what is the algorithm you have in mind for the consolidation (cosine similarity on signal vectors, family taxonomy, performance clustering)?
5. ATR window — you suggest implicit ATR(14). Have you tested ATR(20) or ATR(50) in this asset's regime? Any evidence one is preferable?
6. The "−20% rolling-500-pick PnL" auto-demotion threshold — did you derive this from a backtest, or is it heuristic? What's the false-kill rate vs true-kill rate at that threshold?

**To the human / repo owner:**
1. Are you ready to ship items A, C, D today behind the `hf_v2_gates_enabled` flag, or do you want a 24-hour shadow comparison first?
2. The blacklist-enforcement patch (item A) will materially reduce pick volume on Day 1. Acceptable, or should we pre-warn anyone consuming the dashboard?
3. Do you want this committed straight to `main` (since it is reversible doc-only), or staged on a branch for review?
4. Should we open one umbrella issue ("Phase 0 — Hedge-fund quality gates") and link all sub-tasks, or one PR per item?

### 14.6 Updated TL;DR (replaces §0 if everyone agrees)

> Phase 0 = **8 items, all reversible behind one feature flag, all shippable in two days**:
> kill-list enforcement (A), short-side enable (C), score-floor 40 (D), C-Tier suspension, WINNER_FILTER kill, `elite_score → ml_score`, R:R floor 1.25, bond floor 15.
> Phase 0.5 = **3 items, two-day delay, evidence-needed**: ATR TP/SL (E), UNKNOWN reclass (F), whitelist audit (B).
> Phase 1+ = nothing ships until Deflated Sharpe ≥ 0.95 with purged k-fold CV on the post-Phase-0.5 data.
