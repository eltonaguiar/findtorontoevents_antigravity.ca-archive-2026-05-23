---
tags: [errors, broken-models, 404, integrations]
created: 2026-05-14
related: [data-pipeline, error-audit]
---

# Broken Model 404s

## Problem

Multiple external AI model integrations return 404 errors, causing failed signal generation.

## Affected Models

| Model | Provider | Status | Error |
|-------|----------|--------|-------|
| gemini | Google | 404 Not Found | Endpoint deprecated? |
| llama | Meta | 404 Not Found | API route changed |
| deepseek | DeepSeek AI | 404 Not Found | Unauthorized or shut down |
| mistral | Mistral AI | 404 Not Found | Incorrect URL or API key |

## Impact

- Strategies relying on these models produce no signals → effectively dead
- Winners Registry may still list these strategies as "active" but they are inert
- Auto-kill thresholds not triggered because zero trades → no evaluation possible

## Root Cause Analysis

Likely causes:
1. **API endpoint changed** — providers updated URLs
2. **Authentication expired** — API keys rotated, not updated in config
3. **Service discontinued** — some free-tier models shut down
4. **Network firewall** — outbound requests blocked

## Action Plan

### Phase 1: Diagnosis (Immediate)

- [ ] Check model integration config files for each broken model
- [ ] Manually curl endpoint to verify 404 (not just empty response)
- [ ] Check provider status pages for deprecation notices
- [ ] Review API key validity (not revoked)

### Phase 2: Remediation (Week 1)

Options per model:

**If endpoint changed:** Update URL in integration config, restart services

**If authentication failed:** Rotate API keys, update secrets store

**If service discontinued:** 
- Remove model from strategy generation pool
- Mark dependent strategies as "deprecated"
- Consider direct replacement with working model (e.g., Step models)

**If network blocked:** Open outbound firewall ports

### Phase 3: Fallback Strategy

Any strategy that fails to generate signals for 7 consecutive days → auto-quarantine.

Implement **heartbeat check** for model integrations: ping daily, alert on failure.

## Related Bug: Git Timeout Patterns

Also see [[git-timeout-patterns]] — separate but related infrastructure issue.

---

*Parent: [[09-ERROR-AUDIT/overview]]*
