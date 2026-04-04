# GitHub Actions Health Check — 2026-04-04

**Generated:** 2026-04-04 17:55 UTC  
**Total Workflows:** 262  
**Active (ran today):** ~106  
**In-Progress at scan time:** 18  
**Hard Failures (latest run = failure):** 1  
**Chronically Cancelled (0 successes):** 8  
**Explicitly Disabled:** 5  

---

## 🔴 ACTIVE FAILURES

These workflows have a `failure` conclusion on their most recent run and need immediate attention.

| Workflow | Run # | Conclusion | Last Run | Run ID |
|----------|-------|-----------|----------|--------|
| **Coinglass DNA Scanner** | 1343 | `failure` | 2026-04-04 17:15 UTC | [23983695819](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/actions/runs/23983695819) |

### Root Cause: Coinglass DNA Scanner

The failure is **not** a logic/script error — it's a **git push race condition** in `safe_push.sh`. The script misclassified the error and aborted prematurely.

**What happened:**
1. The scan job completed successfully and committed data to `data/audit_trail.db`
2. During push attempt 2, GitHub rejected the push with:
   ```
   remote rejected: cannot lock ref 'refs/heads/main': is at 38a2bc7... but expected 7989d475...
   ```
3. `safe_push.sh` treated `remote rejected` as an authentication failure (hardcoded abort on that string) — even though it was actually a **concurrent push race condition** from another workflow committing at the same time
4. Exit code 1 was returned, causing the overall job to fail

**Fix needed:** In `safe_push.sh`, the condition that triggers "authentication/permission failure — aborting" should be limited strictly to HTTP 403 / credential errors, NOT `remote rejected` ref lock errors (which are transient and should be retried with a fresh `git pull --rebase`).

**Also noted:** Warning about submodule `tradingview-mcp` missing from `.gitmodules` — may be a dangling submodule reference.

---

## 🟠 CHRONICALLY CANCELLED (Never Completing)

These workflows ran but were cancelled every time in the recent observation window, with **zero successful completions**. This typically indicates concurrency group pre-emption — newer instances cancel older ones before they finish.

| Workflow | Cancellations | Last Run |
|----------|--------------|----------|
| DNA Strategy Pipeline | 5/5 runs cancelled | 2026-04-04 17:31 UTC |
| DNA Genome Daily Pipeline | 3/3 runs cancelled | 2026-04-04 17:31 UTC |
| Test Portfolios — Hourly Strategy Validation | 1/1 | 2026-04-04 17:20 UTC |
| Winner Pattern Precursor Scanner | 1/1 | 2026-04-04 17:45 UTC |
| Prediction Quality Tracker | 1/1 | 2026-04-04 17:12 UTC |
| Polymarket Prediction Market Signals | 1/1 | 2026-04-04 17:44 UTC |
| Smart Picks Tracker | 1/1 | 2026-04-04 17:04 UTC |
| Continuous Improvement Monitor | 1/1 | 2026-04-04 16:51 UTC |

### Notes on DNA Strategy Pipeline & DNA Genome Daily Pipeline

These are the most severely affected — **5 consecutive cancellations in under 1 hour**. The DNA Strategy Pipeline appears to be triggered by push events (e.g., when other workflows commit data). Each auto-commit by a running workflow triggers another run of this pipeline, which then gets cancelled by the next one. This is a runaway trigger loop.

**Fix options:**
- Add a `concurrency` group with `cancel-in-progress: false` (let current run finish)
- Or add `skip-if-already-running` logic
- Or reduce trigger sensitivity (debounce push triggers)

---

## 🟡 LONG-RUNNING IN-PROGRESS (Potential Stalls)

At scan time (17:53 UTC), 18 workflows were in-progress. The following have been running longer than expected:

| Workflow | Started | Duration at scan | Notes |
|----------|---------|-----------------|-------|
| **Discord Bot — Persistent** | 12:21 UTC | 5h 32min | ✅ Intentional — persistent bot |
| ALPHA ENGINE - Dynamic Runner (Cloud or Local) | 17:09 UTC | 44 min | ⚠️ May be waiting on cloud runner |
| ALPHA ENGINE - Live Autonomous Scanner | 17:13 UTC | 40 min | ⚠️ |
| Copy Trader Intelligence — Scrape + Analyze + Track | 17:19 UTC | 34 min | ⚠️ |
| Unified Audit Dashboard | 17:19 UTC | 34 min | ⚠️ |
| DNA Strategy Pipeline | 17:32 UTC | 21 min | 🔴 Cancelled 5x earlier today |

The Discord Bot is expected to run indefinitely (it's a persistent service). The others (Dynamic Runner, Live Autonomous Scanner, Copy Trader Intelligence, Unified Audit Dashboard) should be monitored — if they don't complete within ~60 min, they may be silently stuck.

---

## ⚪ EXPLICITLY DISABLED WORKFLOWS

These workflows contain `(DISABLED)` or `[DISABLED]` in their name, indicating they are intentionally inactive. They still exist as workflow files and will run if manually triggered.

| Workflow | File | Last Updated |
|----------|------|-------------|
| Deploy to GitHub Pages (DISABLED) | `deploy-pages.yml` | 2026-02-28 |
| Send Event Notifications (DISABLED) | `send-event-notifications.yml` | 2026-02-26 |
| Daily Mutual Fund Refresh (DISABLED) | `daily-mutualfund-refresh.yml` | 2026-03-27 |
| AsterDEX Paper Trader (DISABLED) | `asterdex-paper-trader.yml` | 2026-03-27 |
| Opposite Day Paper-Trade [DISABLED] | `opposite-day.yml` | 2026-03-04 |

**Recommendation:** These files are not causing harm, but consider moving them to an `_archive/` folder or deleting them to reduce the total workflow count (262 is very high) and reduce confusion.

---

## 💤 POTENTIALLY DORMANT WORKFLOWS (Last Updated Feb 2026)

The following workflows were last updated in **February 2026** and show no evidence of recent activity. They may have been superseded by newer workflows. These likely account for much of the gap between 262 total workflows and ~106 actively running ones.

### Events / Content (Original Site Features — likely deprecated)
| Workflow | File | Last Updated |
|----------|------|-------------|
| Scrape events | `scrape-events.yml` | 2026-03-27 |
| Fetch New Movies & TV Shows | `fetch-movies.yml` | 2026-02-21 |
| Kimi Fetch Movies/TV | `kimi-fetch-movies.yml` | 2026-03-27 |
| Check Streamer Live Status | `check-streamer-status.yml` | 2026-02-21 |
| Update Creator News | `update-creator-news.yml` | 2026-02-21 |
| Index All Creator Content | `index-creator-content.yml` | 2026-02-21 |
| Refresh Creator Updates | `refresh-creator-updates.yml` | 2026-02-21 |
| Daily Feed Summary | `daily-feed-summary.yml` | 2026-02-21 |
| 📺 News Video Health Check | `news-video-healthcheck.yml` | 2026-02-21 |
| Send Accountability Reminders | `send-accountability-reminders.yml` | 2026-02-21 |
| Send Morning Goal Follow-Ups | `send-goal-followups.yml` | 2026-02-21 |
| Deploy & Refresh MOVIESHOWS3 | `fetch-movies-v3.yml` | 2026-02-21 |

### Stock/Finance Pipelines (likely replaced by crypto-focused workflows)
| Workflow | File | Last Updated |
|----------|------|-------------|
| Daily Stock Data Refresh | `daily-stock-refresh.yml` | 2026-02-21 |
| Weekly Exhaustive Stock Simulation | `weekly-stock-simulation.yml` | 2026-02-21 |
| Alpha Suite Daily Refresh | `alpha-suite-daily-refresh.yml` | 2026-02-21 |
| Alpha Engine Daily Picks | `alpha-engine-daily-picks.yml` | 2026-03-27 |
| Refresh All Portfolio Data | `refresh-stocks-portfolio.yml` | 2026-02-21 |
| Track Quick Pick Portfolios | `track-quick-picks.yml` | 2026-02-21 |
| Daily Miracle DayTrades Scan | `daily-miracle-scan.yml` | 2026-02-21 |
| Penny Stock Daily Picks | `penny-stock-picks.yml` | 2026-02-21 |
| Daily Runs | `daily_runs.yml` | 2026-02-21 |
| 🧠 Smart Money Intelligence | `smart-money-tracker.yml` | 2026-02-21 |
| World-Class Intelligence Daily Pipeline | `worldclass-intelligence.yml` | 2026-03-27 |
| World-Class Algorithm Pipeline | `worldclass-pipeline.yml` | 2026-02-21 |
| Daily Regime Detection + Position Sizing | `regime-detector.yml` | 2026-02-21 |

### Trading Bots (early Feb versions, likely superseded)
| Workflow | File | Last Updated |
|----------|------|-------------|
| Live Trading Bot | `live_trading.yml` | 2026-02-17 |
| Live Trading Bot - Canada Edition | `live_trading_canada.yml` | 2026-02-17 |
| Live Trading Bot - Canada Edition (FREE Data) | `live_trading_canada_free.yml` | 2026-02-17 |
| Live SPIKE TRADING - Autonomous Crypto Monitor | `live_spike_trading.yml` | 2026-03-27 |
| Autonomous Trading Bot (Every 4 Hours) | `autonomous_trading.yml` | 2026-03-27 |
| Self-Optimizing Trading Bot | `self_optimizing_trading.yml` | 2026-03-27 |
| Market Beating System | `market_beating.yml` | 2026-03-27 |
| Signal Tracking & Validation | `signal_tracking.yml` | 2026-03-27 |
| KIMI_FEB172026 - Live Trading System | `kimi-feb172026-live.yml` | 2026-03-27 |
| Real-Time Battle Test | `battle_test.yml` | 2026-03-27 |
| Statistical Rigor Validation | `statistical_validation.yml` | 2026-03-27 |
| Social Media Algo Trader Investigation | `social_investigation.yml` | 2026-03-27 |

### One-Shot / Bootstrap Workflows (manual-trigger only, not scheduled)
| Workflow | File | Created |
|----------|------|---------|
| SUPERPOWERS - Bootstrap All 3 ML Systems | `ml-battleground-bootstrap.yml` | 2026-02-23 |
| SUPERPOWERS - Test Discord Notifications | `ml-battleground-test-discord.yml` | 2026-02-23 |
| GSD Edge Engine - Test Discord Notification | `gsd-edge-test-discord.yml` | 2026-02-23 |
| Deploy MOVIESHOWS3 Hotfix | `deploy-movieshows3-hotfix.yml` | 2026-02-18 |
| Deploy MOVIESHOWS2 + MOVIESHOWS3 (All 3 Domains) | `deploy-movieshows-all.yml` | 2026-02-18 |
| Deploy Alpha Engine Dashboard | `deploy-alpha-dashboard.yml` | 2026-02-17 |
| Deploy FavCreators Frontend (/fc/) | `deploy-fc-frontend.yml` | 2026-02-21 |
| Deploy FC API Hotfix (3 domains) | `deploy-fc-api-hotfix.yml` | 2026-02-19 |
| Deploy fc/api/.env to GoDaddy | `deploy-fc-api-env-godaddy.yml` | 2026-02-17 |
| Rapid Validation Engine (old) | `rapid-validation-CLAUDECODE_Feb152026.yml` | 2026-02-15 |
| Battleground Mass Backtest | `battleground-mass-backtest.yml` | 2026-03-05 |
| Battleground Mass Backtest (Part 2 - Babies) | `battleground-mass-backtest-part2.yml` | 2026-03-05 |
| Data Pipeline Reliability Test | `data-pipeline-test.yml` | 2026-03-02 |
| Decile Separation Test | `decile-separation-test.yml` | 2026-03-24 |
| Test Fast Variants | `test-fast.yml` | 2026-03-08 |

---

## ✅ HEALTHY WORKFLOWS (Running Today — Sample)

The following 73+ workflows ran successfully on 2026-04-04 with `success` conclusion:

<details>
<summary>Expand full list (73 workflows)</summary>

| Workflow | Last Success |
|----------|-------------|
| MOMENTUM TRACKER - Real-Time Gainer Scanner | 17:47 UTC |
| ALPHA ENGINE - Quant Stack (KAMA + ATR + Regime) | 17:46 UTC |
| Mercury 2 Signal Scanner | 17:46 UTC |
| Deploy Battleground to FTP | 17:45 UTC |
| [torontoevent.net] Spike Scanner | 17:44 UTC |
| [torontoevent.net] Deploy Rise of the Claw | 17:44 UTC |
| Deploy Competition to Live Site | 17:43 UTC |
| Consensus Outcome Tracker | 17:43 UTC |
| MySQL Trading Picks Sync | 17:42 UTC |
| OBI Hourly Snapshot | 17:42 UTC |
| Crypto Signal Engine | 17:42 UTC |
| Recommended Portfolio Generator | 17:41 UTC |
| Claude Gainer Short-Term Predictor | 17:41 UTC |
| Fix Battleground Deployment | 17:41 UTC |
| Crypto ML Edge GSD Scanner | 17:38 UTC |
| Feed Health Check | 17:37 UTC |
| LuxAlgo Signal Generator | 17:36 UTC |
| Live Picks Tracker | 17:36 UTC |
| Hub Data Sync | 17:35 UTC |
| Deploy Rise of the Claw Dashboard | 17:32 UTC |
| Missed Opportunity Analyzer Hourly Self-Improvement | 17:32 UTC |
| Meme Coin Scanner v2 — Fixed & Monitored | 17:31 UTC |
| Meta-Strategy Permutation Engine | 17:30 UTC |
| Copy Trader Forward Test | 17:29 UTC |
| Deploy FindCryptoPairs to FTP | 17:28 UTC |
| [torontoevent.net] Rapid Validation Engine | 17:27 UTC |
| Baby Strat Real Forward Monitor | 17:26 UTC |
| Portfolio Trackers (Real Money + Theory) | 17:25 UTC |
| Rapid Fire — NOW Scanner | 17:25 UTC |
| Signal Integrator - Isolated Source Aggregator | 17:25 UTC |
| Signal Quality Monitor | 17:25 UTC |
| EMA Retracement Mean Reversion Scanner | 17:24 UTC |
| Sustained Gainer Confluence Scanner | 17:23 UTC |
| Outcome Resolver — Validate Unresolved Picks | 17:23 UTC |
| Claude Gainer ML — Live Scanner | 17:23 UTC |
| ALPHA ENGINE Gainer Capture (15min) | 17:20 UTC |
| Quick Guess ML Agent | 17:19 UTC |
| Cross-System Signal Aggregator | 17:19 UTC |
| Breakout Arena 3 Approaches | 17:18 UTC |
| AsterDEX Paper Trading | 17:16 UTC |
| Hindsight Learner — Hourly Winner Analysis | 17:16 UTC |
| Hourly Master Picks to Discord | 17:16 UTC |
| Low-Score Winner Tracker | 17:16 UTC |
| QUAN ENGINE - Live Autonomous Scanner | 17:15 UTC |
| ALPHA ENGINE FAST Tighter TP/SL, Shorter Holds | 17:15 UTC |
| VOLATILE ALT SCANNER Hyperliquid High-Vol Alts | 17:15 UTC |
| Multi-Asset Copytrader Scanner v2 | 17:13 UTC |
| ANTIGRAVITY-CLAUDEOPUS Live Picks & Discord | 17:13 UTC |
| MOMENTUM CATCHER - Real-time Pump Detector | 17:13 UTC |
| Specialized Scanners - Rocket, Short Engine, TSMOM | 17:12 UTC |
| Contested Pick Checker (Claude vs Antigravity) | 17:12 UTC |
| QuantumFusion Crypto Engine | 17:12 UTC |
| Real-Time Battle Test - Eliminate Losers | 17:12 UTC |
| ML Crypto Discord Hourly Status | 17:10 UTC |
| Discord ML Status Report | 17:10 UTC |
| ANTIGRAVITY ML Hourly Discord Status + Picks | 17:09 UTC |
| Forward Trade Tracking v2 | 17:09 UTC |
| DARWIN ENGINE - DNA Evolution Pipeline | 17:09 UTC |
| Gainer Predictor Scanner | 17:08 UTC |
| Send Accountability Reminders | 17:08 UTC |
| Master Automation Scheduler | 17:07 UTC |
| Crypto Gainer ML Live Tracker | 17:06 UTC |
| Regime Terminal HMM Live Scanner | 17:06 UTC |
| Conviction Picks Ultra-Selective Discord Alert | 17:04 UTC |
| Copy Trader Intelligence — Scrape + Analyze + Track | 17:03 UTC |
| ML Battleground System F (Claws of Doom) | 16:59 UTC |
| Signal Recorder | 16:59 UTC |
| Mega Mutation Live Tracker | 16:58 UTC |
| Dashboard Pick Trader | 16:56 UTC |
| ALPHA ENGINE - Dynamic Runner (Cloud or Local) | 16:56 UTC |
| Live Trading Monitor Auto Refresh | 16:53 UTC |
| Unified Audit Dashboard | 16:50 UTC |
| Skyrocket Detector Live Scanner | 16:50 UTC |

</details>

---

## ⚠️ SYSTEM-WIDE WARNING: Node.js 20 Deprecation

Observed in logs of the Coinglass DNA Scanner (and likely affects ALL workflows):

> *"Node.js 20 actions are deprecated. Actions will be forced to run with Node.js 24 by default starting **June 2nd, 2026**. Node.js 20 will be removed from the runner on **September 16th, 2026**."*

**Affected actions in use:**
- `actions/checkout@v4`
- `actions/setup-python@v5`

**Action required before June 2, 2026:**
- Bump `actions/checkout` to `v5` (or set `FORCE_JAVASCRIPT_ACTIONS_TO_NODE24=true` on runners)
- Bump `actions/setup-python` to `v6` (if available) or set the env var above
- This affects ALL 262 workflows that use these actions

---

## 📊 SUMMARY TABLE

| Category | Count | Action Required |
|----------|-------|----------------|
| 🔴 Hard Failures (latest run failed) | **1** | Fix `safe_push.sh` race condition handling |
| 🟠 Chronically Cancelled (0 successes) | **8** | Add concurrency guards; investigate DNA push loop |
| 🟡 Long-Running In-Progress | **5** | Monitor; set job timeout limits |
| ⚪ Explicitly Disabled | **5** | Archive or delete files |
| 💤 Likely Dormant (not updated since Feb 2026) | **~50+** | Audit and clean up |
| ✅ Healthy (ran successfully today) | **73+** | None |
| 🔵 Currently In-Progress | **18** | Normal |
| **Total Workflows** | **262** | — |

---

## 🛠️ RECOMMENDED ACTIONS (Priority Order)

### Priority 1 — Fix Today
1. **Fix `safe_push.sh`** — Add retry logic for `remote rejected / cannot lock ref` errors instead of aborting. This is causing the Coinglass DNA Scanner to fail every run.

### Priority 2 — Fix This Week
2. **DNA Strategy Pipeline concurrency loop** — The 5 consecutive cancellations suggest a push-triggered runaway. Add `concurrency: group: dna-strategy, cancel-in-progress: false` to let each run complete, OR debounce the push trigger using `paths-ignore` or a time-gated check.
3. **Chronically cancelled workflows** — Review the 8 workflows above and add proper concurrency groups so they don't get cancelled before completing.

### Priority 3 — Node.js Upgrade (Before June 2, 2026)
4. **Update `actions/checkout` to v5** across all ~262 workflows (or set `FORCE_JAVASCRIPT_ACTIONS_TO_NODE24=true` as a repo-level variable as a temporary fix).

### Priority 4 — Cleanup
5. **Archive/delete dormant workflows** — ~50+ workflows haven't updated since Feb 2026. Move them to `.github/workflows/_archive/` to reduce the active workflow count and GitHub Actions minute consumption.
6. **Review the 5 DISABLED workflows** — Decide whether to permanently delete or keep archived.

### Priority 5 — Observability
7. **Set explicit `timeout-minutes`** on long-running workflows (Dynamic Runner, Live Autonomous Scanner, Copy Trader Intelligence) so they don't run indefinitely if they stall.
8. **The `actions-failure-guardian.yml`** workflow automatically monitors for failures and posts to Discord hourly — confirm it is still active and receiving notifications correctly.

---

## 🔗 Quick Links

- [GitHub Actions Dashboard](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/actions)
- [Coinglass DNA Scanner Failure Run](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/actions/runs/23983695819)
- [DNA Strategy Pipeline](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/actions/workflows/dna_strategy_pipeline.yml)
- [Actions Failure Guardian Workflow](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/blob/main/.github/workflows/actions-failure-guardian.yml)

---

*Health check performed by GitHub Copilot agent — 2026-04-04 17:55 UTC*
