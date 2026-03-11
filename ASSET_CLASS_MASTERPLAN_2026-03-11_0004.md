# Asset Class Master Plan – 2026‑03‑11 00:04 EST

## Objective
Create a reproducible, data‑driven system that generates and tracks trade picks across multiple asset classes (stocks, futures, ETFs, penny stocks, crypto, meme‑coins, forex, mutual funds, sports‑betting). Leverage existing “DNA evolution strategies”, back‑testing frameworks, and dashboards to identify high‑certaintyability opportunities with strong Sharpe, low draw‑down, and consistent P&L.

---

## 1. Architecture Overview
| Component | Description | Re‑use from repo |
|-----------|-------------|-----------------|
| **DNA Evolution Engine** | Genetic‑algorithm based optimizer that evolves strategy parameters. | `alpha_engine/mercury_ai_strategies.py`, `alpha_engine/strategy_mutation_engine.md` |
| **Portfolio Generator** | Creates 10‑30 portfolios per asset class, each with a distinct parameter set. | `alpha_engine/portfolio_manager.py` |
| **Back‑test Runner** | Runs historical simulations, records entry/exit timestamps, P&L, draw‑down, Sharpe. | `alpha_engine/survivor_backtest.py`, `alpha_engine/tournament_engine.py` |
| **Metrics Dashboard** | Stores and visualises realized/unrealized P&L %, position size, entry/exit EST, TP/SL. | `audit_pnl.py`, `alpha_engine/track_record.py` |
| **Tournament Engine** | Ranks portfolios per asset class and globally. | `alpha_engine/tournament_engine.py` |
| **Reporting** | Generates markdown/HTML summary of predictability success rates. | `alpha_engine/prove_winners.py` |

---

## 2. Asset‑Class Specific Plan (with concrete examples)
### 2.1 Stock & Futures (ES, NQ, CL, ZN …)
1. Pull existing stock dashboards (`*_Quantitative_Trading_Algorithms.md`).
2. Feed those symbols into the DNA engine with the following strategy families (see `ALL_STRATEGIES.md`):
   - Mean‑reversion (`connors_rsi2`, `kalman_mean_reversion`)
   - Market‑making (`orderbook_strategies`)
   - Statistical arbitrage (`pairs_spread_btceth` – adapted for equities)
   - Order‑flow (`smart_money_fvg`)
   - Trend‑following (`vol_risk_premium`, `dynamic_momentum_scaling`)
3. Generate 15 portfolios, each with a unique parameter genome.
4. Back‑test using `alpha_engine/backtest_new_strategies.py`.
5. Record: entry/exit EST, TP/SL, position size, Unrealized/Realized P&L %, Sharpe, max‑drawdown.

### 2.2 Forex (EURUSD, USDJPY, GBPUSD, AUDUSD …)
1. Use existing forex data (`findforex2/portfolio/`).
2. Apply DNA engine with macro‑driven and high‑frequency pattern families (see `ALL_STRATEGIES.md` – *Alpha Engine — Forex*):
   - `funding_rate_extreme`
   - `connors_rsi2_crypto`
   - `cross_sectional_momentum`
   - `ai_cci_divergence`
3. Create 20 portfolios, back‑test, capture same metrics.

### 2.3 Penny Stocks
1. Load list from `findstocks/portfolio2/penny‑stocks.html`.
2. Run a lightweight version of the DNA engine focusing on volatility breakout & liquidity filters (`baby_strategies` list).
3. Generate 10 portfolios.

### 2.4 Meme Coins & Crypto
1. Existing crypto portfolios are already audited – reuse them as baseline.
2. Add two new DNA‑evolved portfolios targeting low‑risk, high‑probability spikes (see `ALL_STRATEGIES.md` – *KIMI Rise of the Claw – Crypto Acceleration*):
   - `signal_pump_detector`
   - `signal_whale_size_trade`
3. Track volatility; if > 150% daily swing, flag as “high‑risk”.

### 2.5 ETFs & Indices
1. Pull ETF list from internal dashboards.
2. Apply trend‑following & sector‑rotation strategies (`sector_momentum_7d`, `etf_flow_rotation`).
3. Create 12 portfolios.

### 2.6 Mutual Funds (future work)
1. Pull stats from the provided URLs.
2. Run a simplified DNA run focusing on risk‑adjusted return.
3. Create 5 exploratory portfolios.

### 2.7 Sports Betting (future work)
1. Treat each betting market as a binary asset class.
2. Apply the same tournament ranking logic.

---

## 3. Data Capture Schema (CSV/DB)
| Column | Description |
|--------|-------------|
| `asset_class` | e.g., `stock`, `forex`, `crypto` |
| `portfolio_id` | Unique identifier for the DNA‑generated portfolio |
| `symbol` | Ticker or contract code |
| `entry_dt_est` | Entry timestamp (EST) |
| `exit_dt_est` | Exit timestamp (EST) |
| `position_size` | Dollar or contract amount |
| `tp` | Take‑profit level |
| `sl` | Stop‑loss level |
| `unrealized_pnl_pct` | % P&L while position is open |
| `realized_pnl_pct` | % P&L after exit |
| `sharpe` | Annualised Sharpe ratio |
| `max_drawdown_pct` | Maximum draw‑down during trade |
| `status` | `open`, `closed`, `filtered` |

All tables are stored under `alpha_engine/track_record.py` and exported to `audit_report_findtorontoevents.md`.

---

## 4. Tournament & Ranking
1. After back‑testing, feed results into `alpha_engine/tournament_engine.py`.
2. Scoring criteria (weights):
   - Sharpe × 0.4
   - Realized P&L × 0.3
   - Max‑drawdown (inverse) × 0.2
   - Consistency (percentage of winning trades) × 0.1
3. Produce per‑class leaderboard and a global leaderboard.
4. Export markdown summary `ASSET_CLASS_MASTERPLAN_2026-03-11_0004.md` with tables of top‑5 portfolios per class.

---

## 5. Next Steps (Action Items)
- [ ] **Create CSV schema & database tables** – `alpha_engine/track_record.py`.
- [ ] **Implement portfolio generator** for each class – `alpha_engine/portfolio_manager.py`.
- [ ] **Run back‑tests** – schedule via `alpha_engine/survivor_backtest.py`.
- [ ] **Collect metrics** – extend `audit_pnl.py` to output the schema above.
- [ ] **Run tournament** – `alpha_engine/tournament_engine.py`.
- [ ] **Generate final markdown report** – update this file with live results.

---

## 6. Expected Outcome
A continuously updating, transparent system that:
- Generates 10‑30 diversified portfolios per asset class.
- Tracks every trade with entry/exit EST timestamps, TP/SL, position size.
- Provides real‑time Unrealized/Realized P&L %.
- Ranks portfolios by Sharpe, draw‑down, and consistency.
- Identifies the most predictable asset classes (likely stocks, futures, forex) while flagging high‑volatility crypto and meme‑coins.
- Supplies a concise markdown summary for decision‑makers.

---

*Prepared by Kilo Code – 2026‑03‑11 00:04 EST*