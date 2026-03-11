# Heartbeat Checklist

**Every 10 Minutes:**
- Execute `portfolio_manager.py` in `audit_dashboard/`.
- Analyze forward-testing performance across all live portfolios (`audit_dashboard/data/claudes_test_dashboard.json`).
- Evaluate overall average PnL & Win Rate: Are we > 0? Can we sustain this over 1000s of picks?
- Log all successes, anomalies, and performance metrics to `audit_dashboard/data/heartbeat_log.txt` for post-mortem analysis.
- If pick quality degrades or average PnL < 0, proactively spawn subagents to **mutate** new strategies and run extensive backtests.
- Document outcome & any triggered mutations in `walkthrough.md` and `MEMORY.md`.
