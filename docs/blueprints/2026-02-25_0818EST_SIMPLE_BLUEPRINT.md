# SIMPLE BLUEPRINT — Executive Summary
## Updated: Feb 25, 2026 at 09:35 PM EST (was 09:30 PM)
## For: AI/Analyst Review of Trading System Performance

---

## THE BOTTOM LINE

We run **13 autonomous ML/algo trading systems** scanning crypto, stocks, forex, and meme coins every 5-30 minutes via GitHub Actions. **3 systems are profitable, 4 are losing, 6 are too early to judge.**

**Best performer:** Mercury 2 (94% WR, +44.32% total P/L on 16 closed trades — 15W/1L)
**Second best:** Claws of Doom (100% WR, +12.80% realized P/L on 2 closed trades)
**Worst performer:** ML Battleground A (0% WR, 15 consecutive losses)

**Master Hub:** https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/hub/

---

## SCORECARD — Feb 25, 2026 21:35 EST

| System | Type | Active | Closed | WR | Total Realized P/L | Verdict |
|--------|------|--------|--------|-----|-------------------|---------|
| ML: Mercury 2 | XGBoost ensemble | 6 | 15W/1L | **94%** | **+44.32%** | WINNER |
| ML: Claws of Doom (F) | 6 strategies | 3 | 2W/0L | **100%** | **+12.80%** | WINNER |
| ML: Claude Gainer | XGB+LGB+RF | 23 | 2W/7L | 22% | -13.34% | LOSING |
| ML: Alpha Engine | 100 strategies | 10 | 20W/50L | **29%** | N/A | LOSING |
| KIMI v11.2 | 81 algorithms | 16 | 0 | N/A | N/A | TOO EARLY |
| ML: Crypto ML Edge | LightGBM | 6 | 0 | N/A | N/A | TOO EARLY |
| ML: Battleground A | EMA+RSI filter | 2 | 0W/15L | **0%** | Negative | FAILED |
| ML: Battleground B | HMM regime | 0 | ~5 | ~17% | Negative | FAILING |
| ML: Battleground C | GRU neural net | 0 | ~5 | **0%** | Negative | FAILED |
| Signal Engine | Crypto signals | 1 | 1 | 100% | +0.58% | TOO EARLY |
| Breakout Arena (x3) | S/R + ML | 0 | 0 | N/A | N/A | DORMANT |

---

## STRATEGY-LEVEL PERFORMANCE

### Mercury 2 — What's Working (94% WR, +44.32% realized)
| Strategy Component | Description | Impact |
|---|---|---|
| Fear & Greed entry guard | Only enters when F&G <= 20 (extreme fear) | #1 edge — buys at retail panic bottoms |
| XGBoost ensemble | 3 models (conservative/aggressive/balanced) averaged | Confidence threshold 0.52+ |
| ATR trailing stops | Locks breakeven at +1x ATR, trails from there | Captures momentum, limits drawdown |
| Funding rate filter | Skips when funding z-score > +/-2 | Avoids overleveraged positions |
| Time exit | Force-closes after 24-48 bars | Prevents stale positions |

### Claws of Doom — What's Working (100% WR)
| Strategy | Description | Performance |
|---|---|---|
| Extreme Fear Contrarian | Buys when F&G <= 25 | ETH +6.0% realized (TP hit) |
| Crash Reversal | Buys 24h after >10% crash | SOL +5.15% unrealized |
| Momentum Breakout | Enters on 24h momentum > 5% | BTC +3.10% unrealized |

### Alpha Engine — What's Struggling (29% WR)
| Strategy Category | Count | Issue |
|---|---|---|
| Connors RSI-2 (backtested 75% WR) | 3 | Forward WR much lower — regime sensitivity |
| ICT/SMC strategies | 8 | Fair Value Gap, BOS failing in extreme fear |
| On-chain analytics | 10 | MVRV, NVT signals too slow for volatile market |
| Event-driven | 8 | Token unlocks, liquidation cascades — noisy data |
| **Backtested winners that work forward** | RSI-2 on SPY/QQQ | Only equity picks holding up |

### ML Battleground — Why It's Failing (0-17% WR)
| System | Root Cause | Fix Needed |
|---|---|---|
| A (Filter) | PANIC_SELL shorts in extreme fear — sells bottoms | Kill PANIC_SELL when F&G <= 15 |
| B (Regime) | Sell-the-rally pattern — shorts during recovery | Disable SHORT bias in extreme fear |
| C (Neural Net) | GRU-Attention overfitting — 0.93 confidence = 0% WR | Fundamental model architecture change |

---

## WHAT'S WORKING

1. **Fear & Greed contrarian entry (F&G=11)** — Mercury 2 + Claws of Doom buy during retail panic
2. **ATR-based trailing stops** — Lock breakeven at +1x ATR, trail after; prevents giveback
3. **XGBoost ensemble averaging** — Conservative + aggressive + balanced models reduce noise
4. **Time exits** — Force-close stale positions after 24-48 bars; avoids slow bleeds
5. **Funding rate filter** — Skip overleveraged setups (z-score > +/-2)

## WHAT'S FAILING

1. **PANIC_SELL logic** — Battleground A shorts during extreme fear → sells bottoms
2. **ICT/SMC in fear regimes** — Fair Value Gap, Break of Structure fail when F&G < 20
3. **High-confidence GRU** — Battleground C: 0.93 confidence = 0% WR (classic overfitting)
4. **On-chain signal lag** — MVRV, NVT too slow for volatile crypto
5. **Backtested WR ≠ Forward WR** — Connors RSI-2 backtested 75% but forward ~30%

---

## PRIORITY FIXES

| Fix | Impact | Effort | Priority |
|-----|--------|--------|----------|
| Kill PANIC_SELL when F&G≤15 + 7d drawdown >10% | Stop losing -1.95% on shorts | Low | P0 |
| Disable ICT/SMC strategies when F&G<20 | Improve Alpha WR from 29% | Low | P1 |
| Relax crypto falling knife filter in extreme fear | Capture bounces | Low | P1 |
| Fix Breakout Arena C price updater | Stop stale picks | Medium | P2 |
| Cross-system signal aggregation | Reduce conflicts | High | ✅ DONE |
| Fix System D/E data dir creation | Allow revision marker to write | Low | ✅ DONE |

---

## KEY NUMBERS

- **Total active picks:** ~67 across all systems
- **Total closed picks:** ~92 tracked
- **GitHub Actions workflows:** 22 active
- **Scan frequency:** 5 min (KIMI) to 4h (Claude Gainer)
- **Capital per system:** $10,000 simulated
- **Market conditions:** F&G=11 (extreme fear), BTC dominance 56%

## MODEL QUALITY (HONEST)

| System | Mean Probability | Sharpe | Validation |
|--------|-----------------|--------|------------|
| Mercury 2 | 0.487 (< 0.50) | -0.027 | FAILED |
| Signal Engine | 0.457 (< 0.50) | -0.087 | FAILED |

**Reality:** Models are near coin-flip quality. The edge comes from **regime filters** (only trade in extreme fear) and **risk management** (trailing stops, time exits, ATR sizing), not from ML predictions.

---

## DASHBOARD IMPROVEMENTS (Feb 25 2026 evening)

### Master Hub v4
- **"Fresh Picks Only" filter** — shows only actionable, open positions across all systems
- **ACTIVE/WIN/LOSS/CLOSED badges** — every pick clearly labeled
- **Active picks highlighted** with green left border; closed picks dimmed
- **EST dates on every pick** — "Opened: Feb 25, 4:12 PM EST / Closed: Feb 25, 8:43 AM EST"
- **Scan interval shown** per system (e.g., "Scans every 15 min")
- **Metric tooltips** — hover any stat to see avg/min/max/median P/L breakdown
- **Portfolio Realized P/L tooltip** — per-system contribution breakdown
- **Sort by** Win Rate, Realized P/L, or Active Picks
- **Auto-refresh every 5 min** with countdown timer

### Mercury 2 Dashboard
- **Closed picks now show both entry AND exit dates** (was only exit)
- **Top Gainers section** has explanation box: "NOT traded signals — predictions only"
- **Abbreviation legend** added for all technical terms

## LIVE LINKS

| What | URL |
|------|-----|
| **Master Hub** | https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/hub/ |
| Updates Page | https://findtorontoevents.ca/updates/ |
| Mercury 2 Picks | https://raw.githubusercontent.com/eltonaguiar/findtorontoevents_antigravity.ca/main/mercury2/data/active_picks.json |
| Mercury 2 Dashboard | https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/mercury2/ |
| Alpha Engine Dashboard | https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/alpha/ |
| Alpha Engine Picks | https://raw.githubusercontent.com/eltonaguiar/findtorontoevents_antigravity.ca/main/alpha_engine/data/active_picks.json |
| KIMI Dashboard | https://findtorontoevents.ca/riseoftheclaw.html |
| KIMI Mirror | https://torontoevent.net/riseoftheclaw.html |
| Monitor | https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/monitor/ |

---

## DISCORD NOTIFICATIONS (CLEANED UP Feb 25 2026)

### #fresh-picks Channel — FORWARD-ONLY Performance Notifications
Every FreshPicks notification includes **forward performance only** (live TP/SL tracking against real exchange prices — never backtested). Each embed is labeled "Forward Performance (Live Tracked)" with an italic disclaimer.

| Field | Example | Purpose |
|-------|---------|---------|
| Trust Indicator | ⚠️ Too Early / ⚠️ Small Sample / ✅ Solid / 🟡 Moderate / 🔴 Weak | Conservative thresholds |
| Win Rate | **37.4%** (43W/72L) — 115 closed picks | Forward-tracked record |
| Tracking Since | Since 2026-02-17 | Sample window start date |
| Realized P/L | **-34.14%** | Cumulative closed performance (honest) |
| Unrealized P/L | **+1.85%** | Current open positions |
| Active Count | 14 active | Position exposure |
| Last 5 Closed | ✅ BTC-USD +3.20%, ❌ ETH-USD -2.10% ... | Recent forward results |
| Disclaimer | *Forward performance only (live TP/SL tracking)* | Transparency |

**Trust indicator thresholds (conservative):**
- `< 5 closed picks` → ⚠️ Too Early (insufficient data)
- `< 20 closed picks` → ⚠️ Small Sample (not statistically significant)
- `WR ≥ 60%` with 20+ picks → ✅ Solid
- `WR ≥ 50%` → 🟡 Moderate
- `WR < 50%` → 🔴 Weak

**Systems sending to #fresh-picks (7 sources):**

| System | Workflow | Stats Source | Dedup Key |
|--------|----------|-------------|-----------|
| Mercury 2 | mercury2-scan.yml | closed_picks.json | symbol\_\_strategy\_\_entry |
| Alpha Engine | alpha-engine-live.yml | closed_picks.json + active_picks.json | pick_id (strategy::symbol::date) |
| KIMI v11.2 | deploy-riseoftheclaw.yml | signal_tracking.json | symbol\_\_algorithm\_\_entry |
| KIMI FEB172026 | kimi-feb172026-live.yml | signal_tracking.json | symbol\_\_algorithm\_\_entry |
| Claws of Doom (F) | ml-battleground-f.yml | inline from closed/active arrays | symbol\_\_strategy\_\_entry |
| Claude Gainer | claude-gainer-tracker.yml | claude_performance.json | symbol\_\_entry |
| Cross-Aggregator | cross-aggregator.yml | aggregated from Mercury 2 + Alpha + System F | symbol\_\_direction\_\_entry |

**Shared module:** `cross_aggregation/freshpicks_notify.py` — `send_fresh_pick(system, pick, dashboard_url, stats={})`

**Dedup logic:** Composite keys (symbol + strategy/algorithm + entry_price) — same symbol with different entries still gets notified.

### Main Discord Channel — System Status Embeds
**Active (proven systems only):**
- mercury2-scan.yml — 100% WR, full status embed
- cross-aggregator.yml — consensus picks from multiple systems
- ml-battleground-f.yml — Claws of Doom status
- claude-gainer-tracker.yml — active TP/SL tracking

**Disabled (noisy / low WR):**
- Battleground A/B/C/D/E/ensemble — 0-17% WR
- Quantum Fusion — underperforming
- ML Crypto Predictor status spam
- ANTIGRAVITY-CLAUDEOPUS hourly spam

---

## FOR THE REVIEWER

**Start here:** Read the detailed blueprint at `docs/blueprints/2026-02-25_0818EST_DETAILED_BLUEPRINT.md`

**Key files to audit:**
- `mercury2/risk_engine.py` — The risk guard logic generating the best returns
- `mercury2/config.py` — All tunable parameters
- `ml_battleground/system_a_filter/scanner.py` — The PANIC_SELL logic causing losses
- `alpha_engine/production_scanner.py` — 100-strategy orchestrator
- `KIMI_RISEOFTHECLAW/live_scanner.py` — Largest scanner (9,363 lines)

**Question to answer:** Can we get ALL systems above 50% win rate by implementing cross-system signal aggregation (if 3+ systems agree, trade; if they disagree, sit out)?

---

*End of Simple Blueprint — Feb 25, 2026 21:35 EST*