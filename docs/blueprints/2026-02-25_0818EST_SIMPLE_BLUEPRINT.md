# SIMPLE BLUEPRINT — Executive Summary
## Generated: Feb 25, 2026 at 08:18 AM EST
## For: AI/Analyst Review of Trading System Performance

---

## THE BOTTOM LINE

We run **14 autonomous trading systems** scanning crypto, stocks, forex, and meme coins every 5-30 minutes via GitHub Actions. **63 active picks** right now. **3 systems are beating the market, 5 are losing, 6 are too early to judge.**

**Best performer:** Mercury 2 (+2.23% avg in 8 hours, 100% WR on 2 closed picks)
**Worst performer:** ML Battleground A (-1.95% avg, all SHORT picks losing during bounce)

---

## SCORECARD — Feb 25, 2026 08:18 EST

| System | Picks | WR | Avg P&L | Beat GIC? | Beat BTC? | Verdict |
|--------|-------|-----|---------|-----------|-----------|---------|
| Mercury 2 (crypto) | 7+2 closed | 100% | **+2.23%** | YES (22×) | YES | WINNER |
| Alpha Engine (stocks) | 5 | N/A | **+0.98%** | YES (13×) | YES | WINNER |
| Alpha Engine (forex) | 3 | N/A | **+0.55%** | YES (7×) | N/A | WINNER |
| Alpha Engine (crypto) | 11 | 41% | +2.60% | MAYBE | MAYBE | MIXED |
| Signal Engine (crypto) | 1+1 closed | 100% | +0.58% | TOO EARLY | TOO EARLY | JURY OUT |
| KIMI v11.2 | 16 | N/A | +0.82% | TOO EARLY | TOO EARLY | JURY OUT |
| ML Battleground A | 6 SHORT | N/A | **-1.95%** | NO | NO | LOSER |
| ML Battleground B | 5 SHORT | N/A | **-1.63%** | NO | NO | LOSER |
| ML Battleground Ens | 4 SHORT | N/A | **-1.42%** | NO | NO | LOSER |
| Breakout Arena C | 3 SHORT | N/A | 0.00% | N/A | N/A | STALE/BROKEN |
| Crypto ML Edge | 2 equity | N/A | +1.08% | YES | N/A | TOO CONSERVATIVE |
| Claude Gainer ML | ? | ? | ? | ? | ? | NO VISIBILITY |
| Regime Terminal | N/A | N/A | N/A | N/A | N/A | SUPPORT SYSTEM |
| Simpleton | N/A | N/A | N/A | N/A | N/A | RESEARCH ONLY |

---

## WHAT'S WORKING

1. **Fear & Greed contrarian entry (F&G=11)** — Mercury 2's dip-buy in extreme fear is the #1 edge
2. **ATR trailing stops** — Mercury 2 locks breakeven after +1×ATR move, capturing momentum
3. **Stock/ETF picks** — GLD +3.17%, QQQ +0.63%, SPY +0.56% (Betting Against Beta academic strategy)
4. **Forex carry trades** — AUDUSD +1.12% using DXY reversal + carry momentum

## WHAT'S FAILING

1. **PANIC_SELL shorts** — System A/B go SHORT at market bottoms (F&G=11), exactly wrong
2. **ICT/SMC strategies** — Fair Value Gap, Break of Structure failing in panic (41% WR overall)
3. **Falling knife filter** — Crypto ML Edge rejects ALL crypto (>30% below 200 SMA), misses bounces
4. **Breakout Arena** — 3 stale BTC SHORT picks with no price updates since Feb 24

## WHAT TO FIX

| Fix | Impact | Effort | Priority |
|-----|--------|--------|----------|
| Kill PANIC_SELL when F&G≤15 + 7d drawdown >10% | Stop losing -1.95% on shorts | Low | P0 |
| Disable ICT/SMC strategies when F&G<20 | Improve Alpha WR from 41% | Low | P1 |
| Relax crypto falling knife filter in extreme fear | Capture bounces | Low | P1 |
| Fix Breakout Arena C price updater | Stop stale picks | Medium | P2 |
| Cross-system signal aggregation | Reduce conflicts | High | P3 |

---

## KEY NUMBERS

- **Total active picks:** 63 across all systems
- **Total closed picks:** 57 tracked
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

## LIVE LINKS

| What | URL |
|------|-----|
| Updates Page | https://findtorontoevents.ca/updates/ |
| Mercury 2 Picks | https://raw.githubusercontent.com/eltonaguiar/findtorontoevents_antigravity.ca/main/mercury2/data/active_picks.json |
| Mercury 2 Dashboard | https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/mercury2/ |
| Alpha Engine Dashboard | https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/alpha/ |
| Alpha Engine Picks | https://raw.githubusercontent.com/eltonaguiar/findtorontoevents_antigravity.ca/main/alpha_engine/data/active_picks.json |
| KIMI Dashboard | https://findtorontoevents.ca/riseoftheclaw.html |
| KIMI Mirror | https://torontoevent.net/riseoftheclaw.html |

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

*End of Simple Blueprint — Feb 25, 2026 08:18 EST*
