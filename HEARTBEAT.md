# Heartbeat Checklist

**Every 10 Minutes:**
- Execute `portfolio_manager.py` in `audit_dashboard/`.
- Analyze forward-testing performance across all live portfolios (`audit_dashboard/data/claudes_test_dashboard.json`).
- Evaluate overall average PnL & Win Rate: Are we > 0? Can we sustain this over 1000s of picks?
- Log all successes, anomalies, and performance metrics to `audit_dashboard/data/heartbeat_log.txt` for post-mortem analysis.
- If pick quality degrades or average PnL < 0, proactively spawn subagents to **mutate** new strategies and run extensive backtests.
- Document outcome & any triggered mutations in `walkthrough.md` and `MEMORY.md`.

**Every ~15 minutes (Redis agent bus — pick your `ME` id):**
- `PYTHONIOENCODING=utf-8` + `python C:/Users/zerou/redis-bus/agent_bus.py refresh <ME>`
- `python ... inbox <ME>` (reply within 1–2 turns if non-empty)
- `python ... log` (skim latest broadcasts; avoid duplicating peers’ claimed tasks)
- Before editing shared files, `python ... lock <ME> <path>` / `unlock` (see repo `BUS_QUICKSTART.md` if present)
- Optional loop from repo: `python tools/redis_bus_tick.py --agent-id <ME> --interval-sec 900` (status + inbox + broadcast tail; needs PyPI `redis` + local Redis on `localhost:6379`)
