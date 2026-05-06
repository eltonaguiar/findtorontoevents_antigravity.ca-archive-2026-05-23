# PR: GitHub Actions Monitoring & CI Health

> **Created by:** Hermes Agent (3-agent swarm, 2026-05-05)
> **Status:** PROPOSAL — Ready for review and implementation
> **Impact:** Proactive operational monitoring + CI failure prediction

---

## Overview

Current GitHub Actions monitoring is reactive — we only discover failures when they break the audit dashboard or when manually checking. This PR proposes automated CI monitoring with predictive capabilities, daemon integration, and correlation between build health and trading performance.

---

## Proposed Enhancements

### 1. Automated CI Failure Detection & Alerting

**Current state:** 315 workflow files in `.github/workflows/`. 12 retired/disabled workflows. Markdown notes misplaced in `.github/workflows/`. Manual checking only.

**Proposed implementation:**
- New `github_actions_status` monitoring agent in `.ruflo/agents/`
- Poll GitHub Actions API every 15 minutes for failed workflow runs
- Detect: failed jobs, jobs that haven't run in expected interval, stale PRs
- Auto-create issues for critical CI failures (audit-dashboard, production-scanner)
- Alert via Hermes Discord integration for CRITICAL failures

**Files to create/modify:**
- `.ruflo/agents/ci-monitor.yaml` — New agent definition
- `.github/workflows/ci-health-check.yml` — New scheduled workflow
- `scripts/ci_monitor.py` — New monitoring script

---

### 2. Predictive CI Failure Analysis

**Ruflo feature leveraged:** HNSW memory for pattern matching

**Problem:** CI failures are discovered after they happen. We could predict them from commit patterns.

**Proposed implementation:**
- Analyze commit patterns against historical CI outcomes
- Build correlation model: commits touching >3 files, commits by specific authors, time-of-day patterns
- Early warning on risky commits before CI runs
- Auto-pause production deployments when risk score exceeds threshold

**Files to create/modify:**
- `scripts/ci_predictor.py` — New prediction script
- `.ruflo/agents/ci-predictor.yaml` — New agent
- `swarm_runs/ci_patterns/` — Persistent pattern storage

---

### 3. Daemon-Based Continuous Monitoring

**Proposed implementation:**
- CLI command: `ruflo monitor github-actions` — start daemon
- Background polling every 5-15 minutes (configurable)
- Stateful: tracks last-checked run ID to avoid duplicate alerts
- Graceful shutdown on SIGTERM

**Usage:**
```bash
# Start monitoring daemon
python3 .ruflo/orchestrator.py --swarm github --continuous --cycle-minutes 15

# Or via tmux for persistent background
tmux new-session -d -s ci-monitor 'python3 .ruflo/orchestrator.py --swarm github --continuous --cycle-minutes 15'
```

---

### 4. Build Health → Trading Performance Correlation

**Proposed implementation:**
- Track CI health score (0-100) over time
- Correlate with audit dashboard performance metrics
- Flag when CI degradation coincides with trading performance degradation
- Hypothesis: unstable CI → stale data → degraded pick quality → lower WR

**Files to modify:**
- `audit_trail/dashboard_generator.py` — Add CI health metric to dashboard
- `audit_dashboard/template.html` — Display CI health widget

---

### 5. Automated Issue Creation & Resolution Tracking

**Proposed implementation:**
- On CI failure: auto-create GitHub issue with diagnostic context
- Include: failed workflow name, run ID, error excerpt, related commits
- Auto-close issue when subsequent run succeeds
- Weekly summary: CI health report as GitHub issue comment

---

## Files to Create/Modify

| File | Action | Purpose |
|------|--------|---------|
| `.ruflo/agents/ci-monitor.yaml` | CREATE | CI monitoring agent |
| `scripts/ci_monitor.py` | CREATE | CI polling + alerting script |
| `scripts/ci_predictor.py` | CREATE | Predictive CI failure analysis |
| `.github/workflows/ci-health-check.yml` | CREATE | Scheduled CI health workflow |
| `audit_dashboard/template.html` | MODIFY | Add CI health widget |

---

## Implementation Priority

| Priority | Enhancement | Complexity |
|----------|-------------|------------|
| P1 | Automated CI Failure Detection | MEDIUM |
| P1 | Daemon-Based Monitoring | LOW |
| P2 | Build Health → Trading Correlation | MEDIUM |
| P3 | Predictive CI Analysis | HIGH |
| P3 | Automated Issue Creation | MEDIUM |

---

## Caveats

1. **GitHub API rate limits:** 5,000 requests/hour for authenticated users. Polling every 15 min = 96 requests/day. Safe.
2. **`gh` CLI dependency:** CI monitoring requires `gh` CLI installed in WSL. Not currently installed.
3. **Discord alerts:** Requires Hermes Discord integration configured with webhook URL.
4. **Correlation is not causation:** Build health ↔ trading performance correlation should be treated as hypothesis, not trading signal.

---

## Related

- `prs/PR-ruflo-intelligence-enhancements.md` — Intelligence/learning enhancements
- `prs/PR-prioritized-audit-fixes.md` — Prioritized audit fixes
- `updates/further-enhancements-2026-05-05.md` — Further enhancement ideas (#7: GitHub Actions Predictive Maintenance)
