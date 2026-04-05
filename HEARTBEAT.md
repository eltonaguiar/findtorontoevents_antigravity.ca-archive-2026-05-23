# Heartbeat Checklist

**Every 10 Minutes:**
- Execute `portfolio_manager.py` in `audit_dashboard/`. (Note: Skip if not absolutely needed).
- Analyze forward-testing performance across all live portfolios (`audit_dashboard/data/claudes_test_dashboard.json`).
- **CRITICAL: NEVER run `check_active_picks.py` or health-check shims automatically.** The user has disabled these as they are too noisy and cause terminal looping.

**Every ~15 minutes (Redis agent bus):**
- Standard bus checks for inbox/messages only.
- Minimize terminal output.
