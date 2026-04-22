# SCHEDULED_JOBS — Master Inventory

**Last updated:** 2026-04-22 05:20 UTC  
**Purpose:** Central reference for all automated scheduled tasks across GitHub Actions and Windows Task Scheduler.  
**Total:** ~248 cron entries across ~110 workflow files + 1 Windows Scheduled Task.

> **Note:** Not all workflow files have cron triggers — some are `workflow_dispatch` (manual) only. The count of ~248 refers to total cron lines (many workflows have multiple schedules).

---

## SECTION 1 — GITHUB ACTIONS CRON JOBS (248 workflows)

All jobs run on `ubuntu-latest` with Python 3.11 unless noted. Schedules are UTC.

### 1.1 Alpha Engine Core (7 workflows)

| Workflow | Schedule(s) | Purpose | Script |
|---|---|---|---|
| `alpha-engine-live.yml` | `3 */2 * * *` (every 2h) | Live autonomous scanner | `production_scanner.py` |
| `alpha-engine-fast.yml` | `2,32 * * * *` (every 30m) | Tighter TP/SL, shorter holds | scanner variant |
| `alpha-engine-daily-picks.yml` | `0 22 * * 1-5`, `0 5 * * 0` | Daily picks generation | pick generation |
| `alpha-suite-daily-refresh.yml` | `35 21 * * 1-5` | Suite daily refresh | — |
| `alpha-weekly-validation.yml` | `0 6 * * 1` | Weekly validation | — |
| `alpha-gainer-capture.yml` | `10,40 * * * *` (every 30m) | Gainer capture | — |
| `alpha-quant-stack.yml` | `5,35 * * * *` (every 30m) | Quant stack scan | — |

### 1.2 Alpha Engine Supporting (9 workflows)

| Workflow | Schedule(s) | Purpose |
|---|---|---|
| `alpha-trend-catcher.yml` | `5 0,4,8,12,16,20 * * *` (every 4h) | Trend catching |
| `alpha-verify-predictions.yml` | `26 */2 * * *` (every 2h) | Prediction verification |
| `adaptive-trust-tuner.yml` | `15 0,12 * * *` | Adaptive trust tuning |
| `antigravity-claudeopus.yml` | `0 * * * *` (hourly) | Claude Opus agent |
| `audit-drift-telemetry.yml` | `10 * * * *` (hourly) | Drift telemetry |
| `audit-impact-tracker.yml` | `0 */6 * * *` (every 6h) | Impact tracking |
| `actions-failure-guardian.yml` | `0 */4 * * *` (every 4h) | Monitor workflow failures |
| `autonomous_trading.yml` | `0 */4 * * *` (every 4h) | Autonomous trading |
| `algorithm-competition-refresh.yml` | `0 10 * * 0` (Sunday) | Algorithm competition |

### 1.3 Signal Engines (7 workflows)

| Workflow | Schedule(s) | Purpose |
|---|---|---|
| `signal-engine.yml` | `*/30 * * * *`, `0 2 * * *` | Crypto signal engine (scan + retrain) |
| `signal-integrator.yml` | `15 * * * *` (hourly) | Isolated source aggregator |
| `signal-quality-monitor.yml` | `15 * * * *` (hourly) | Signal quality trends |
| `signal-recorder.yml` | `48 * * * *` (hourly) | Record all system signals |
| `signal_tracking.yml` | `0 */2 * * *` (every 2h) | Signal tracking & validation |
| `consensus-outcome-tracker.yml` | `*/30 * * * *` | Consensus outcome tracking |
| `contested-pick-checker.yml` | `0 * * * *` (hourly) | Contested pick checking |

### 1.4 Backtest & Forward Test (14 workflows)

| Workflow | Schedule(s) | Purpose |
|---|---|---|
| `backtest-and-deploy.yml` | `0 6 * * *`, `0 14,16,18,20 * * 1-5`, `0 */4 * * 0,6` | Backtests + dashboard deploy |
| `backfill.yml` | `0 */2 * * *` (every 2h) | Backfill data |
| `backfill-features.yml` | `0 4 * * *` | Feature backfill |
| `forward_test.yml` | `0 0,4,8,12,16,20 * * *` (every 4h) | Forward test |
| `forward-signal-scanner.yml` | `0 */2 * * *` (every 2h) | Forward signal scanning |
| `forward-test-daily.yml` | `30 14 * * 1-5`, `0 16,20,0,4 * * *` | Daily forward test |
| `forward-test-new-strategies.yml` | `0 */6 * * *` (every 6h) | New strategies forward test |
| `forward-tracking-v2.yml` | `0 * * * *` (hourly) | Forward trade tracking v2 |
| `baby-strat-forward-paper.yml` | `15 * * * *` (hourly) | Baby strategy paper trading |
| `walk-forward-backtest.yml` | `0 8 * * 0` (Sunday) | Walk-forward backtest |
| `statistical_validation.yml` | `0 0 * * *` (daily midnight) | Statistical validation |
| `decile-separation-test.yml` | `0 6 * * *` | Decile separation testing |
| `feature-stability-check.yml` | `0 6 * * 1` (Monday) | Feature stability |
| `dna-mutation-cycle.yml` | `0 5 * * *` | DNA mutation cycle |

### 1.5 Trading & Crypto (20 workflows)

| Workflow | Schedule(s) | Purpose |
|---|---|---|
| `alpha-gainer-capture.yml` | `10,40 * * * *` | Gainer capture (speed-critical) |
| `claude-gainer-ml-live.yml` | `15,45 * * * *` (every 30m) | ML live gainer scanner |
| `claude-gainer-tracker.yml` | `15 */4 * * *`, `15 13 * * *`, `0 6 * * 0` | Gainer tracker + retrain |
| `claude-gainer-short-term.yml` | `7,37 * * * *` (every 30m) | Short-term gainers |
| `crypto-ml-edge.yml` | `*/30 * * * *` | ML edge (every 30m) |
| `crypto-ml-tracker.yml` | `0 * * * *` (hourly) | Crypto ML tracking |
| `crypto-smart-picks.yml` | `47 */2 * * *` (every 2h) | Crypto smart picks |
| `crypto-winner-scan.yml` | `*/15 * * * *`, `0 */6 * * *`, `0 3 * * 0` | Crypto winner scan |
| `claudes-test-portfolios.yml` | `*/30 * * * *` | Test portfolios (every 30m) |
| `crypto-test-portfolios.yml` | `15 */4 * * *` | Crypto test portfolios |
| `coinglass-scanner.yml` | `3 * * * *` (hourly) | Coinglass scanner |
| `copy-trader-forward-test.yml` | `17 * * * *` (hourly) | Copy trader forward test |
| `copy-trader-intelligence.yml` | `7,52 * * * *` (every 30m) | Copy trader intelligence |
| `copytrader-tracker.yml` | `42 */2 * * *` (every 2h) | Copy trader tracking |
| `battle_test.yml` | `0 * * * *` (hourly) | Battle testing |
| `quantum_fusion.yml` | `0 * * * *` (hourly) | Quantum fusion engine |
| `dynamic-alpha-engine.yml` | `18,48 * * * *` (every 30m) | Dynamic alpha engine |
| `dynamic-universe.yml` | `37 */2 * * *` (every 2h) | Dynamic universe updates |
| `crypto-winner-scan.yml` | `*/15 * * * *` (every 15m) | — |
| `edge-decay-check.yml` | `20 7 * * 1-5` (weekdays 07:20) | Edge decay monitoring |

### 1.6 Scanner Subset (18 workflows)

| Workflow | Schedule(s) | Purpose |
|---|---|---|
| `proven-strategies-scanner.yml` | `0 */2 * * *` (every 2h) | Proven strategies |
| `volatile-alt-scanner.yml` | `3 * * * *` (hourly) | Volatile alt scanner |
| `skyrocket-detector.yml` | `33 * * * *` (hourly) | Skyrocket detection |
| `sustained-gainer-scan.yml` | `16,46 * * * *` (every 30m) | Sustained gainer scan |
| `top-gainers-scan.yml` | `*/30 13-19 * * 1-5` (US market hours) | Top gainers |
| `spike-scanner.yml` | `0 */2 * * *` (every 2h) | Spike scanner |
| `ema-retracement-scan.yml` | `15 * * * *` (hourly) | EMA retracement |
| `pre-spike-scan.yml` | `0 12,13,14 * * 1-5` (weekdays 12-14 UTC) | Pre-spike scan |
| `winner-pattern-scanner.yml` | `18,48 * * * *` (every 30m) | Winner pattern |
| `specialized-scanners.yml` | `0 1,5,9,13,17,21 * * *` (every 4h) | Specialized scanners |
| `prediction-quality-tracker.yml` | `47 * * * *` (hourly) | Prediction quality |
| `prediction-market-agents.yml` | `15 */2 * * *` (every 2h) | Prediction market agents |
| `polymarket-signals.yml` | `13,43 * * * *` (every 30m) | Polymarket signals |
| `social-prediction-tracker.yml` | `30 */2 * * *` (every 2h) | Social prediction tracking |
| `social_investment.yml` | `0 12 * * *` | Social investment |
| `quick-guess-ml.yml` | `9 * * * *` (hourly) | Quick ML guess |
| `enhanced-ml-crypto.yml` | `0 2 * * *`, `19 */2 * * *` | Enhanced ML crypto |
| `meta-strategy.yml` | `20 * * * *`, `0 5,11,17,23 * * *` | Meta strategy |

### 1.7 Toronto / Events (7 workflows)

| Workflow | Schedule(s) | Purpose |
|---|---|---|
| `torontoevent-spike-scanner.yml` | `*/30 * * * *` | Event spike scanner |
| `torontoevent-rapid-validation.yml` | `18 * * * *` (hourly) | Event rapid validation |
| `torontoevent-goldmine-tracker.yml` | `0 7,18,0 * * *` | Goldmine tracker |
| `torontoevent-forward-test.yml` | `30 14 * * 1-5`, `0 16,20,0,4 * * *` | Forward test |
| `torontoevent-deploy-riseoftheclaw.yml` | `*/30 * * * *` | Deploy RiseOfTheClaw |
| `torontoevent-backtest-and-deploy.yml` | `0 6 * * *`, `*/15 14-21 * * 1-5`, `0 */4 * * 0,6` | Backtest & deploy |
| `torontoevent-backtest-and-deploy-ROOCODE.yml` | *(same as above)* | ROOCODE variant | *(duplicate of above — consider consolidating)* |
| `torontoevent-algorithm-refresh.yml` | `0 10 * * 0` (Sunday) | Algorithm refresh |

### 1.8 Stocks & Equities (8 workflows)

| Workflow | Schedule(s) | Purpose |
|---|---|---|
| `stocks-daily.yml` | `35 21 * * 1-5` | Daily stocks (US close) |
| `stocks-daily-stocksunify.yml` | `40 21 * * 1-5` | Stocks unify (US close) |
| `refresh-stocks-portfolio.yml` | `30 23 * * 1-5`, `0 0 * * 0` | Refresh stocks portfolio |
| `daily-stock-refresh.yml` | `30 22 * * 1-5`, `0 14 * * 1-5` | Daily stock refresh |
| `daily-price-refresh.yml` | `0 22 * * 1-5`, `0 2 * * 2-6` | Daily price refresh |
| `etf-agent.yml` | `30 14 * * 1-5` | ETF agent |
| `analyst-tracker.yml` | `15 */4 * * *`, `0 * * * *` | Analyst tracking |
| `benchmark-comparison.yml` | `0 7 * * *` | Daily benchmark |

### 1.9 Forex (2 workflows)

| Workflow | Schedule(s) | Purpose |
|---|---|---|
| `forex-agent.yml` | `0 0,8,13,17 * * 1-5` | Forex agent |
| `forex-smart-picks.yml` | `0 2,6,10,14,18,22 * * 1-5` | Forex smart picks |

### 1.10 Commodities & Futures (3 workflows)

| Workflow | Schedule(s) | Purpose |
|---|---|---|
| `commodities-agent.yml` | `0 10 * * 1-5`, `0 20 * * 1-5` | Commodities agent |
| `futures-agent.yml` | `0 14 * * 1-5`, `0 22 * * 1-5`, `0 22 * * 0` | Futures agent |
| `equities-agent.yml` | `0 13 * * 1-5`, `0 21 * * 1-5` | Equities agent |

### 1.11 Asset Class Agents (6 workflows)

| Workflow | Schedule(s) | Purpose |
|---|---|---|
| `traditional-test-portfolios.yml` | `30 13,19,1 * * 1-5`, `30 7 * * 1-5` | Traditional portfolios (NYSE/forex/Asian) |
| `validate-hf-asset-class.yml` | `35 6 * * *` | Validate HF asset class |
| `baby-strat-forward-paper.yml` | `15 * * * *` | Baby strategy paper |
| `strategy-forward-tester.yml` | `15 */2 * * *` (every 2h) | Strategy forward tester |
| `strategy-health-monitor.yml` | `0 */4 * * *` (every 4h) | Strategy health |
| `strategy-health-report.yml` | `0 8 * * *` | Strategy health report |

### 1.12 Dashboard & Reporting (10 workflows)

| Workflow | Schedule(s) | Purpose |
|---|---|---|
| `audit-dashboard.yml` | `10 * * * *` (hourly) | **Primary:** Build audit dashboard HTML |
| `automated-reporting.yml` | `0 8 * * *`, `0 9 * * 1` | Automated reporting |
| `dna_strategy_pipeline.yml` | `11 */4 * * *` (every 4h) | DNA strategy pipeline |
| `regime-detector.yml` | `30 20 * * 1-5`, `0 14 * * 0` | Regime detection |
| `regime-terminal.yml` | `*/30 * * * *` | Regime terminal |
| `update-creator-news.yml` | `0 */2 * * *` (every 2h) | Creator news updates |
| `refresh-creator-updates.yml` | `0 2 * * *` | Creator updates |
| `refresh-top-movies.yml` | `0 */6 * * *` (every 6h) | Top movies |
| `fetch-movies.yml` | `0 6 * * *` | Fetch movies |
| `fetch-movies-v3.yml` | `0 7 * * *` | Fetch movies v3 |

### 1.13 Other Trading / Monitoring (20 workflows)

| Workflow | Schedule(s) | Purpose |
|---|---|---|
| `what-worked-insights.yml` | `0 */4 * * *` (every 4h) | What worked insights |
| `weekly-strategy-scorecard.yml` | `0 0 * * 0` (Sunday midnight) | Weekly scorecard |
| `weekly_score_quartile_spread.yml` | `15 14 * * 1` (Monday) | Score quartile spread |
| `worldclass-pipeline.yml` | `45 20 * * 1-5`, `0 15 * * 0` | Worldclass pipeline |
| `worldclass-intelligence.yml` | `30 11 * * 1-5`, `0 14 * * 0` | Worldclass intelligence |
| `tv-strategy-scanner.yml` | `0 */4 * * *` (every 4h) | TradingView strategy |
| `tv-paper-tpsl-watchdog.yml` | `*/15 * * * *` | TV TP/SL watchdog |
| `track-quick-picks.yml` | `0 23 * * 1-5`, `0 12 * * 0` | Quick picks tracking |
| `smart-picks-tracker.yml` | `54 * * * *` (hourly) | Smart picks tracker |
| `smart-money-tracker.yml` | `0 11 * * 1-5`, `0 14 * * 0` | Smart money |
| `prune-strategy-performance.yml` | `0 3 * * *` | Prune strategy perf |
| `adaptive-trust-tuner.yml` | `15 0,12 * * *` | Adaptive trust |
| `universe-expander.yml` | `52 */4 * * *` (every 4h) | Universe expander |
| `correlator-insight.yml` | (see workflow) | Correlation insights |
| `correlation-monitor.yml` | `15 0,6,12,18 * * *` | Correlation monitor |
| `cross-aggregator.yml` | `8,38 * * * *` (every 30m) | Cross-aggregator |
| `darwin-evolution.yml` | `0 * * * *` (hourly) | Darwin evolution |
| `conviction-picks.yml` | `56 * * * *` (hourly) | Conviction picks |
| `dashboard-pick-trader.yml` | `43 * * * *` (hourly) | Dashboard pick trader |
| `bond-agent.yml` | `32 14 * * 1-5` | Bond agent |

### 1.14 Miscellaneous / Non-Trading (18 workflows)

| Workflow | Schedule(s) | Purpose |
|---|---|---|
| `daily_runs.yml` | `0 0 * * *` | Daily runs |
| `daily-feed-summary.yml` | `0 */2 * * *` (every 2h) | Daily feed summary |
| `daily-miracle-scan.yml` | `0 23 * * 1-5` | Daily miracle scan |
| `daily-picks-snapshot.yml` | `0 22 * * 1-5`, `0 5 * * 1` | Daily picks snapshot |
| `train_crypto_models.yml` | `0 0 * * *` (daily midnight) | Train crypto models |
| `db-backup-email.yml` | `0 4 * * *` | DB backup |
| `db-sync-bidirectional.yml` | `0 8 * * *` | DB sync bidirectional |
| `db-sync-to-mirror.yml` | `0 6 * * *` | DB sync to mirror |
| `sec-edgar-fetch.yml` | `0 13 * * 1-5` (weekdays 13:00 UTC), `0 6 * * 0` (Sunday 06:00 UTC) | SEC EDGAR fetch |
| `check-streamer-status.yml` | `0 */2 * * *` (every 2h) | Streamer status |
| `feed-health.yml` | `25 * * * *` (hourly) | Feed health |
| `continuous-improvement-monitor.yml` | `36 */2 * * *` (every 2h) | CI monitor |
| `data-pipeline-test.yml` | `0 */6 * * *` (every 6h) | Data pipeline test |
| `riseoftheclaw-weekly-backtest.yml` | `0 3 * * 0` (Sunday) | Weekly backtest |
| `algorithm-competition-refresh.yml` | `0 10 * * 0` (Sunday) | Competition refresh |
| `taste-profile-scan.yml` | `0 3 * * 0` (Sunday) | Taste profile scan |
| `sports-forensics-weekly.yml` | `30 6 * * 1` (Monday) | Sports forensics |
| `sports-betting-refresh.yml` | `0 15,18,21,0,3 * * *` | Sports betting |

### 1.15 Discord & Notifications (4 workflows)

| Workflow | Schedule(s) | Purpose |
|---|---|---|
| `discord_status.yml` | `0 * * * *` (hourly) | Discord status |
| `discord-heartbeat.yml` | `0 */4 * * *` (every 4h) | Discord heartbeat |
| `send-accountability-reminders.yml` | `0 * * * *` (hourly) | Accountability reminders |
| `send-goal-followups.yml` | `0 14 * * *` | Goal followups |

### 1.16 Deployments (18 workflows)

| Workflow | Schedule(s) | Purpose |
|---|---|---|
| `deploy-riseoftheclaw.yml` | `0,30 * * * *` (every 30m) | Deploy RiseOfTheClaw |
| `deploy-vetted-picks.yml` | `15 */4 * * *` (every 4h) | Deploy vetted picks |
| `deploy-findcryptopairs-ftp.yml` | `15 */6 * * *` (every 6h) | Deploy FTP |
| `deploy-fte-events-json.yml` | — (manual only, no cron) | Events JSON deploy |
| `deploy-fte-index.yml` | — (manual only, no cron) | FTE index deploy |
| `deploy-pages.yml` | — (manual only, no cron) | Pages deploy |
| `deploy-battleground-ftp.yml` | — (manual only, no cron) | Battleground FTP |
| `deploy-competition-to-site.yml` | — (manual only, no cron) | Competition site deploy |
| `deploy-movieshows-all.yml` | — (manual only, no cron) | Movieshows deploy |
| `deploy-movieshows3-hotfix.yml` | — (manual only, no cron) | Movieshows hotfix |
| `deploy-alpha-dashboard.yml` | — (manual only, no cron) | Alpha dashboard |
| `deploy-bundle.yml` | — (manual only, no cron) | Bundle deploy |
| `fc-crypto-pro.yml` | `0 */2 * * *` (every 2h) | FC crypto pro |

### 1.17 DISABLED CRONS (commented out — not currently firing)

| Workflow | Line | Schedule | Reason disabled |
|---|---|---|---|
| `asterdex-paper-trader.yml` | 7 | `*/30 * * * *` | — |
| `crypto-winner-scan.yml` | 6 | `*/15 * * * *` | — |
| `fast-stocks-competition.yml` | 6 | `0 14,18 * * 1-5` | — |
| `mercury2-fast-scan.yml` | 6 | `0 */4 * * *` | — |
| `ml-battleground-a.yml` | 6 | `2 */2 * * *` | — |
| `ml-battleground-b.yml` | 6 | `7,37 * * * *` | — |
| `ml-battleground-c.yml` | 6 | `12,27,42,57 * * * *` | — |
| `ml-battleground-ensemble.yml` | 6 | `0,30 * * * *` | — |
| `ml-battleground-monitor.yml` | 6 | `20 * * * *` | — |
| `paper-trading.yml` | 6 | `0 * * * *` | — |
| `send-event-notifications.yml` | 7-8 | `0 13 * * *`, `0 13 * * 1` | — |

---

## SECTION 2 — WINDOWS SCHEDULED TASK

### SmartPicksMonitor

| Property | Value |
|---|---|
| **Task Name** | `SmartPicksMonitor` |
| **Trigger** | Hourly |
| **Script** | `_quick_monitor.py` (repo root) |
| **Python Path** | `.venv312\bin\/python.exe` ❌ **BROKEN** |
| **Status** | Fails hourly — `.venv312` doesn't exist on this machine |

**Root cause:** The virtual environment `.venv312` was never created (or was deleted). The task fires every hour and writes errors to `alpha_engine/data/monitor_log.txt`.

**Fix:** Update the task to use Python 3.14 directly:
```powershell
# Option 1: System Python 3.14 (recommended)
schtasks /change /tn SmartPicksMonitor /tr '"C:\Users\zerou\AppData\Local\Programs\Python\Python314\python.exe" _quick_monitor.py' /ru zerou

# Option 2: Repo venv (if .venv exists)
schtasks /change /tn SmartPicksMonitor /tr '"$(git rev-parse --show-toplevel | sed "s|/\\|\\\\\\\\|/g")\.venv\Scripts\python.exe" _quick_monitor.py' /ru zerou
```

> **Why this happened:** `.venv312` was never created (the venv name doesn't match any actual directory on this machine). Python 3.14 is installed system-wide at `C:\Users\zerou\AppData\Local\Programs\Python\Python314\python.exe`.

**Note:** The `_quick_monitor.py` script is a gitignored stub that writes a heartbeat timestamp and exits cleanly. The real production monitoring is via GitHub Actions cron jobs (see Section 1). This Windows task provides local heartbeat capability but is not critical to production.

**Alternative:** Delete the task entirely if local monitoring is not needed:
```powershell
schtasks /delete /tn SmartPicksMonitor /f
```

---

## SECTION 3 — CRON SCHEDULE CHEAT SHEET

### Minute-of-hour stagger plan (prevents queue pile-up)
| Minute | Workflows |
|---|---|
| `:00` | `antigravity-claudeopus`, `battle_test`, `contested-pick-checker`, `crypto-ml-tracker`, `darwin-evolution`, `disc*`, `dna-mutation-cycle`, `forward-tracking-v2`, `send-accountability-reminders`, `train_crypto_models` |
| `:02` | `alpha-engine-fast` |
| `:03` | `alpha-engine-live`, `coinglass-scanner`, `volatile-alt-scanner` |
| `:05` | `asterdex-paper-trading` |
| `:07` | `copy-trader-intelligence` |
| `:08` | `cross-aggregator` (first half) |
| `:09` | `quick-guess-ml` |
| `:10` | `alpha-gainer-capture` (first), `audit-dashboard`, `audit-drift-telemetry`, `breakout-arena`, `ema-retracement-scan` |
| `:12` | `claude-gainer-tracker` (4h), `claude-gainer-ml-live` (first half) |
| `:13` | `polymarket-signals` (first), `claude-gainer-tracker` (13:15) |
| `:15` | `signal-integrator`, `signal-quality-monitor`, `signal-recorder`, `baby-strat-forward-paper`, `claude-gainer-ml-live` (second half), `crypto-test-portfolios`, `strategies-scanner` |
| `:17` | `copy-trader-forward-test` |
| `:18` | `torontoevent-rapid-validation`, `dynamic-alpha-engine` (first) |
| `:20` | `alpha-engine-fast` (second), `edge-decay-check` |
| `:25` | `feed-health`, `live_tracker` |
| `:26` | `alpha-verify-predictions` |
| `:27` | `claude-gainer-short-term` (first) |
| `:30` | `analyst-tracker` (2nd), `smart-picks-tracker`, `consensus-outcome-tracker`, `claude-gainer-ml-live` (2nd half), `torontoevent-forward-test` (generate) |
| `:32` | `alpha-engine-fast` (2nd), `bond-agent` |
| `:33` | `skyrocket-detector` |
| `:35` | `alpha-quant-stack` (2nd), `stocks-daily`, `audit-dashboard` |
| `:36` | `continuous-improvement-monitor` |
| `:37` | `claude-gainer-short-term` (2nd) |
| `:38` | `cross-aggregator` (2nd half) |
| `:40` | `alpha-gainer-capture` (2nd), `torontoevent-spike-scanner` |
| `:42` | `copytrader-tracker` |
| `:43` | `polymarket-signals` (2nd), `dashboard-pick-trader` |
| `:45` | `claude-gainer-ml-live` (2nd half), `alpha-engine-fast` (2nd) |
| `:46` | `sustained-gainer-scan` (2nd) |
| `:47` | `crypto-smart-picks`, `prediction-quality-tracker` |
| `:48` | `dynamic-alpha-engine` (2nd), `winner-pattern-scanner` (2nd), `signal-recorder` |
| `:52` | `copy-trader-intelligence` (2nd), `dynamic-universe` |
| `:54` | `smart-picks-tracker` |
| `:56` | `conviction-picks` |
| `:57` | `torontoevent-forward-test` (resolve) |

### Day-of-week distribution
| Day | Key jobs |
|---|---|
| **Mon-Fri** | Alpha engine scans, stock/forex/commodity agents, forward tests |
| **Weekends** | Crypto-only scanning, weekly backtests, strategy refreshes |
| **Sunday** | `walk-forward-backtest`, `algorithm-refresh`, `taste-profile-scan`, `riseoftheclaw-weekly`, `claude-gainer-tracker` retrain |
| **Monday** | `alpha-weekly-validation`, `sports-forensics-weekly`, `weekly-strategy-scorecard`, `feature-stability-check` |

---

## SECTION 4 — QUEUE LOAD ANALYSIS

| Category | Count | Est. avg runtime |
|---|---|---|
| Hourly crons | ~60 | 2-15 min |
| Every-30-min crons | ~40 | 2-10 min |
| Every-2h crons | ~25 | 3-20 min |
| Every-4h crons | ~20 | 5-25 min |
| Every-6h crons | ~15 | 5-30 min |
| Daily crons | ~15 | 10-45 min |
| Weekly crons | ~8 | 15-60 min |
| **Total** | **~248** | |

**⚠️ Queue pressure points:**
- `:00` minute: ~30+ workflows fire simultaneously — mitigated by stagger plan
- `:15` minute: ~13+ workflows — reduced from `*/10` to `*/30` or `*/2`
- `:30` minute: ~25+ workflows (consensus, forward test resolves, crypto scans)
- US market hours (13-21 UTC): heavy backtest + scanner activity

---

## SECTION 5 — DEPLOYED INTEGRATIONS (sidecars, not in cron)

These integration modules are present in the codebase but **not wired into any cron job**. They are available for future activation:

| Module | Library | Purpose | Status |
|---|---|---|---|
| `alpha_engine/tsfresh_integration.py` | tsfresh 0.21.1 | Time-series feature extraction | Sidecar |
| `alpha_engine/interpret_integration.py` | interpret 0.7.8 | Model interpretability | Sidecar |
| `alpha_engine/skforecast_integration.py` | skforecast 0.21.0 | Time-series forecasting | Sidecar |
| `alpha_engine/flaml_integration.py` | FLAML 2.5.0 | AutoML | Sidecar |
| `alpha_engine/pyod_integration.py` | pyod 3.2.1 | Outlier detection | Sidecar |
| `alpha_engine/bt_integration.py` | bt 1.1.5 | Backtesting framework | Sidecar |
| `alpha_engine/skfolio_integration.py` | skfolio 0.20.1 | Portfolio optimization | Sidecar |
| `alpha_engine/feature_engine_integration.py` | feature-engine 1.9.4 | Feature engineering | Sidecar |
| `alpha_engine/imbalanced_learn_integration.py` | imbalanced-learn 0.14.1 | Imbalanced data | Sidecar |
| `alpha_engine/mlfinlab_integration.py` | mlfinlab | Financial ML | Sidecar |
| `alpha_engine/purged_cv_core.py` | (no deps) | Purged cross-validation | Sidecar |
| `alpha_engine/macro_data_pipeline.py` | OpenBB/FRED | Macro data pipeline | **Active** — used in confluence pipeline Stage 6 |
| `alpha_engine/fingpt_sentiment.py` | FinGPT | Sentiment pipeline | **Active** — used in confluence pipeline Stage 7 |

---

*Generated 2026-04-22. To update: re-run the inventory script and compare against this doc.*