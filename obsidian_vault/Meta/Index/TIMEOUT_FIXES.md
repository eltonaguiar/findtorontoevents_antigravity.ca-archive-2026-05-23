---
tags: "#update"
aliases: ["Timeout Fixes"]
created: 2026-05-14
source: updates/workflow-fixes-2026-05-14/TIMEOUT_FIXES.md
---

# TIMEOUT_FIXES — Adding timeout-minutes to Workflows

**Template for:** Timeout Enforcer Agent in `agents/AGENTS_WORKFLOW_RESILIENCE.md`

---

## Why Timeouts Matter

GitHub Actions has a **6-hour default timeout** per job. Without an explicit `timeout-minutes`, a hung job:
- Consumes runner minutes for 6 hours
- Blocks other jobs in the same workflow run
- Cascades into cancellations of dependent workflows
- Wastes CI/CD budget

## Detection

```bash
# Find workflows without timeout-minutes
for f in .github/workflows/*.yml; do
  if ! grep -q "timeout-minutes" "$f"; then
    echo "MISSING: $f (size: $(wc -c < "$f") bytes)"
  fi
done
```

## Fix Pattern

### Before
```yaml
jobs:
  scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: python scanner.py
```

### After
```yaml
jobs:
  scan:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v4
      - run: python scanner.py
```

## Timeout Sizing Heuristic

| Workflow Size | Typical Content | Recommended Timeout |
|--------------|----------------|---------------------|
| <5 KB | Simple scanner/cron, single script | 15 min |
| 5-20 KB | Multi-step pipeline, API calls | 30 min |
| 20-50 KB | Large pipeline, many jobs | 60 min |
| >50 KB | Alpha Engine Live, monolithic | 120 min |

### Per-job vs. workflow-level
- `timeout-minutes` is **per job**, not per workflow
- If a workflow has multiple jobs, set timeout on each job independently
- Matrix jobs share the same timeout setting

## Validation

After adding timeout:
1. Check YAML syntax: `yamllint .github/workflows/<file>.yml`
2. Trigger a test run: `gh workflow run <workflow-name>`
3. Verify the timeout appears in the run details
4. If the job normally takes ~X minutes, set timeout to 2-3x that duration

## Edge Cases

### Jobs that legitimately take >60 min
- Use `timeout-minutes: 360` (6h max) with explicit justification comment
- Consider splitting into multiple jobs with checkpoint artifacts

### Self-hosted runners
- Same timeout applies
- Long-running self-hosted runners risk blocking other workflows
- Be more aggressive with timeouts (2x typical duration)

### Scheduled (cron) workflows
- Same rules apply
- Cron workflows that overlap (next run starts before previous finishes) need timeout to prevent resource exhaustion
- Use `concurrency` group alongside timeout

---

**Related:** `RETRY_LOGIC_TEMPLATE.md`, `API_FALLBACK_PATTERN.md`
