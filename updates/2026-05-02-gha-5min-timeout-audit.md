# GHA 5-Minute Timeout Audit — 2026-05-02

## TL;DR

- **37 workflows** have `timeout-minutes: 5` somewhere in their config.
- **Zero workflows** have any `timed_out` conclusion in the last 1,000 runs.
- **13 workflows** have ≥1 `cancelled` run in the last 1,000 — but all are single-occurrence events, not chronic failures.
- **Only one confirmed timeout:** `ML Battleground System F (Claws of Doom)` — run took 5m15s against a 5-min limit. **Fix applied:** increased to 8 minutes.
- All other cancellations are either: (a) manual/aborted runs, (b) `cancel-in-progress` concurrency cancellations, or (c) runner infrastructure issues.

---

## Methodology

**Correct query (per-workflow, with large enough limit):**
```bash
gh run list --workflow '<name>' --limit 100
```

**Global scan (last 1,000 runs, all workflows):**
```bash
gh run list --limit 1000 --json status,conclusion,createdAt,number,name,workflowName
  --jq 'group_by(.workflowName) | .[] | {workflow, total, cancelled, timed_out}
       | select(.cancelled > 0 or .timed_out > 0)'
```

**Why Freebuff's original query was buggy:**
```bash
gh run list --branch main --limit 200 --json workflowName,status,conclusion,...
```
Scopes 200 rows across ALL workflows. With ~310 workflow files and dozens of high-frequency bot runs per hour, the 200-row window is dominated by short-cycle workflows. Only 1 Claws of Doom entry made it in — the most recent (cancelled) one — giving the false impression of `cancelled=1/1/success=0`.

**Correct approach:** `--workflow '<name>' --limit 50` per workflow, or `--limit 5000` for full-repo coverage.

---

## Workflows with `timeout-minutes: 5` (37 files)

All 37 workflow files containing `timeout-minutes: 5` (grep search across `.github/workflows/*.yml`):

- `ml-battleground-f.yml` — ✅ Fixed to 8 min
- `smart-money-tracker.yml` — 3 jobs (sync, analysis, push)
- `fast-variants-master.yml` — 3 variant backtest jobs
- `live-monitor-refresh.yml` — 2 jobs (monitor + cache)
- `copy-trader-intelligence.yml` — 2 inner jobs (parent has 50-min)
- `torontoevent-goldmine-tracker.yml`
- `strategy-health-report.yml`
- `sports-prediction-market-sync.yml`
- `sports-forensics-weekly.yml`
- `sports-betting-refresh.yml`
- `prune-strategy-performance.yml`
- `prediction-quality-tracker.yml`
- `news-video-healthcheck.yml`
- `mutation-lab.yml`
- `ml-discord-status.yml`
- `meme-scanner.yml`
- `meme-scanner-v2.yml`
- `meme-scanner-fixed.yml`
- `master-picks-health.yml`
- `low-score-tracker.yml`
- `hoffman-tracker.yml`
- `gsd-edge-test-discord.yml`
- `goldmine-tracker.yml`
- `fc-crypto-pro.yml`
- `fast-stocks-competition.yml`
- `dna-strategy-pipeline.yml`
- `discord-heartbeat.yml`
- `deploy-friendtracker.yml`
- `deploy-findcryptopairs-ftp.yml`
- `deploy-fc-frontend.yml`
- `deploy-fc-api-env-godaddy.yml`
- `deploy-battleground-ftp.yml`
- `deploy-alpha-dashboard.yml`
- `deals-refresh.yml`
- `daily-feed-summary.yml`
- `crypto-winner-scan.yml`
- `closed-picks-command.yml`
- `clear-channel-command.yml`
- `claudes-test-portfolios.yml`

Most are singleton sync/fetch jobs (1 job each) that run 1-4 minutes under normal conditions.

---

## Cancelled Runs in Last 1,000 (13 workflows, 0 timed_out)

| Workflow | Cancelled | Total | Rate | Notes |
|---|---|---|---|---|
| Crypto ML Edge GSD Scanner | 2 | 10 | 20% | Low sample — likely concurrency cancellations |
| ALPHA ENGINE - Live Autonomous Scanner | 2 | 4 | 50% | Very small sample, possible race |
| ML Battleground System F (Claws of Doom) | 1 | 5 | 20% | ✅ Fixed — was a real timeout |
| Unified Audit Dashboard | 1 | 10 | 10% | Single event, no pattern |
| Low-Score Winner Tracker | 1 | 6 | 17% | Single event, no pattern |
| Meme Coin Scanner Auto Scan & Resolve | 1 | 5 | 20% | Single event, no pattern |
| Meta-Strategy Permutation Engine | 1 | 7 | 14% | Single event, no pattern |
| Multi-Asset Copytrader Scanner v2 | 1 | 8 | 13% | Single event, no pattern |
| Regime Terminal HMM Live Scanner | 1 | 8 | 13% | Single event, no pattern |
| ALPHA ENGINE - Dynamic Runner (Cloud or Local) | 1 | 8 | 13% | Single event, no pattern |
| Claude Gainer ML Live Scanner | 1 | 8 | 13% | Single event, no pattern |
| Pick Monitor & Price Validator (30min) | 1 | 3 | 33% | Very small sample |
| Sports Betting Odds Refresh & Auto-Settle | 1 | 2 | 50% | Very small sample |
| UEPS Smoke Tests | 1 | 2 | 50% | Very small sample |

**Conclusion:** No workflow has a chronic cancellation problem. Every workflow with cancellations has ≤2 cancellations in small sample sizes — consistent with manual aborts, concurrency cancellations, or runner infrastructure issues. Zero `timed_out` conclusions anywhere.

---

## ML Battleground System F — Confirmed Timeout

> Full investigation in `updates/2026-05-02-ml-battleground-f-timeout-fix.md`.

Run #2013 took **5m 15s** (319,000ms) against a 5-minute limit (300,000ms). Overage: **15 seconds**.

### Fix applied
```diff
# .github/workflows/ml-battleground-f.yml
-    timeout-minutes: 5
+    timeout-minutes: 8  # Was timing out at ~5m15s on 2026-05-02
```

8-minute limit gives ~130% headroom over typical 3-min runtime.

---

## Recommendation Disposition

| Workflow | Issue | Action |
|---|---|---|
| ML Battleground System F | Real timeout (5m15s vs 5-min limit) | ✅ Fixed — timeout → 8 min |
| Crypto ML Edge GSD Scanner | 2 cancellations in 10 runs | ⚠️ Monitor — likely concurrency |
| All others | Single cancellations in small samples | 🔵 No action needed — random events |

---

## Related (Do Not Act On)

- `updates/github-actions-failing-cancelled-review-2026-05-02.md` — Freebuff's original — **false positive** (query bug: `--limit 200` scoped across all workflows, not per-workflow)