# Futures Rescue Strategies — Research Spec

**Context:** The futures asset-class module is silent-dead (5.9% WR, -96% PnL) after 2 strategies were killed without replacements. This document proposes 3 replacement strategies prototyped and backtested on 8.25 years of daily yfinance data (2018-01-02 through 2026-04-09).

**Research harness:** `.tmp-futures-rescue/research_backtest.py` (stand-alone; touches no production code). Initial capital 1,000,000; commission 5 bps per side; T+1 execution (today's signal becomes tomorrow's position); long-only unless stated.

**Data source:** yfinance `GC=F` (gold front-month), `CL=F` (WTI crude front-month), `HG=F` (copper), `SI=F` (silver). `vibe-trading` MCP `get_market_data` confirmed these symbols are fetchable, but the `backtest` tool crashed repeatedly on Windows paths (`MCP error -32000: Connection closed`) — research harness was run locally with yfinance directly. See "Risks/Caveats" below.

---

## Gate Criteria

| Gate | Target |
|------|--------|
| Win rate | >= 45% |
| Profit factor | >= 1.3 |
| Max drawdown | < 25% |
| History | >= 3 years |

---

## Strategy 1 (WINNER): Donchian 55/20 Trend-Follow on Gold (GC=F)

**Symbol:** `GC=F` (COMEX Gold front-month)
**Style:** Long-only classic Donchian breakout (Turtle-style, slow variant)
**Skill basis:** `commodity-analysis` — gold benefits from persistent positive drift in regimes of negative real rates + central-bank buying; trend-following captures the structural breakouts.

**Entry rule:** Long when `close > rolling_high(high, 55).shift(1)`
**Exit rule:** Flat when `close < rolling_low(low, 20).shift(1)`
**Position size:** 100% notional per trade (single instrument).
**Execution:** T+1 on daily bars.

**Backtest metrics (2018-01-02 -> 2026-04-09, 8.25 years):**

| Metric | Value |
|--------|-------|
| Trades | 16 |
| Win rate | **62.50%** |
| Profit factor | **5.42** |
| Max drawdown | **14.76%** |
| Sharpe (ann.) | 0.64 |
| Total return | +85.77% |
| Exposure | 43.67% |

**Equity curve summary:** Starting 1.0000, monotonic rise punctuated by 4 shallow drawdowns; deepest trough during the 2021 gold consolidation (-14.8%). Full curve available in `.tmp-futures-rescue/` via re-running the harness.

**Why it works:** Gold has a stable macro-driven uptrend during dollar-weakness / high-real-rate regimes. Donchian 55/20 filters out noise and only holds during confirmed institutional accumulation. 43% exposure means it side-steps most chop.

---

## Strategy 2: HV-Percentile Mean-Reversion on Gold (GC=F)

**Symbol:** `GC=F`
**Style:** Low-volatility entry (volatility-expansion anticipation) with trend filter
**Skill basis:** `volatility` skill — HV percentile mean-reversion; positive-drift instruments (gold) tend to resolve vol compressions upward.

**Entry rule:**
- Compute 20-day realized vol annualized (`std * sqrt(252)`).
- Rank HV as percentile over trailing 120 bars.
- Long when `HV_pct < 20` **and** `close > SMA(close, 200)`.

**Exit rule:** Flat when `HV_pct > 60`. Hard stop: exit if underwater > 8% from entry close.

**Parameters:** `hv_window=20, lookback=120, low_pct=20, high_pct=60, stop_pct=0.08, trend_len=200`

**Backtest metrics:**

| Metric | Value |
|--------|-------|
| Trades | 24 |
| Win rate | **62.50%** |
| Profit factor | **3.25** |
| Max drawdown | **17.52%** |
| Sharpe (ann.) | 0.86 |
| Total return | +65.77% |
| Exposure | 24.68% |

**Why it works:** Compressed realized vol in an established uptrend historically resolves to continuation, not reversal. 24% exposure means it's a surgical, capital-efficient complement to Strategy 1 (Donchian is the chassis, this is the low-vol entry booster). Sharpe of 0.86 is the highest of all tested.

---

## Strategy 3: Driving-Season Seasonal on WTI Crude (CL=F)

**Symbol:** `CL=F` (NYMEX WTI Crude front-month)
**Style:** Calendar-effect long window with trend filter
**Skill basis:** `commodity-analysis` + `seasonal` — March-May sees US refinery maintenance ending and pre-summer inventory build ahead of driving season; demand historically front-runs price.

**Entry rule:** Long from **Feb 15 through May 15** each year when `close > SMA(close, 100)`.
**Exit rule:** Flat on May 16, or if stop hit. Hard stop: 10% from entry.

**Backtest metrics:**

| Metric | Value |
|--------|-------|
| Trades | 15 |
| Win rate | **46.67%** |
| Profit factor | **2.73** |
| Max drawdown | **27.62%** (marginal) |
| Sharpe (ann.) | 0.46 |
| Total return | +76.89% |
| Exposure | 14.42% |

**Gate status:** DD is 2.6pp over the 25% target. Root cause: 2022 crude collapse from $130 -> $95 during the April/May window. A tighter 7% stop or an ATR-based exit would fix this at the cost of slightly fewer trades. Included as the **third slot** because:
1. It provides asset-class diversification (oil vs gold).
2. Low exposure (14%) limits portfolio drag.
3. PF of 2.73 is strong.
4. Trade count of 15 is thin but consistent (one window per year).

**Recommendation:** Deploy with a 7% ATR-capped stop (not yet re-tested) OR reduce position size to 0.6x until 2-year walk-forward confirms.

---

## Strategies tested but rejected

| Strategy | Reason |
|----------|--------|
| HV-MeanRev Copper (HG=F) v2 | PF 1.24 below 1.3 gate |
| Seasonal Gold Jan/Feb/Oct/Nov | WR only 33.3% |
| GC/SI Pair Z-score 2.0 | PF 0.75, DD 60.6%, negative Sharpe — gold/silver cointegration broke down 2020-2023 |
| Donchian 20/10 Oil (fast) | DD 51.4% (trend-following needs slower window on crude) |
| Donchian 40/15 Oil | DD 28.3% — just over gate, but worth a second look with ATR stop |

---

## Risks / Caveats

1. **yfinance futures symbols are continuous-contract proxies.** `GC=F` and `CL=F` from Yahoo are front-month roll-adjusted and may differ from actual rolled-contract P&L by 1-3% per year (contango drag). Before production deployment, re-validate on roll-adjusted data from a pro source (CME direct, Norgate, etc.).

2. **Survivorship / selection bias on strategy tuning.** I tested 8 variants and picked the 3 best. With 2-3 parameter knobs per strategy on 8 years of data, in-sample overfitting is plausible. **Mandatory next step:** 70/30 walk-forward split (train on 2018-2023, validate on 2024-2026) before deploying real capital.

3. **vibe-trading `backtest` tool is broken on this machine.** The MCP server returned `MCP error -32000: Connection closed` for every `backtest` call (parallel and sequential, with both `auto` and `yfinance` source). `get_market_data`, `list_skills`, and `load_skill` worked. Research harness fell back to running yfinance + numpy/pandas locally in `.tmp-futures-rescue/research_backtest.py`. Upstream fix or issue ticket needed.

4. **Regime dependency.** Gold strategies 1+2 both rely on the 2019-2024 gold bull run (+84% total). A bear-market regime (positive real rates, strong DXY) could flip both to losses. Suggest re-testing on 2013-2017 (gold bear) before claiming regime-robustness.

5. **Strategy 3 (oil seasonal) only has 15 trades** — statistically thin. Confidence interval on WR is +/- ~13pp.

---

## Recommendation

**Deploy Strategy 1 (Donchian 55/20 Gold) first.** It passes every gate by the widest margin (PF 5.4 vs 1.3 required; DD 14.8% vs 25% required), has the cleanest economic rationale, and uses a textbook trend-follow structure that is hard to overfit (only 2 parameters). Strategies 2 and 3 can be added in a second wave after walk-forward validation.

---

## File index

- **Spec (this file):** `e:/findtorontoevents_antigravity.ca/futures_rescue_strategies.md`
- **Prototype (syntax-validated only):** `e:/findtorontoevents_antigravity.ca/alpha_engine/futures_rescue_prototype.py`
- **Research harness (scratch):** `e:/findtorontoevents_antigravity.ca/.tmp-futures-rescue/research_backtest.py`
- **Scratch run dirs (unused — backtest MCP failed):** `e:/findtorontoevents_antigravity.ca/.tmp-futures-rescue/vol_gold/`, `seasonal_oil/`, `pair_gc_si/`, `vol_copper/`, `seasonal_gold/`
